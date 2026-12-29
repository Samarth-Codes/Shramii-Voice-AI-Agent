# Shramii | Repair visit confirmation

A text-only CLI for ten booked visits, three technicians and four waiting customers. It simulates the phone menu and follow-up in Hindi or English, makes a decision with a reason, and prints tomorrow's confirmed dispatch list in India time. All IDs, replies and prices are fictional. No phone integration, training or paid model is needed.

[Flow diagram](docs/flow.pdf) · [One-page integration design](docs/integration.pdf) · [Run report](docs/results.md) · [Checklist](docs/checklist.md) · [Demo](docs/demo.md) · [Review guide](docs/review.md)

**Pretrained model run.** The [Gemini results](docs/gemini-results.md) cover all eight required behaviours, two controls and two additional free-text examples. The saved CLI evidence is in [gemini-run.json](docs/gemini-run.json). The default demo stays offline so rehearsal never spends quota.

## On this prepared Windows laptop

Use a fresh PowerShell window in the project. Keep the same window through shutdown. The environment script redirects temporary files and caches into the project for this session. It does not install a Windows service or edit system settings.

~~~powershell
Set-Location -LiteralPath 'D:\intern assignments\Shramii-Voice-AI-Agent'
. .\scripts\env.ps1
python scripts/servers.py start
python -m agent demo
python -m agent show
python -m unittest -v
python scripts/servers.py stop
~~~

The first demo creates the tables. Each demo seeds a new simulation ID and preserves previous data. The show command reads the last run with a response. Copy the printed ID before running tests, since they create their own simulations. Closing PowerShell resets the process environment.

## New checkout on Windows x64

Use a fresh directory on D: and an existing Python 3.11 x64 installation. In PowerShell from that directory run the following once. The pinned dependencies come from PyPI. The included portable server setup needs curl.exe, tar.exe and about 1.2 GB of downloads, plus room to unpack the archives. The helper verifies both SHA-256 digests before extraction.

~~~powershell
. .\scripts\env.ps1
python -m venv --copies .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\scripts\download.ps1
python scripts/servers.py start
python -m agent demo
python -m agent show
~~~

When finished, run **python scripts/servers.py stop**. Both private servers use 127.0.0.1. PostgreSQL 16.16 uses port 55439 with a generated local password. MongoDB 8.0.18 uses port 27039 without authentication. This setup is for a trusted, single-user laptop and synthetic data only. The launchers never target an existing service on the standard ports. The archives, passwords, logs, database files, caches and virtual environment are excluded from Git. For startup issues inspect .local/postgres.log, .local/mongo-start.log and .local/mongo.log.

## Try one call

Start the servers first. An interactive call prompts for a key and follow-up. For a scripted call use the flags below. The four slots are 09:00, 11:00, 14:00 and 16:00. Each call starts a fresh ten-visit simulation unless you pass an existing run ID.

~~~powershell
python -m agent call
python -m agent call --key 3 --reply 'एसी खराब है, बैंक के पास, 4 बजे'
python -m agent call --key 1 --reply 'Washer leaking, near Gate 2, 9 am, How can I pay?'
python -m agent call --key none
python -m agent call --key 7
python -m agent call --key 2
python -m agent demo --json
~~~

To inspect or continue an existing simulation replace RUN_ID with the value printed by the CLI. Customer 8 in the demo is suppressed. The second command below should refuse contact and exit with status 2.

~~~powershell
python -m agent show --run RUN_ID --customer 10
python -m agent call --run RUN_ID --customer 8 --key 1 --reply 'retry'
~~~

## How it works

1. **Call.** The CLI saves the key and raw response first. LangGraph begins with a bilingual follow-up for 1 or 3. Cancellation, no answer and wrong keys go straight to a decision. Missing and invalid keys reserve capacity for retry without dispatching anyone.
2. **Details.** A LangChain prompt and Pydantic schema extract the issue, landmark, slot, intent, urgency, uncertainty and question. The default SimpleChatModel is a limited deterministic test double using phrases and regular expressions. Put the issue first, then a landmark such as "near Gate 2" or "मंदिर के पास", then the time. It does not understand arbitrary speech or every paraphrase.
3. **Retrieval.** The question branch searches phrases in [the FAQ](data/faq.json) and [the price list](data/prices.json). Gemini mode returns the exact matching passage directly. The offline and local providers pass a match to a second LangChain prompt and accept only an exact quotation. Missing, conflicting or changed evidence routes to review. An inspection charge cannot stand in for a repair estimate.
4. **Decision.** Clear instructions take priority over the initial key. An opt-out blocks further calls in that simulation. A hazard, missing field, ambiguous time or full slot opens a review. The initial reservation remains held. An explicit absence releases the visit and opens a rebooking review. A cancellation or successful move can also release capacity. An open review is a saved queue item, with no real notification.
5. **Schedule.** Each run represents an independent copy of the business. C01 through C10 start held. T1, T2 and T3 each cover 09:00, 11:00 and 14:00. T1 also covers 16:00. The first available technician is tried after the original technician. C11 through C14 have pre-accepted any opening and are taken in queue order. Only confirmed rows enter the schedule. Tomorrow is calculated with Asia/Kolkata at runtime.

### Pretrained Gemini provider

