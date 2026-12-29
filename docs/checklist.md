# Requirement checklist

| Requirement | State | Evidence |
|---|---|---|
| Synthetic text calls for ten visits, three technicians, four waiting | Verified | data/calls.json, Store.seed, docs/demo-run.json |
| Exact menu, all choices, invalid input and no answer | Verified | agent/graph.py, tests 01–03 and 09 |
| Hindi and English issue, landmark and slot JSON | Verified for the supplied examples | agent/details.py, tests 10, 13, 15 and 17 |
| Real LangGraph state, conditional edges and human handoff | Verified | docs/flow.pdf, agent/graph.py, saved path arrays |
| LangChain prompts, structured output and configurable model | Verified with pretrained Gemini and deterministic offline mode | agent/gemini.py, docs/gemini-run.json. The optional local server used an HTTP fixture |
| FAQ and price retrieval with unknown-answer fallback | Verified | data/faq.json, data/prices.json, tests 07, 10 and 18 |
| Decisions, one-line reasons, waitlist and dispatch | Verified | docs/results.md and docs/demo-run.json |
| PostgreSQL schema and schedule by technician | Verified | data/schema.sql, data/schedule.sql, CLI show command |
| No duplicate active slot under concurrent requests | Verified | Partial unique index and two-connection test 12 |
| MongoDB transcript, details, log, example and human query | Verified | agent/store.py, README, test 11 |
| Rollback and retry after delivery interruption | Verified | Tests 14 and 16. Replay simulates a lost acknowledgement |
| All eight assignment cases | Passed in both modes | docs/results.md, docs/test-run.txt, docs/gemini-results.md |
| Two extra free-text cases and model attribution | Passed on Gemini | data/gemini-edges.json and tests/check_gemini.py |
| Synthetic-only, cancellation, rate cap and safe failure | Guarded in code | agent/gemini.py, two SDK fixture checks in tests/gemini_guard.py |
| Ten JSONL training examples in both languages | Verified | data/training.jsonl and test 15 |
| Flow diagram and one-page integration proposal | Ready | docs/flow.pdf and docs/integration.pdf |
| Two LangSmith traces | Verified privately | Separate offline success and injected failure. Gemini tracing stayed disabled |
| Repository, setup, architecture and review | Ready locally | README.md and docs/review.md |
| Three-minute recording | Recorded (author-reported) | Provided separately; check playback and duration |
| External review access, sharing and submission | Repository published; submission pending | Provide the video and two private LangSmith trace links directly to the reviewer. Do not publish trace URLs or credentials in the repository |

Before the review, open the source in an IDE and explain the eight decisions in your own words. Check especially why a full request preserves the earlier slot, why an opt-out does not cancel a booking, and how the race test proves a database guarantee.
