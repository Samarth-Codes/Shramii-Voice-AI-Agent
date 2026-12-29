"""CLI for local simulated calls, saved results and opt-in tracing."""
import argparse
from getpass import getpass
import json
import sys
from uuid import uuid4

from langchain_core.exceptions import OutputParserException
from langsmith import tracing_context
from psycopg import OperationalError
from pymongo.errors import PyMongoError

from .graph import ASK, GREETING, build, execute
from .store import DATA, Store, tomorrow


def arguments():
    parser = argparse.ArgumentParser(description="Synthetic repair visits only. No telephony.")
    commands = parser.add_subparsers(required=True, dest="command")
    demo = commands.add_parser("demo", help="Run all ten synthetic calls in a fresh simulation")
    call = commands.add_parser("call", help="One interactive or scripted synthetic call")
    call.add_argument("--customer", type=int, choices=range(1, 11), default=1)
    call.add_argument("--key", help="1, 2, 3, any wrong key or 'none' for no answer")
    call.add_argument("--reply")
    call.add_argument("--run", help="Continue an existing run instead of creating a fresh one")
    show = commands.add_parser("show", help="Read saved schedule, document and human queue")
    show.add_argument("--run", help="Defaults to the most recent run with a response")
    show.add_argument("--customer", type=int, default=10)
    for cmd in (call, demo, show):
        cmd.add_argument("--json", action="store_true")
    for cmd in (call, demo):
        providers = ["offline", "local"] + (["gemini"] if cmd is demo else [])
        cmd.add_argument("--provider", choices=providers, default="offline")
        cmd.add_argument("--model", default="local-model")
    trace = commands.add_parser("trace", help="Rehearse a synthetic success or an injected failure")
    trace.add_argument("scenario", choices=("success", "failure"))
    trace.add_argument("--region", choices=("aws-us", "us", "eu", "apac"), default="aws-us")
    trace.add_argument("--upload", action="store_true", help="Send this synthetic trace to LangSmith")
    commands.add_parser("sync", help="Retry delivery of pending documents to local MongoDB")
    return parser.parse_args()


def show(store, args):
    run = args.run
    if not run:
        row = store.db.execute("SELECT run FROM call_responses ORDER BY id DESC LIMIT 1").fetchone()
        if not row:
            raise ValueError("Run a demo first.")
        run = row[0]
    row = store.db.execute("SELECT day FROM visits WHERE run=%s LIMIT 1", (run,)).fetchone()
    if not row:
        raise ValueError("Unknown simulation ID.")
    day = row[0]  # Replaying a saved run later must use its original date.
    schedule = store.schedule(run, day)
    document = store.calls.find_one({"run": run, "customer": args.customer}, sort=[("_id", -1)])
    reviews = store.reviews(run)
    result = dict(run=run, day=str(day), schedule=schedule, document=document, reviews=reviews)
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
        return
    print(f"PostgreSQL | {run} | {day} | technician, time, customer")
    for booking in schedule:
        print("  ", *booking)
    print("MongoDB | saved call")
    print(json.dumps(document, indent=2, ensure_ascii=False))
    print("MongoDB | human reviews")
    for review in reviews:
        print(f"  C{review['customer']:02}", review["decision"]["reason"])


def simulate(store, args):
    graph = build(store, args.provider, args.model)
    if args.command == "demo":
        run = store.seed()
        cases = enumerate(json.loads((DATA / "calls.json").read_text(encoding="utf-8")), 1)
    else:
        run = args.run or store.seed()
        # Ask for synthetic input only. Check suppression before showing the prompt.
        allowed = store.db.execute("SELECT NOT do_not_call FROM customers WHERE run=%s AND id=%s",
                                   (run, args.customer)).fetchone()
        if not allowed or not allowed[0]:
            raise ValueError("Contact blocked or customer unknown.")
        key = args.key
        if key is None:
            key = input(GREETING + " (Enter for no answer) ").strip() or "none"
        reply = args.reply
        if key in ("1", "3") and reply is None:
            reply = input(ASK + " ")
        cases = [(args.customer, (None if key == "none" else key, reply or ""))]
    docs = []
    for customer, (key, reply) in cases:
        doc = execute(store, graph, run, customer, key, reply)
        docs.append(doc)
        if not args.json:
            log = doc["decision"]
            print(f"C{customer:02} | {log['action']} | {log['reason']}", log["refill"])
            if doc.get("answer"):
                print("   ", doc["answer"]["answer"], doc["answer"]["source"] or "(no source)")
            if args.command == "call":
                print(json.dumps(doc, ensure_ascii=False, indent=2))
    schedule = store.schedule(run)
    if args.json:
        print(json.dumps(dict(run=run, day=str(tomorrow()), calls=docs, schedule=schedule),
                         ensure_ascii=False))
    else:
        print(f"\nRun {run} | dispatch for {tomorrow()} | {len(schedule)} confirmed")
        for row in schedule:
            print("  ", *row)
        print(f"Inspect: python -m agent show --run {run} --customer {customer}")


