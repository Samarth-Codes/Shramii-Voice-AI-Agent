# Twenty-minute code review

Use this as a rehearsal. Open each file, predict the next state, and check the real output. Walk through what you understand in your own words. Disclose AI assistance and distinguish your observations from assumptions.

| Time | File | What to show and verify |
|---|---|---|
| 00:00–01:30 | README.md, scripts/env.ps1, scripts/download.ps1, scripts/servers.py | Point to the D: environment, server versions, loopback ports and start/stop commands. Explain why this demo uses synthetic data and why the Mongo instance should stay private. |
| 01:30–03:00 | data/calls.json, agent/__main__.py | Map array positions to C01–C10. Run the demo. Find the command that prints the simulation ID, then show how a second process retrieves it. |
| 03:00–05:30 | agent/graph.py, docs/flow.pdf | Start at execute. Find the raw write before the transaction. Follow C01 past the detail node and C07 through retrieval into human review. Trace the path reducer that appends steps. |
| 05:30–07:30 | agent/details.py, agent/gemini.py, data/training.jsonl | Read C10. Explain the Gemini schema, strict validation and substring check. Compare its landmark with the deterministic parser. Explain the purpose of the nine-request cap. |
| 07:30–09:00 | agent/knowledge.py, data/faq.json, data/prices.json | Compare a supported inspection fee with an unknown total. Find the single-match requirement and the check on the generated quote. |
| 09:00–11:00 | agent/graph.py, choose and human | Follow danger, changed mind and opt-out cases. Explain why an open review holds a visit except when absence explicitly releases it. Point to the database flag checked before repeat contact. |
| 11:00–13:00 | data/schema.sql, data/schedule.sql | Draw one technician's slots. Find the unique index and explain its predicate. Compare held, confirmed and released rows with the dispatch view. |
| 13:00–15:30 | agent/store.py | Trace C05 through each savepoint and C09 through the locked waiting row. Explain how the outbox survives a Mongo outage. Read one stored document and query reviews. |
| 15:30–17:30 | tests/test_agent.py, tests/check_gemini.py, tests/gemini_guard.py | Explain the two-connection race. Distinguish the 19 offline tests from the saved Gemini check and two intercepted SDK tests. Show the model ID and tokens in docs/gemini-run.json. |
| 17:30–19:00 | agent/__main__.py, trace | Show the fixed input, the explicit tracing switch and the failure injection. Explain the difference between a handled customer exception and a failed execution. Show only verified private traces when authorized. |
| 19:00–20:00 | docs/integration.pdf | Follow one event from booking API to webhook, then explain one idempotency rule, one stale booking conflict and one production limitation. |

## Questions to answer aloud

**Why use a graph instead of one model request?** A key can skip extraction. Only a question needs retrieval. State and route names show why a review happened. Deterministic code controls capacity and consent.

**Can a model double-book the technician?** The model proposes a time. The database arbitrates writes. A partial unique index rejects a second active reservation for that technician, date and slot inside the same simulation.

**Why include run in the index?** Every simulation represents a new synthetic business snapshot. Two operators in the same snapshot share the same index scope. A real platform would use the actual business or tenant ID.

**Why both locks and a unique index?** The row lock serializes edits to a visit or waiting entry. Two different visits have different rows and may still compete for one slot. The index protects that cross-row rule.

**What happens when all three technicians are busy?** Each colliding update rolls back to its savepoint. The previous reservation survives. A reviewer can offer alternatives without promising the full slot.

**Why only three dispatches from ten calls?** Seven originals remain held. C03 and C09 free slots that go to C11 and C12. C10 confirms. The two replacements and one original make three.

**What did Gemini do?** The pretrained gemini-3.5-flash-lite model extracted seven follow-ups and two extra replies. I used LangChain's native JSON Schema mode. No training occurred. The ten JSONL pairs are examples. Offline mode uses limited rules and the optional local adapter was checked only against a fixture.

**Why are there nine requests for twelve cases?** A wrong key, no answer and direct cancellation skip extraction. The seven other main replies and the two extra inputs get independent model calls. The FAQ always stays local.

**How do I prove that Gemini was used?** Open docs/gemini-run.json for the saved CLI capture. Point out each Gemini response's model ID, token counts, fields and path. Run python -m tests.check_gemini for a local check. The two private traces are from separate offline scenarios. Reading a saved file does not contact Google.

**Why validate structured output?** JSON shape alone cannot guarantee meaning. Details rejects unsupported slots and incorrect types. The live adapter also checks extracted phrases against the reply. The graph independently checks obvious dangers, opt-outs and absence. Gemini can still omit context. For instance, it extracted “isn't cooling” without naming the fridge in the English edge case.

**What happens if the quota runs out?** The current call retains a failure reason and the run stops with exit code 2. No automatic retry or model substitution occurs. Use the saved report or start a separate offline run. The masked prompt relies on the owner checking that billing is disabled.

**What makes this retrieval grounded?** In Gemini mode the reply's question selects a local passage which is quoted exactly. In the other modes the second model's answer must match that passage. The test temporarily changes the price text and confirms that the output changes too. A miss gets a human, never a guessed amount.

**Can the databases disagree?** Temporarily. PostgreSQL commits a queued document with the decision. The same document ID can be retried until Mongo acknowledges it. There is no distributed transaction or automatic background worker.

**What if the process dies during extraction?** The initial response is already committed as pending. An operator would reconcile pending records. A production worker would resume by event ID and guard against duplicate delivery.

**Does an opt-out cancel an appointment?** No. It suppresses calls in this simulation. The appointment stays held for non-call review. Production suppression must persist across days and queued retries.

**How is a failed trace different from C07?** C07 is a valid, handled handoff. The failure rehearsal deliberately produces invalid details and lets the validation exception escape the graph. A separate transaction records the review.

**What would you improve next?** Test unseen Hindi and mixed-language phrases, add production authentication and suppression, and account for travel time. Explain which of these is missing today.

## Short practical check

Compare the two saved runs first. C10's landmark is “मंदिर के पास” in the Gemini run and “मंदिर” offline. Both give the same 16:00 visit. Look at data/gemini-edges.json and predict the two routes before reading the results. Then predict the result of pressing 3 for C01 and asking for 16:00. Then run the Hindi example in the README. Explain why T1 is occupied, T2 gets C01, and C11 can fill the earlier opening. Repeat with an unknown cost question and verify the absence of a price in the answer. If a result surprises you, inspect the relevant test and source before the interview.
