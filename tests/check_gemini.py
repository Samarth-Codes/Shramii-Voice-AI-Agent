"""Check a saved Gemini CLI report locally. This command never calls Google."""
import json
from pathlib import Path
import sys

from agent.details import Details
from agent.gemini import MODEL, fixtures
from agent.knowledge import retrieve


def check(report):
    cases, extras, allowed = fixtures()
    docs = report["calls"] + report["edges"]
    assert report["provider"] == "gemini" and report["model"] == MODEL
    assert report["failure"] is None, report["failure"]
    assert report["attempts"] == len(allowed)
    assert len(report["calls"]) == len(cases) and len(report["edges"]) == len(extras)
    expected = [
        "invalid_key", "no_answer", "away", "handoff", "handoff",
        "handoff", "handoff", "opt_out", "cancelled", "confirmed",
        "rescheduled", "handoff",
    ]
    costs = []
    for i, ((key, reply), doc, action) in enumerate(zip(cases + extras, docs, expected), 1):
        assert (doc["key"], doc["reply"]) == (key, reply)
        assert doc["decision"]["action"] == action, (i, doc["decision"])
        assert doc["decision"]["human"] == (action in ("away", "handoff", "opt_out"))
        if key in ("1", "3"):
            # Policy can handle a hazard on its own. Require proof of structured
            # output as well, so the right decision alone cannot pass the check.
            assert "error" not in doc and "detail" in doc["path"]
            Details.model_validate(doc["details"])
            evidence = doc["gemini"]
            assert evidence["model"] == MODEL
            assert evidence["input_tokens"] > 0 and evidence["output_tokens"] > 0
            costs.append(evidence)
        else:
            assert doc["path"] == ["calling", "decision"] and "gemini" not in doc
        print(f"{i:02} | {action} | {'Gemini' if 'gemini' in doc else 'keypad only'}")

    assert docs[2]["details"]["intent"] == "away" and "C11" in docs[2]["decision"]["refill"]
    assert docs[3]["details"]["uncertain"] and docs[3]["details"]["slot"] is None
    assert docs[4]["details"]["slot"] == "09:00" and "full" in docs[4]["decision"]["reason"]
    assert docs[5]["details"]["urgent"]
    assert docs[6]["answer"] == retrieve(docs[6]["reply"]) and not docs[6]["answer"]["source"]
    assert docs[7]["details"]["intent"] == "opt_out"
    assert "C12" in docs[8]["decision"]["refill"]
    assert docs[9]["details"]["slot"] == "16:00" and "मंदिर" in docs[9]["details"]["landmark"]
    assert docs[9]["answer"] == retrieve("जाँच शुल्क कितना है?")
    assert report["schedule"] == [["T1", "16:00", "C10"], ["T3", "09:00", "C11"], ["T3", "14:00", "C12"]]
    assert docs[10]["details"]["slot"] == "16:00" and "water tower" in docs[10]["details"]["landmark"]
    assert docs[11]["details"]["urgent"] and "human" in docs[11]["path"]
    print("PASS | 8 required cases, 2 controls, 2 bilingual edge cases")
    print(MODEL, len(costs), "responses", sum(x["input_tokens"] for x in costs),
          "input tokens", sum(x["output_tokens"] for x in costs), "output tokens")


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Run without -O to enable checks.")
    path = sys.argv[1] if len(sys.argv) > 1 else "docs/gemini-run.json"
    check(json.loads(Path(path).read_text(encoding="utf-8-sig")))
