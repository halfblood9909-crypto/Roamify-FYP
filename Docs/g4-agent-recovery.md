# G4: durable agent execution and browser resume

Implemented on 16 November 2026. Final live verification evidence is recorded in `g4-live-browser.json`; checkpoint transaction evidence is in `g4-checkpoint-transactions.json`.

## One execution queue

The seven-agent planning graph now runs in the existing M5 worker through `plan_jobs` with `mode=agent_plan`. The HTTP request only creates/reuses the job and returns **202**. There is no second business queue. Old synchronous `real_agent_runs` records remain readable/saveable as historical records; new jobs use `plan_jobs` as their state authority.

The real-mode worker queries only real agent jobs, so historical sample jobs cannot block recovery or produce fictional real-mode results. Bounded queries are materialized before model execution; a gRPC stream is not held open across a long Gemini call. Existing sample-mode worker dispatch remains available behind the existing product-mode guard.

## Native graph checkpoints

`FirestoreAgentSaver` implements LangGraph's synchronous `BaseCheckpointSaver` contract for this sequential, JSON-valued graph. It stores full checkpoints and pending node writes under `plan_jobs/{run_id}/agent_checkpoints`. It is an application adapter, not a claimed built-in Firestore LangGraph integration. No SQLite/Postgres service or pickle deserialization is introduced.

Checkpoint writes and the job's latest-checkpoint/progress pointer commit in one Firestore transaction. Each write verifies the current worker nonce, active lease, deadline and checkpoint generation. SHA-256 verifies stored JSON payload integrity. Raw model conversations, hidden thought/signature text, provider credentials and raw exception messages are not checkpointed. User notes and validated scope remain private owner data.

The graph uses synchronous checkpoint durability and resumes with `invoke(None, config)` on the same server-controlled thread ID. Completed checkpointed agents are reused. If a process dies during an unfinished agent, that agent's read/model calls may repeat; this is not an exactly-once guarantee for external transactions. No booking/payment tools are exposed.

