# Live Gemini check | 28 December 2026

**All eight required behaviours passed** in run **d63389cf9006** for 29 December 2026. The CLI also passed the cancellation and Hindi confirmation controls and two free-text edge cases. PostgreSQL and MongoDB were real local servers. The human queue remained local. No new LangSmith traces were uploaded.

## What was measured

The command **python -m agent demo --provider gemini --json** ran the existing LangGraph flow. LangChain 1.7.1 used langchain-google-genai 4.6.1 and google-genai 3.12.0. The service returned **gemini-3.5-flash-lite** on all nine model responses. Seven main calls and two independent edge cases needed extraction. The other three routes used keypad logic alone.

The [CLI capture](gemini-run.json) contains synthetic replies, model-reported token counts, structured fields, graph paths, decisions and the final schedule. The [local evidence check](gemini-check.txt) counted **1,829 input tokens and 508 output tokens**. All nine responses passed validation without a retry, quota error or fallback. This run followed the masked Free-tier confirmation. The program cannot independently verify the billing account or guarantee future quota.

| Case | Input | Model observation | Actual outcome |
|---|---|---|---|
| 1 | Wrong key 7 | Skipped | Invalid key saved, slot held |
| 2 | No answer | Skipped | Null key saved, slot held |
| 3 | Will be away after pressing 1 | Intent away | Review opened and C11 assigned the released 09:00 slot |
| 4 | Maybe after lunch | Uncertain, null slot | Human clarification |
| 5 | Request 09:00 | Washer leaking, Gate 5, 09:00 | All three busy, old 11:00 hold retained |
| 6 | Burning smell | Urgent, 11:00 | Immediate human review |
| 7 | Total repair cost | Question copied verbatim | No source, no quote, human review |
| 8 | Stop calling | Intent opt_out | Future calls blocked, non-call review |
| 9 | Cancel with key 2 | Skipped | C12 took the released 14:00 slot |
| 10 | Hindi fridge issue and fee question | मंदिर के पास, 16:00 | Confirmed with T1, local PRICE-1 quoted ₹299 |
| Extra EN | Free-form fridge issue near the blue water tower | “isn't cooling”, “blue water tower”, 16:00 | C01 moved to T2, C11 filled the old opening |
| Extra HI | वॉशिंग मशीन से धुआँ निकल रहा है | Urgent, नीले गेट, 09:00 | Human review and no dispatch |

## Independent checks

After both servers restarted, all twelve MongoDB documents and their PostgreSQL raw replies, actions and reasons matched the CLI capture. C08's suppression flag was true. The main run's human reviews were C03 through C08. The confirmed schedule was T1 at 16:00 for C10, T3 at 09:00 for C11 and T3 at 14:00 for C12.

**Offline regression** passed all 19 original tests in 9.887 seconds after the provider change. The [fresh test output](offline-regression.txt) records batch ba9ddaaeafc6 and race a72a3d8a8b4c. Only one of two concurrent claims persisted. A separate default CLI demo returned the same three bookings. Two additional SDK boundary tests used a dummy credential and intercepted calls to check structured parsing, the input allowlist, the attempt limit and a simulated 429. They do not count as live evidence.

## Recheck without another cloud call

~~~powershell
. .\scripts\env.ps1
python -m tests.check_gemini
python -m unittest -v tests.gemini_guard
python scripts/servers.py start
python -m agent show --run d63389cf9006 --customer 10
python -m unittest -v
python scripts/servers.py stop
~~~

The saved run ID works against the original laptop databases. The JSON evidence check is portable. The results cover these particular replies. For example, the English edge case omitted the appliance name from the extracted issue, and Hindi landmark wording differed from the offline parser. The raw replies remain available for review. Testing a larger unseen set would be necessary to estimate extraction accuracy.
