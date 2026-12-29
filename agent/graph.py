"""The three agents share typed state. Only the decision node changes a booking."""
from operator import add
import re
from typing import Annotated, TypedDict

from langchain_core.exceptions import OutputParserException
from langgraph.graph import END, START, StateGraph

from .details import AWAY, DANGER, STOP, VAGUE, answer_chain, chain
from .knowledge import retrieve

GREETING = "Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule."
ASK = ("What is the appliance problem, a nearby landmark and your preferred time "
       "(09:00, 11:00, 14:00 or 16:00)? / समस्या, पास की पहचान और समय बताइए।")


class State(TypedDict, total=False):
    run: str
    customer: int
    key: str | None
    reply: str
    details: dict | None
    gemini: dict
    answer: dict | None
    decision: dict
    error: str
    transcript: Annotated[list[str], add]
    path: Annotated[list[str], add]


def calling(s):
    # The text simulator already has both inputs. Keep the transcript in phone order.
    key = s["key"]
    response = {"1": "Thanks. Let's check the details.", "2": "Cancellation requested.",
                "3": "Let's find another time.", None: "No answer. Try again later."}
    lines = [GREETING, key if key is not None else "[no answer]",
             response.get(key, "Invalid key. Please use 1, 2 or 3.")]
    if key in ("1", "3"):
        lines.extend([ASK, s["reply"] or "[no details]"])
    elif s["reply"]:
        lines.append(s["reply"])
    return {"transcript": lines, "path": ["calling"]}


def after_key(s):
    # Only callers who confirm or reschedule need an extraction model.
    return "detail" if s["key"] in ("1", "3") else "decision"


def choose(s, store):
    """Decide in priority order. Never trust a model to dispatch a technician."""
    key, d, text = s["key"], s.get("details") or {}, s["reply"].lower().replace("’", "'")
    intent = d.get("intent")
    urgent = d.get("urgent") or bool(re.search(DANGER, text))

    def manual(reason):
        return "handoff", reason, ""

    def book(action):
        return store.book(s["run"], s["customer"], action, d.get("slot"))

    # These checks also protect direct speech on an unexpected key and cases
    # where the model misses an obvious safety or consent instruction.
    if intent == "opt_out" or re.search(STOP, text):
        action, reason, refill = book("opt_out")
        return action, ("Urgent issue. " if urgent else "") + reason, refill
    if urgent:
        return manual("Urgent appliance hazard reported. Escalate immediately.")
    if key is None:
        return "no_answer", "No answer. Keep the reservation on hold for retry.", ""
    if key not in ("1", "2", "3"):
        return "invalid_key", "Wrong key. Keep the reservation on hold for retry.", ""
    if key == "2":
        return book("cancelled")
    if intent == "away" or re.search(AWAY, text):
        return book("away")
    if intent == "cancel":
        return book("cancelled")
    if s.get("error"):
        return manual(s["error"])
    if s.get("answer") and not s["answer"]["source"]:
        return manual("No supported answer. A person must handle the question.")
    if d.get("uncertain") or re.search(VAGUE, text):
        return manual("Time is unclear. Ask for one exact slot.")
    if not all((d.get(k) or "").strip() for k in ("issue", "landmark", "slot")):
        return manual("Missing issue, landmark or exact time. Ask for clarification.")
    return book("move" if key == "3" else "schedule")


def human(s):
    # A durable open review is our handoff. No message or call leaves the laptop.
    review = dict(s["decision"], review="open")
    return {"decision": review, "transcript": ["Flagged for human review."], "path": ["human"]}


def build(store, provider="offline", model="local-model", fail=False, live=None):
    if provider == "gemini":
        if live is None:
            raise ValueError("Gemini requires the approved synthetic session.")
        extractor, writer = live, None
    else:
        extractor = chain(provider, model, fail)
        writer = answer_chain(provider, model)

    def answer_question(s):
        query = s["details"]["question"]
        found = retrieve(query)
        # With Gemini, return the retrieved text directly. This keeps the quoted
        # price exact and avoids another cloud call for an approved passage.
        if found["source"] and writer is not None:
            # The passage, including the price, is the only permitted answer.
            # A changed quote or failed model gets the same safe fallback as a miss.
            try:
                quote = writer.invoke({"question": query, "passage": found["answer"]}).strip()
                if quote != found["answer"]:
                    found = retrieve("")
                else:
                    found["answer"] = quote
            except Exception:
                found = retrieve("")
        return {"answer": found, "transcript": [found["answer"]], "path": ["rag"]}

    def detail(s):
        try:
            result = extractor.invoke({"reply": s["reply"]})
            step = {"details": result.model_dump(), "path": ["detail"]}
            if provider == "gemini":
                step["gemini"] = live.evidence
            return step
        except Exception as error:
            if fail:
                raise  # Keep an intentionally failed run red in LangSmith.
            # Fail closed if a local model is down or returns malformed output.
            return {"error": f"Extraction failed ({type(error).__name__}). Check manually.",
                    "path": ["detail"]}

    def decision(s):
        action, reason, refill = choose(s, store)
        log = {"action": action, "reason": reason, "refill": refill,
               "human": action in ("handoff", "away", "opt_out")}
        return {"decision": log, "transcript": [reason], "path": ["decision"]}

    graph = StateGraph(State)
    for name, fn in [("calling", calling), ("detail", detail), ("rag", answer_question),
                     ("decision", decision), ("human", human)]:
        graph.add_node(name, fn)
    graph.add_edge(START, "calling")
    graph.add_conditional_edges("calling", after_key, ["detail", "decision"])
    graph.add_conditional_edges("detail", lambda s: "rag" if (s.get("details") or {}).get("question")
                                else "decision", ["rag", "decision"])
    graph.add_edge("rag", "decision")
    graph.add_conditional_edges("decision", lambda s: "human" if s["decision"]["human"] else END,
                                ["human", END])
    graph.add_edge("human", END)
    return graph.compile()


def execute(store, graph, run, customer, key, reply, trace_id=None):
    call_id = store.record(run, customer, key, reply)
    inputs = dict(run=run, customer=customer, key=key, reply=reply)
    try:
        # The graph and outbox commit together. Delivery runs after commit, so
        # MongoDB never sees a schedule that PostgreSQL has rolled back.
        with store.db.transaction():
            config = {"run_name": f"repair-C{customer:02}"}
            if trace_id:
                config["run_id"] = trace_id
            result = graph.invoke(inputs, config=config)
            doc = {"_id": call_id, **result}
            store.queue(doc)
    except OutputParserException:
        # The failure demo deliberately aborts the graph. Save a real review
        # document after rollback, then propagate the original error to the CLI.
        doc = {"_id": call_id, **inputs, **calling(inputs),
               "decision": {"action": "handoff", "human": True, "review": "open",
                            "reason": "Model output failed validation.", "refill": ""}}
        doc["path"].extend(["detail_error", "human"])
        with store.db.transaction():
            store.queue(doc)
        store.flush()
        raise
    store.flush()
    return doc