Reference: [LangGraph checkpoint contracts, pending writes and error resume](https://docs.langchain.com/oss/python/langgraph/checkpointers).

## Worker leases, restart and cancellation

- Existing worker heartbeat: every five seconds; lease: twenty seconds.
- A dead worker's expired lease can be reclaimed with a fresh nonce. The old nonce cannot publish checkpoints, progress or a final result.
- The launcher now manages a hidden `worker-watchdog` process. It restarts only the verified workspace worker. Stop-Roamify disables supervision before stopping the watchdog/worker, so an intentional stop does not resurrect services.
- Each job has a fifteen-minute deadline. Transient failures allow up to three automatic attempts in a retry window; explicit failed-step retries preserve checkpoints, with eight attempts maximum overall.
- One active agent run per owner prevents accidental parallel duplicates. Idempotency keys bind to the complete request; a changed request cannot reuse a key. Retry cannot displace another active run.
- Cancellation is terminal and invalidates the worker nonce immediately. An already-started provider request may finish, but no later agent tool or result/checkpoint publication is allowed. Cancelled jobs are not resumed or retried.

## Freshness during recovery

Completed state is reused only when its dependencies still match:

| Changed/stale input | Decisions invalidated |
|---|---|
| Reviewed source-reference fingerprint | Supervisor and all specialists |
| Eligible quote IDs/revisions/content, including expiry | Accommodation onward |
| Forecast older than fifteen minutes, measured from original fetch time | Weather, Activities, Itinerary and Budget |
| Unavailable forecast observation older than five minutes | Weather and dependent decisions |

Final costing reloads the current registry and invokes the existing canonical calculator/fences. Unknown prices remain null. Changed/revoked/expired quotes cannot be promoted from a historical checkpoint into a fresh full-trip total. A cached forecast's age is not reset simply because its tool was called again.

## Browser behaviour

`GET /api/real/agent-plan/current` restores the signed-in owner's latest run. The browser stores only an owner-scoped run ID/dismissal flag, not tokens, trip content or prices. After reload, the UI restores scope from the server and polls the same run; it does not POST a second generation request.

The progress panel shows durable checkpoint counts, current agent, attempts/recovery, real tool-return/validation events, cancellation and failed-step retry. Temporary polling errors preserve the job and offer reconnect. A late poll cannot overwrite a cancellation or another user's view. Editing the draft does not mutate the submitted job; explicit restore returns to its scope. Historical saved itineraries remain separate from a running job and are labelled historical.

API routes:

- `POST /api/real/agent-plan` — signed owner + idempotency key; enqueue/reuse, 202.
- `GET /api/real/agent-plan/current` — owner-scoped discovery after reload.
- `GET /api/real/agent-plan/{id}` — progress/status and validated terminal result.
- `POST /api/real/agent-plan/{id}/cancel` — terminal, owner-only cancellation.
- `POST /api/real/agent-plan/{id}/retry` — resume a failed job's checkpoints, 202.
- `POST /api/real/agent-plan/{id}/save` — unchanged owner-only, idempotent saved-itinerary operation; incomplete/cancelled jobs cannot be saved.

## Verification

Offline/native-graph tests cover failed-node resume, completed-node reuse, stale forecast/source/quote handling, price invalidation and cancellation after a provider reply but before tool execution. Frontend tests cover owner-scoped reload restoration without duplicate POST, cancellation versus late polls and retrying the same failed job while preserving progress.

The isolated real-Firestore script uses an explicitly fake model and no production supplier offers; it verifies committed checkpoints, fresh lease recovery, stale-writer rejection and cancellation fencing, then removes only its QA collections. The real browser script uses disposable verified Firebase accounts and actual Gemini calls. It kills only a process verified by workspace, command, PID/creation time and ownership of the test job, then checks automatic restart, reload attachment, completed checkpoint reuse, completion, save/reopen, mobile layout, cancellation and cross-user rejection. No Windows screen-capture session is used.

Commands: `python -m scripts.verify_agent_checkpoints`, `node scripts/verify_g4_browser.mjs` (after preparing disposable browser fixtures). Screenshots: `Docs/design/g4/`.

G5 supplier reservations/payments, durable human transaction approvals, merchant webhooks and production deployment remain outside G4. This change does not claim a confirmed booking or a complete real supplier price where quotes are missing.


## Verified release outcome

67 backend tests and 42 frontend tests passed; production build passed. Real Firestore isolated tests verified checkpoint durability, recovery without replaying a completed Supervisor, stale-writer rejection, queue idempotency/admission, owner isolation, retry/deadline rules and cancellation fencing. Their explicitly offline model data was not published to production collections.

The live browser test killed the verified worker after a committed Supervisor checkpoint. The watchdog restarted it automatically, its expired lease was reclaimed as attempt 2, and the same run completed all seven agents with actual Gemini and available Open-Meteo data. Reload did not create a second generation request. The saved Supervisor output hash was identical after recovery. Save/reopen, mobile layout, cross-user denial and cancellation of a second running trip passed; the cancelled run remained terminal after reload and published no result. Unknown full-trip prices stayed null.

Existing live Gemini brief/weather, real-only pages and real Firebase requirement save/reopen/edit/resave/cross-tab checks passed. The original Google account remained enabled and linked, with its two existing saved trips intact; fresh interactive Google OAuth was not automated. Temporary browser users, their jobs/checkpoints/snapshots and isolated QA data were removed.

Intentional Stop-Roamify was also tested: supervision disabled, all owned services stayed stopped, and a subsequent Start restored API, frontend, worker and watchdog. Localhost is left running. Evidence: `g4-live-browser.json`, `g4-checkpoint-transactions.json`, `g4-queue-transactions.json`, `g4-existing-account-check.json` and `g4-lifecycle-check.json`.