def verify(client, trace_id, failed):
    """A local UUID does not prove delivery. Read the completed root run back."""
    import asyncio
    import time

    async def lookup():
        project = client.read_project(project_name="shramii-synthetic")
        project_id = str(project.id)
        saved = await client.runs.retrieve(str(trace_id), project_id=project_id,
                    selects=["ID", "NAME", "END_TIME", "STATUS", "ERROR", "TRACE_ID"])
        if str(saved.id) != str(trace_id) or not saved.end_time or bool(saved.error) != failed:
            return None
        link = await client.runs.get_url(str(saved.id), project_id=project_id,
                                         trace_id=str(saved.trace_id))
        return link.url

    for delay in (1, 2, 4):
        time.sleep(delay)  # Newly posted traces can take a moment to appear.
        try:
            url = asyncio.run(lookup())
            if url:
                print("Verified private trace", url)
                return True
        except Exception as error:
            print("Lookup unavailable", type(error).__name__)
    print("Check this ID in shramii-synthetic before retrying.")
    return False


def trace(store, args, client=None, trace_id=None):
    # No arbitrary text or external LLM is allowed in this command.
    if args.upload and client is None:
        from langsmith import Client
        key = getpass("Approved LangSmith key for this synthetic run (hidden): ").strip()
        if not key:
            raise ValueError("A project tracing key is required for --upload.")
        prefix = {"aws-us": "aws.", "us": "", "eu": "eu.", "apac": "apac."}[args.region]
        client = Client(api_key=key, api_url=f"https://{prefix}api.smith.langchain.com")
        # Reject a mismatched region or inaccessible workspace before uploading.
        try:
            client.request_with_retries("GET", "/sessions",
                params={"name": "shramii-synthetic", "limit": 1})
        except Exception as error:
            print("Check LangSmith region and project access.", type(error).__name__)
            return 2
    failed = args.scenario == "failure"
    run, trace_id = store.seed(), trace_id or uuid4()
    graph = build(store, fail=failed)
    print(f"Simulation {run} | graph run {trace_id} | {'upload requested' if client else 'offline'}")
    code = 0
    try:
        with tracing_context(enabled=args.upload, project_name="shramii-synthetic", client=client):
            result = execute(store, graph, run, 1, "1", "Washer leaking, near Gate 2, 9 am",
                             trace_id=trace_id)
            print(result["decision"]["reason"])
    except OutputParserException:
        print("Injected invalid JSON fields failed validation. Saved for human review.")
        code = 1
    if client:
        from langchain_core.tracers.langchain import wait_for_all_tracers
        wait_for_all_tracers()
        client.flush()
        if not verify(client, trace_id, failed):
            return 2
    return code


def main():
    args = arguments()
    try:
        with Store() as store:
            if args.command == "show":
                show(store, args)
            elif args.command == "sync":
                print("Delivered", store.flush(), "pending documents.")
            elif args.command == "trace":
                return trace(store, args)
            else:
                if args.provider == "gemini":
                    from .gemini import run_gemini
                    return run_gemini(store, args)
                simulate(store, args)
    except (FileNotFoundError, OperationalError):
        print("Database unavailable. Run python scripts/servers.py start first.", file=sys.stderr)
        return 2
    except PyMongoError as exc:
        print(f"MongoDB unavailable ({type(exc).__name__}). Restart it and run python -m agent sync.",
              file=sys.stderr)
        return 2
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
