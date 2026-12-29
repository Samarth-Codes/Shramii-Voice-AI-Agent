# Three-minute recording script

Record your own screen and voice after checking every claim. Use the time ranges as hard cuts. Rehearse at about 120 spoken words per minute and leave the spare seconds in each segment for pointing. Stop at 03:00.

## Before recording

- Open the files mentioned below in order. Zoom until each query and the terminal text are legible. Keep credentials, the .local directory, notifications and unrelated tabs off screen.
- Use the README to start both servers and run **python -m unittest -v** first. Keep the real output open in terminal A.
- In terminal B run **python -m tests.check_gemini**. Open **docs/gemini-run.json** at C10. In terminal C on the prepared laptop run **python -m agent show --run d63389cf9006 --customer 10**. This reads the saved live run after restart. The bundled JSON works on another machine. No API call or key entry is needed to record.
- Keep the two verified private LangSmith views ready. They show separate offline rehearsals. Never show an API key or enable public sharing.

## 00:00–00:20 | docs/flow.pdf

“This text simulation covers ten repair bookings, three technicians and four waiting customers. I used AI assistance during development. I’ll show the saved results of a real Gemini run and the offline tests that check scheduling.”

## 00:20–00:40 | agent/graph.py

“LangGraph routes confirmations and reschedules to the detail agent. The other keys skip extraction. LangChain requests structured JSON from Gemini 3.5 Flash-Lite. Pydantic validates it. Code handles consent, hazards and booking decisions.”

## 00:40–01:05 | Terminal B and data/calls.json

“This command checks the saved Gemini results. Three keypad paths skipped the model. Seven follow-ups and two extra bilingual cases used nine real requests. Customer three will be away, so eleven fills that slot. Unclear times, full slots and hazards go to review. Customer eight opts out.”

## 01:05–01:30 | Terminal C, C10 document

“Look at the Hindi reply. Gemini extracted a fridge issue, a temple landmark and four PM. Here are the model and token counts. The ₹299 inspection fee comes from our price list. The total repair cost is unknown, so a person handles that question.”

## 01:30–01:55 | data/schema.sql, data/schedule.sql and terminal C

“PostgreSQL owns the schedule. This unique index protects held and confirmed slots. A cancellation, the waiting-list update and the replacement booking commit together. The query sorts confirmed visits by technician and time. Only three visits are confirmed. The other seven original reservations are held and excluded from dispatch.”

## 01:55–02:15 | agent/store.py and terminal C

“MongoDB keeps the transcript, JSON, evidence source and decision together. This filter finds the six human cases. The SQL outbox keeps a copy until Mongo acknowledges delivery. Reusing the call ID lets us retry without duplicating the document.”

## 02:15–02:35 | Terminal A and tests/test_agent.py

“The nineteen offline tests include all eight required behaviours. Two separate database connections race for one free slot. Exactly one wins. There are also checks for rollback, persistence after the CLI exits and all ten bilingual JSONL examples.”

## 02:35–02:50 | Private traces from separate offline scenarios

“These two private traces use the offline test model. One confirms a visit. The other deliberately returns invalid fields. Validation fails, the graph rolls back, and a human review is saved.”

## 02:50–03:00 | docs/integration.pdf

“The production proposal adds signed callbacks, duplicate protection and conflict handling. The simulator makes no real calls. Thanks for watching.”

After recording, check the duration, hide or re-record any personal information, and stop both servers.
