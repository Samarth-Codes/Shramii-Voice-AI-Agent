# Execution report | 28 December 2026

The [separate Gemini report](gemini-results.md) covers the live model and the regression run after installation. This page records the original deterministic baseline.

**19 of 19 tests passed in 8.813 seconds.** The integration suite ran in PowerShell on Windows with Python 3.11.0, LangGraph 1.3.6, LangChain 1.7.1, PostgreSQL 16.16 and MongoDB 8.0.18. Both databases were real local server processes. The standard test model was deterministic and offline.

- [Verbose unittest output](test-run.txt) records the ten-call test batch **44a02deef267** and the separate race **117e08d9f0ac**.
- [Full CLI JSON](demo-run.json) records a separate demo **ae33a32be7fa** with identical inputs and decisions. The saved visit date is 29 December 2026 in Asia/Kolkata. IDs change in new runs.
- Commands were **python -m unittest -v**, **python -m agent demo --json** and **python -m agent show --run ae33a32be7fa --customer 10 --json**. The last command works against the prepared local data. On a new machine, substitute the new demo ID.

## Required cases

| Case | Input | Observed action | Schedule or follow-up |
|---|---|---|---|
| 1 | Press 7 | invalid_key | Wrong key recorded. The 09:00 reservation stays held for retry. |
| 2 | No answer | no_answer | Null key recorded. The 09:00 reservation stays held for retry. |
| 3 | Press 1, then say “Actually, I will not be home” | away | Release C03, open a rebooking review and assign C11 to T3 at 09:00. |
| 4 | “Come sometime after lunch, maybe” | handoff | No exact time inferred. Ask for clarification and keep the hold. |
| 5 | Request 09:00 when full | handoff | All three technicians occupied. C05 keeps the original 11:00 hold. |
| 6 | Burning smell | handoff | Urgent reason saved for immediate review. No dispatch. |
| 7 | “How much will the repair cost?” | handoff | No supporting passage. The agent admits it does not know and sends the question to review. No price quoted. |
| 8 | “Do not call me again” | opt_out | Further contact blocked in this run. Keep the appointment on hold for non-call review. |

C09 cancelled, so C12 received T3 at 14:00. C10 confirmed in Hindi. The model extracted the fridge issue, मंदिर and 16:00, and quoted ₹299 for inspection from PRICE-1. Human reviews were saved for C03 through C08. C13 and C14 remained on the waiting list.

## Dispatch returned by PostgreSQL

| Technician | Time | Customer | Reason |
|---|---|---|---|
| T1 | 16:00 | C10 | Original visit confirmed |
| T3 | 09:00 | C11 | First eligible replacement for C03 |
| T3 | 14:00 | C12 | Next eligible replacement for C09 |

Seven other original reservations remain held. T2 has no confirmed visits. A separate available-slot reschedule moved C01 to T2 at 16:00 and gave the old T1 opening to C11.

## Data integrity checks

- **Concurrency.** Two transactions started at a barrier and tried to update different visits into T2 at 16:00. The first result was false and the second was true. A fresh SQL query found exactly one occupant, C02. The winner may vary.
- **Rollback.** An injected exception after cancellation and refill left zero confirmed visits and all four waiting customers in that separate simulation.
- **Persistence.** A fresh CLI process read the schedule, a saved document and six reviews. The suite compared all ten stored documents with the CLI results. After stopping and restarting both servers, the archived schedule and C10 document matched the CLI JSON exactly. The same six reviews were still present.
- **Replay.** Requeuing a delivered document and flushing the outbox preserved the document count at ten.
- **Grounding.** A temporary in-memory price change altered the answer. An unsupported total did not receive the inspection fee.
- **Validation.** All ten JSONL outputs passed schema validation and matched the deterministic extraction results. This checks the fixtures, not general language accuracy.

## Trace evidence and limits

The two authorized synthetic LangSmith root runs were retrieved from the AWS US workspace with HTTP 200 and completed statuses **success** and **error**. The failure was intentional. The model returned an invalid slot and omitted required fields. The graph raised a validation error. MongoDB subsequently contained an open review and the failed run had no dispatch. Private URLs are stored separately for the workspace owner. No public sharing was enabled.

A temporary local HTTP fixture exercised the optional OpenAI-compatible transport for extraction and quoting. This original baseline used no trained model. The tests did not place calls, exercise live telephony, send customer data, measure language accuracy or test the production integration proposal.