**python -m agent demo --provider gemini** uses [Gemini 3.5 Flash-Lite](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite) through [LangChain's ChatGoogleGenerativeAI](https://docs.langchain.com/oss/python/integrations/chat/google_generative_ai). The fixed model ID is **gemini-3.5-flash-lite**. LangChain calls the Gemini Developer API directly with a JSON schema. Pydantic validates the response and the code checks that extracted text came from the current reply. The model has no database access. No fine-tuning occurs.

**Review the existing evidence without sending anything.** Run the following from the prepared project. These two checks can run with both databases stopped.

~~~powershell
python -m tests.check_gemini
python -m unittest -v tests.gemini_guard
~~~

The first command checks the saved CLI report locally. The second uses a dummy credential and intercepts calls at the SDK boundary to check the request format and stopping behaviour. Neither makes a new Gemini request. The 19 database and policy tests still use the reproducible offline model.

**For a new authorized run only**, start the two local databases as above. Check [the pricing page](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.5-flash-lite), [the project's billing tier](https://ai.google.dev/gemini-api/docs/billing), and [AI Studio quota](https://aistudio.google.com/rate-limit) first. The key alone cannot establish that the project is unbilled. Use only an unbilled Free-tier project with capacity for nine requests at four per minute. Free-tier data may be used to improve Google products. Cancel if uncertain.

~~~powershell
python -m agent demo --provider gemini --json | Set-Content -Encoding utf8 .local\my-gemini-run.json
python -m tests.check_gemini .local\my-gemini-run.json
~~~

The centered Windows dialog **Shramii | Gemini Free Tier** requires explicit confirmation and masked entry. Cancel or Esc exits before sending anything. No key belongs in a command, URL, file, chat, screen recording or environment variable. Only the fixed synthetic replies, extraction instructions and schema go to Google. The Gemini path has tracing disabled. The existing private LangSmith runs demonstrate the offline paths.

Seven replies in the ten-call demo require extraction. A wrong key, no answer and keypad cancellation skip Gemini. Two additional English and Hindi replies use separate schedules. A digest check blocks edited inputs. Each request has one attempt, a 40-second timeout and a minimum 16-second gap between starts. A provider, quota or validation failure stops the run after saving the affected decision. The CLI returns exit code 2 for cancellation or failure. Inspect any partial results before considering another authorized run. It never silently substitutes offline responses. A later model revision or a new phrasing can produce different fields, even with the same schema.

### Optional local provider

The alternate provider uses LangChain ChatOpenAI against an already-running **local** OpenAI-compatible server at 127.0.0.1:1234/v1. Use a model supporting JSON Schema responses and set its actual loaded ID. No cloud key is needed. An unavailable or malformed model response goes to human review.

~~~powershell
python -m agent call --provider local --model YOUR_LOCAL_MODEL_ID --key 1 --reply 'Washer leaking, near Gate 2, 9 am'
~~~

[Ten bilingual JSONL input/output examples](data/training.jsonl) use the same schema. The suite validates them with Pydantic. They are sample data only.

## Storage and demo queries

**PostgreSQL** owns customers, technicians, visits, waiting order and raw call responses. These records need foreign keys and transactions. See [schema.sql](data/schema.sql) and [the exact parameterized schedule query](data/schedule.sql). In a transaction the decision locks the visit, tries the requested time and refills any release. A partial unique index on run, technician, day and slot covers both held and confirmed visits. A savepoint rolls back a colliding attempt, preserving the earlier slot. The waiting row is locked before assignment. A run ID separates independent simulations, never competing calls inside one run.

~~~sql
SELECT technician, slot, customer
FROM final_schedule
WHERE run = 'RUN_ID'
  AND day = (now() AT TIME ZONE 'Asia/Kolkata')::date + 1
ORDER BY technician, slot;
~~~

**MongoDB** stores the variable-length transcript, structured details, retrieval source, graph path and decision together. The PostgreSQL call ID is the document ID. For the demonstration, **python -m agent show** executes both database reads and prints one full document plus the review queue. It uses the saved visit date so an old run can still be inspected. Equivalent MongoDB queries in the shramii database are below.

~~~javascript
db.calls.findOne({run: "RUN_ID", customer: 10})
db.calls.find({run: "RUN_ID", "decision.human": true}, {customer: 1, decision: 1})
~~~

The two stores do not share a transaction. PostgreSQL commits an outbox document with each decision. After commit the CLI upserts it into MongoDB and removes the queued copy only after acknowledgement. If MongoDB is unavailable, restart it and run **python -m agent sync**. Replaying the same ID avoids duplicate documents. A crash after the initial raw input but before a decision can leave a pending response for manual reconciliation.

## LangSmith

Two private traces have been verified for this assignment. The workspace owner has the links separately. Use the following commands for offline rehearsal. Only run an upload for a new, explicitly authorized pair.

Normal commands disable inherited tracing. Both rehearsals below use only the fixed fictional C01 reply and the deterministic model. The second returns exit status 1 on purpose. An invalid slot and missing fields fail Pydantic validation inside the graph. A separate transaction stores a human review after rollback.

~~~powershell
python -m agent trace success
python -m agent trace failure
~~~

For authorized private tracing, replace the rehearsals with the following two commands. Enter a LangSmith key in the hidden terminal prompt, never in a file, shell command or chat. These commands default to AWS US. For other regions use --region us, eu or apac. Access to the project list is checked before sending. Check the run IDs in the **shramii-synthetic** project and confirm success or failure before copying private links. A local ID is insufficient evidence. The commands do not publish a trace or produce a public share link. Do not repeat uploads that have already succeeded.

~~~powershell
python -m agent trace success --upload --region aws-us
python -m agent trace failure --upload --region aws-us
~~~

## Limits

This is a simulation with text input, simple keyword safety checks, fixed service windows, no travel-time optimization, no live calling or background retry worker. The nine Gemini extractions are a small functional check. Broader accuracy across unseen languages and phrasing is unmeasured. Production authentication, consent, webhook replay and integration boundaries are covered in the one-page proposal. AI assistance was used to develop and test this project. Review the source and rerun the tests before presenting it.
