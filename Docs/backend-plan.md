# Roamify backend: complete implementation plan

Current execution update (11 November 2026): see [the eight-page backend plan](backend-eight-pages-plan.md) for current status, page/API mapping, local-startup prerequisite and revised delivery order. M1 is complete; M2 is next. Keep the milestone IDs below; implement M7 before the final M6 release when demo receipts are included.

27 October 2026 · Implementation handoff · FastAPI / plain Python agents / Firestore

Implementation update: M1 is now completed; see [M1 verification](m1-implementation.md) and [milestone checklist](backend-checklist.md). The remaining sections preserve the full target architecture; M2 is the next implementation step.

This is the plan for completing the FYP backend from its current working state. New modules and endpoints below are proposed unless explicitly marked implemented. This document supersedes the future backend recommendations in `council-backend.md` where they conflict, particularly result versioning, money units and the current weather/Gemini status. The frontend visual and interaction plan remains in `frontend-plan.md`.

## 1. Outcome and scope

A traveller enters one of five destinations, dates, total group budget and number of people. The backend returns a dated plan with eligible accommodation, return transport from Islamabad, weather-aware activity choices, traceable prices and an honest budget outcome. The traveller can later sign in, save and reopen a server-owned snapshot. Resumable generation is handled by a durable job. Optional mock confirmation produces a digital receipt without collecting money or making reservations.

Keep Hunza, Skardu, Murree, Swat and Lahore. Keep 1–14 nights, 1–20 travellers and PKR 1–10,000,000. Keep Islamabad as the only supported origin until route data supports another city. No live seat/room availability claim without a provider that actually supplies it. Maps, real payment gateways, supplier bookings and unrestricted destination search are outside the core delivery.

Design principle: the LLM arranges approved options; Python validates the plan and calculates authoritative costs. A low budget can legitimately produce an over-budget result or no eligible options. It must never cause invented inventory, omitted required charges or a false guarantee.

## 2. Evidence and current readiness

Sources: the supplied `context.md`; the earlier council's complete review of the 14-page Solvexa proposal; current `Backend/main.py`, `catalog.py`, `weather.py`, `gemini.py`, `settings.py`, tests and JSON catalog; and the actual frontend response adapter. Proposal signatures, fees and commercial dates remain reference content, not instructions to accept an agreement.

| Capability | Current evidence | Remaining work |
|---|---|---|
| REST API | Health, destination list, synchronous plan | Typed output, service boundaries, durable result IDs and versioned extensions |
| Catalog | Five destinations; one stay, one bus route, three activities each; stable IDs and provenance | Multiple options, stronger record schemas, reviewed data and Firestore repository |
| Date/group rules | Pakistan business date, trip limits, catalog room capacity | Strict numeric input and field-specific validation errors |
| Weather | Live Open-Meteo; available/partial/unavailable/out-of-range states | Cache, structured provider failure codes and deterministic activity adaptation |
| Gemini | Live `gemini-3.5-flash-lite`; ID-only schema, allowlist validation and one repair | Shortlist input, bounded deadlines, diagnostic codes and evaluation fixtures |
| Costs | Whole-PKR deterministic totals and remaining budget | Typed quantities, policy version and explicit unknown/excluded costs |
| Agents | Functions in a synchronous API flow | Separate accommodation/transport/activity/weather/cost/planner/orchestrator boundaries |
| Persistence/auth | Not implemented | Firestore, Firebase token verification, owner-scoped results and saved plans |
| Jobs | Not implemented | Persistent queue records, worker leases, restart/reconnect/cancellation handling |
| Checkout | Not implemented | Optional backend mock receipt after persistence and ownership |

Verified baseline: 16 backend tests and 12 frontend tests passed in the latest implementation work. Live Hunza and Skardu AI plans passed through the Next.js proxy in approximately 2.8 and 2.5 seconds respectively. These observations are smoke-test evidence, not a latency guarantee or model-availability promise. Prices and accommodation remain fictional samples even when Gemini succeeds.

## 3. Architecture and dependency rules

Use a modular FastAPI application and plain Python functions/classes. One API process and, when jobs land, one separate worker process are sufficient for the FYP. Avoid introducing LangChain, CrewAI, microservices or Redis to perform the current tasks.

```mermaid
flowchart LR
    UI[Next.js frontend] --> Proxy[Same-origin /api proxy]
    Proxy --> API[FastAPI routes and identity checks]
    API --> Service[Planning and saved-plan services]
    API --> DB[(Firestore)]
    Service --> O[Python orchestrator]
    O --> Options[Stay / transport / activity agents]
    Options --> Repo[Catalog repository]
    Repo --> DB
    O --> Weather[Weather agent]
    Weather --> OM[Open-Meteo]
    O --> Planner[Itinerary agent and ID validator]
    Planner --> Gemini[Gemini]
    O --> Cost[Deterministic cost agent]
    Worker[Separate job worker] --> O
    Worker --> DB
```

Routes parse requests, authenticate and serialize responses. Services implement use cases. Agents implement focused planning decisions. Repositories own database access. Provider clients own external HTTP and safe error translation. No provider or agent imports FastAPI request objects. Neither agents nor clients independently save plans; only services publish validated results. Cost calculation has no network or LLM dependency.

Preserve capitalized project folder names:

```text
Backend/
  main.py                    # App factory/router registration; no planning arithmetic
  settings.py                # Validated server configuration
  api/                       # destinations, planning, jobs, plans, optional checkout
  schemas/                   # request, catalog, result, weather, job, error schemas
  services/                  # planning, saved plans, jobs, optional receipt use cases
  repositories/              # interfaces, JSON catalog, Firestore adapters
  providers/                 # Gemini and Open-Meteo clients
  security/                  # verified identity, ownership, rate limits
  worker.py                  # Durable job claiming and execution
  tests/                     # unit, repository, API/security, provider, integration
Agents/
  orchestrator.py
  accommodation.py
  transportation.py
  activities.py
  weather.py
  cost.py
  itinerary.py
  payment_invoice.py         # Optional
Data/
  destinations.json          # Preserve original sample fixture
  curated/                   # Reviewed imports + source metadata
Scraper/                     # Optional allowed-source collection/normalization tools
Docs/
  backend-plan.md
  backend-checklist.md
```

Move existing `catalog.py`, `weather.py` and `gemini.py` behind these boundaries incrementally, with temporary import wrappers where needed. Do not rewrite everything at once or duplicate the existing calculation in a second implementation.

## 4. The eight agents and their contracts

Every agent returns a validated Python/Pydantic value. LLM use does not define whether a module is an agent: each has a responsibility, structured inputs/outputs, tool access and an explicit failure policy. Document which modules are deterministic for the viva.

| Agent | Inputs → outputs | Decision/tool | Failure boundary |
|---|---|---|---|
| Travel planning/orchestrator | Validated brief + execution context → validated plan | Calls remaining planning agents and records stages | Required-data failure stops publication; optional-provider failure adds warnings |
| Accommodation | Brief + catalog snapshot → ranked stay shortlist, rooms and reasons | Destination, active status, supported capacity, known price; deterministic ranking | No eligible stay becomes `NO_STAY_OPTIONS`; no invented replacement |
| Transportation | Fixed origin, destination, party and catalog → ranked route shortlist | Approved route and unit, known duration if recorded; deterministic ranking | No route becomes `NO_TRANSPORT_OPTIONS`; unknown schedules remain unknown |
| Activity | Dated brief + approved activities + dated weather → per-date eligible IDs and reasons | Indoor/outdoor/weather tags; deterministic policy | Missing weather preserves eligible choices with uncertainty; no suitable activity may become a no-fee free-time day |
| Weather | Destination coordinates + dates → normalized forecast | Open-Meteo client and cache | Missing/partial/out-of-range stay explicit; no synthetic weather |
| Cost estimation | Resolved selections + quantities + pricing policy → lines, total, remainder | Integer arithmetic only | Unknown required charge cannot be priced as zero; invalid units reject the plan |
| Itinerary/planner | Date-specific shortlists + brief → ID-only arrangement | Gemini structured output; server validates all references | One repair within deadline, then explicitly deterministic fallback |
| Payment/invoice | Owner + saved snapshot revision + acknowledgement → immutable mock receipt | Optional service; no LLM/payment provider | Unsaved, stale/unowned or incomplete plan cannot be confirmed |

Ranking is explainable. Initially: hard eligibility first, then lowest known full-trip subtotal, then a stable ID tie-break. Add a soft traveller preference only when collected by the form and supported by records. Ratings are not fabricated and do not contribute when absent. One accommodation for all nights and one return route remain the first supported plan shape.

The activity agent needs reviewed `category`, `outdoor`, weather suitability and any known operating restrictions. Suggested policy v1: thunderstorms/freezing precipitation/heavy snow trigger a caution and prefer reviewed indoor choices; precipitation probability ≥60% prefers rain-compatible choices. These are product heuristics, not road-safety determinations. Record policy version and dated substitution reason. Unknown forecasts do not trigger claims of adaptation. Avoid deleting an outdoor activity merely because the generic code label includes the word drizzle; use the actual WMO code and approved tags.

If every catalog activity is unsuitable, schema v2 allows `kind: free_time`, `activity_id: null`, no admission charge, and a warning explaining that no eligible attraction was scheduled. This is an unscheduled period, not an invented attraction. Other cost categories remain present. Until that schema/UI support exists, return a clear incomplete-options error rather than silently generating a new item type.

## 5. Generation sequence

1. Validate strict input, supported destination, Pakistan date and trip limits. Resolve a stable destination ID internally.
2. Take an immutable catalog snapshot/revision and pricing-policy version for the entire generation. A later catalog update must not change this run's totals.
3. Load eligible stay and return-route shortlists. Fetch forecast separately; optional weather failure must not abort an otherwise usable plan.
4. Build dated activity candidate lists and weather reasons. Calculate the cheapest feasible baseline before asking the model, so a clearly inadequate budget is identified honestly.
5. Ask Gemini to choose only from these lists. Prompt contains the minimum relevant records and dated weather, not the whole database, credentials or personal identity.
6. Validate exact day coverage/order, destination membership, selected stay/route, activity eligibility on that date, and allowed repetition. Reject model prices, additional fields and unsupported claims. At most one repair, only while the run deadline allows it.
7. Resolve selected records again against the same snapshot. Cost agent calculates room-nights, per-person return travel, activity visits and meals. Required estimated components remain visible.
8. If over budget, compare against the known cheaper valid baseline. Make at most one deterministic selection improvement; recalculate and explain what changed. Do not run an unbounded model retry loop. If even the baseline exceeds budget, return the exact shortfall.
9. Validate output and persist a server-owned snapshot before returning a result ID. In a job, publish result and terminal job state atomically.

```mermaid
sequenceDiagram
    participant UI as Frontend
    participant API as API / identity
    participant O as Orchestrator
    participant C as Catalog snapshot
    participant W as Weather
    participant G as Gemini
    participant Cost as Cost validator
    UI->>API: Trip brief
    API->>O: Validated request and owner
    O->>C: Read approved options and revision
    O->>W: Request dated forecasts
    W-->>O: Actual forecasts or explicit missing state
    O->>G: Approved per-day IDs and schema
    G-->>O: Proposed IDs
    O->>C: Validate references and eligibility
    O->>Cost: Resolved catalog records and quantities
    Cost-->>O: Authoritative lines and totals
    O-->>API: Validated result snapshot
    API-->>UI: Result, provenance and truthful generation status
```

## 6. Catalog and data quality

Firestore is the target datastore. Keep the JSON repository as an offline test/demo adapter selected explicitly by configuration. Never silently serve sample inventory while labelling it curated/provider data. Start reviewed collection with Hunza, pass the pipeline, then extend to the other four destinations.

| Record | Required data |
|---|---|
| Destination | Stable ID, display name, region, representative coordinates/label, active flag |
| Stay | ID, destination ID, name, room capacity, whole-PKR room-night estimate, area, amenities if sourced, provenance |
| Transport | ID, origin/destination IDs, mode, `person_return` price; duration/schedule only when sourced; provenance |
| Activity | ID, destination ID, name, category, outdoor/suitability tags, `person_visit` fee, restrictions if known, provenance |
| Provenance | `source_type: sample/curated/provider`, source URL or internal source reference, observed/recorded timestamp, price basis, verification status and availability status |

Do not treat a recorded sample date as supplier verification. Seed fixtures retain their sample status. A public quote becomes a curated dated estimate, not real-time availability. Retain source evidence and an import batch ID for reproducibility. Collect public data only from permitted sources; if blocked or unsuitable, use a reviewed CSV/JSON dataset.

Working target: approximately 10–15 reviewed stays and 10–15 activities per destination plus the return routes that can actually be sourced. This is a collection goal, not a claim that these records exist today. Quality gates matter more than hitting the count: unique IDs, no cross-destination references, nonnegative integer prices, valid capacity/units, valid coordinates, valid provenance and no duplicate entity records. Reject an invalid batch before publishing an active catalog revision.

Round-trip transport must have a sourced return price or two separately sourced legs. Never relabel a one-way fare as return. Accommodation price basis must identify room occupancy, excluded tax/fees and observation date. Unknown mandatory fees make the estimate incomplete, not free. Freeze normalized catalog data used by a plan so old results remain explainable after an import.

## 7. Firestore collections and ownership

| Collection | Key fields / use |
|---|---|
| `destinations` | Destination metadata |
| `hotels`, `transport`, `activities` | Normalized active catalog records and revision/import reference |
| `catalog_revisions` | Published revision metadata and immutable record set/reference |
| `plan_results` | Random result ID, owner UID, immutable request/options/weather/cost snapshot, schema/policy/prompt versions, creation/expiry timestamps |
| `saved_plans` | Owner UID, result ID, user-visible title, saved time; unique owner/result pair |
| `plan_jobs` | Owner UID, request hash, state/stage, lease, attempts, deadline, cancel flag and result reference |
| `idempotency_keys` | Owner + operation + hashed key, canonical request hash, resource reference and expiry |
| `weather_cache` | Coordinates/date coverage/provider key, normalized data, fetched time and cache expiry |
| `mock_receipts` | Optional immutable snapshot, owner, saved-plan/result revision, idempotency reference and DEMO labels |

Store actual record copies or immutable revision references, not references to mutable current prices. Do not duplicate the entire catalog in every plan; retain only selected records and the revision needed to reproduce candidate selection. Keep each result small and exclude raw prompts/provider responses.

Indexes to define and test: saved plans by `(owner_uid, saved_at desc)`; jobs by `(status, next_attempt_at)` and expired-running leases; catalog by `(destination_id, active)`; result/receipt listing by owner and creation time only when needed. Cursor-pagination is owner-scoped with a fixed maximum page size.

Initial retention policy: anonymous unsaved results/jobs expire after 24 hours, signed-in unsaved results after 7 days, saved results until deletion. Saving removes the result expiry atomically. Idempotency records outlive the resource retry window (initially 48 hours). Cache freshness is separate from retention. API checks expiry itself; database cleanup/TTL timing cannot grant continued access. Cleanup removes orphaned pointers and never removes a result still referenced by a saved plan or receipt. Receipts preserve their own immutable snapshot; deleting saved-plan navigation does not silently mutate them.

## 8. Authentication and saved plans

Use Firebase Authentication for identity and Firebase Admin on the backend to verify client ID tokens. Extract UID from the verified token, never from a posted `owner_uid`. This follows [Firebase token verification guidance](https://firebase.google.com/docs/auth/admin/verify-id-tokens).

Keep the current public synchronous planner available during migration. For persisted results/jobs, use Firebase anonymous authentication for a guest experience without a sign-in screen. Guests can read/resume their own temporary jobs/results. Permanent save and optional receipts require a non-anonymous signed-in account. Verify that status on the server.

Link an anonymous account to the chosen sign-in provider to preserve UID where supported. If credentials already belong to another account, keep transfer out of the first release: ask the user to regenerate after signing in. Never accept a claimed former UID as proof of ownership.

Saving accepts a server-issued result ID and expected revision, not an arbitrary itinerary/total. Read result, verify owner, completeness and expiry, then create the saved pointer and remove transient expiry in a transaction. Return the existing pointer for an idempotent duplicate save. Reopening returns the original snapshot with its original observation dates. Refresh creates a new result after deliberate regeneration; it does not mutate saved history or a receipt.

For another user's result/job/plan/receipt ID, return the same 404 as an absent ID. List queries always include verified ownership. Firestore server clients bypass browser security rules, so backend authorization and restricted service-account permissions remain mandatory ([Firebase security guidance](https://firebase.google.com/docs/firestore/security/insecure-rules)). Browser Firestore access is denied for server-owned collections; all these reads/writes go through FastAPI.

## 9. API contracts and migration

### Existing contract: preserve it

`GET /api/health`, `GET /api/destinations` and `POST /api/plan` stay operational. Today's request uses the destination **name**, ISO dates, integer whole-PKR budget and people. Today's response has `schema_version: 1`, `mode: sample`, `generation`, `forecast`, catalog metadata, stay/transport/days, four cost categories and totals. The frontend currently validates those fields and only accepts sample mode.

Do not replace this response with the older council's proposed paisa-based schema. Keep integer **whole rupees** throughout the FYP with `currency: PKR` and `amount_unit: whole_rupees`. If sub-rupee accounting is ever needed, introduce a separate explicit version and conversion; never reinterpret existing stored values.

Add `/api/v2/...` for destination IDs, expanded option types, persistent results and jobs. The v1 adapter remains a tested compatibility layer over the same planning service. Update the frontend's adapter and types before enabling v2. Do not make v1 require login or silently change destination select values.

| Proposed endpoint | Identity | Purpose / result |
|---|---|---|
| `GET /api/v2/destinations` | Public | Safe display records with stable IDs; no full inventory dump |
| `POST /api/v2/plan` | Verified anonymous or signed-in | Synchronous persisted plan; HTTP 201 with result ID and snapshot |
| `GET /api/v2/results/{id}` | Owner | Temporary/saved result snapshot; expired/unowned → 404 |
| `POST /api/v2/plan-jobs` | Verified anonymous or signed-in | HTTP 202, job ID, status URL, polling interval; idempotency required |
| `GET /api/v2/plan-jobs/{id}` | Owner | Actual stage/status and result reference |
| `DELETE /api/v2/plan-jobs/{id}` | Owner | Cancellation request; distinguish pending request from terminal cancellation |
| `POST /api/v2/plans/save` | Signed-in, non-anonymous | Save server result ID/revision; HTTP 201 or existing idempotent resource |
| `GET /api/v2/plans` | Signed-in owner | Cursor-paginated saved-plan list |
| `GET /api/v2/plans/{id}` | Signed-in owner | Original saved snapshot |
| `DELETE /api/v2/plans/{id}` | Signed-in owner | Remove saved pointer; explicit snapshot retention policy applies |
| `POST /api/v2/checkout` | Signed-in owner | Optional mock receipt from saved result/revision; idempotency required |
| `GET /api/v2/receipts/{id}` | Signed-in owner | Optional immutable DEMO digital receipt |

V2 request shape:

```json
{
  "destination_id": "hunza",
  "start_date": "2026-11-10",
  "end_date": "2026-11-12",
  "people": 3,
  "budget": {"amount": 80000, "currency": "PKR", "unit": "whole_rupees"}
}
```

V2 result fields: `schema_version: 2`, `id`, `revision: 1`, `created_at`, normalized request, origin, catalog revision, pricing/weather policy versions, `data_mode: sample/curated/mixed`, `generation.method: gemini/deterministic`, provider status/model, rooms/nights, selected stay/transport with provenance, exact dated days, structured forecast, cost lines, total/budget/remaining, `within_budget`, `estimate_complete`, exclusions and typed warnings. Mixed data is explicit; AI method never changes data provenance.

Each cost line contains category, catalog/policy reference, quantity, unit, whole-PKR unit price and subtotal. Day entries discriminate `activity` versus `free_time`. Persist only server-validated snapshots. Full request/response Pydantic models and OpenAPI examples are a deliverable of milestone 1, not something inferred independently by frontend code.

Errors use `{error: {code, message, fields, retryable, request_id}}` in v2. Keep today's FastAPI 422 mapping for v1 until coordinated migration. Use 422 for invalid fields, 401 for missing/invalid identity, 404 for inaccessible resources, 409 for idempotency/revision conflicts, 429 with `Retry-After` for rate limits, and 503 for required infrastructure failure. No eligible required options use a typed 422 `NO_STAY_OPTIONS`/`NO_TRANSPORT_OPTIONS`. Weather/AI fallback remains a successful result with explicit status, not a misleading all-or-nothing outage.

## 10. Durable jobs, retries and concurrency

The target includes jobs for refresh/reconnect and worker restart recovery. Current 2–3-second smoke tests alone do not require a queue; keep the synchronous path through the first milestones. Introduce a separate Firestore-backed worker in milestone 5, then enable the job UI only after failure/race tests pass.

Lifecycle: `queued → running → succeeded / failed / cancelled`. Stages: catalog, weather, options, itinerary, costs, persistence. A cancellation request is a flag, not immediately a terminal state. Publish only stages that actually ran; do not expose prompts, internal errors or fake percentages.

Job creation transaction writes the job and idempotency reference together. The same owner/operation/key with the same canonical request returns the same resource; a different request hash returns 409. Use random IDs. No idempotency key can read another owner's resource.

Worker queries a bounded batch, claims one job transactionally, sets `lease_owner`, `lease_version`, `lease_expires_at`, increments attempts and runs provider calls **outside** transactions. Heartbeat renews the lease. A worker can reclaim an expired lease; an old worker may publish only if its lease token/version is still current. This fencing check prevents late provider responses from overwriting a newer worker's result. Firestore transactions can retry, so transaction callbacks must contain no provider calls or external side effects ([transaction guidance](https://firebase.google.com/docs/firestore/transaction-data-contention)).

Use a deterministic result ID derived from the job ID and atomically publish result + `succeeded` state only if the lease is current and cancellation is not pending. If cancel arrives before that transaction, publish `cancelled` without a result; if success commits first, return the successful result. Cancellation cannot retract an external request already sent to Gemini.

Initial configurable limits: weather cache fresh for 15 minutes; weather HTTP operation timeout 5 seconds; Gemini operation timeout 7 seconds; at most two model calls including one validation repair; whole run deadline 25 seconds; no new call if the remaining deadline is insufficient. HTTP operation timeouts are not total deadlines—enforce both. Job lease 45 seconds with heartbeat around every 10 seconds. Maximum two execution attempts after worker loss, bounded by an overall job expiry. A crash after Google accepted a request can lead to duplicate provider usage; promise at-most-one published result, not exactly-once model billing.

Do not blindly rotate through models on every user request. The configured, live-verified model is 3.5 Flash Lite. Invalid credentials/configuration and quota errors get safe diagnostic codes; 429 respects retry advice and does not create a retry storm. Provider 5xx/timeouts fall back deterministically for this FYP. Model repair is for invalid output, not provider outages. Poll at the advised interval, initially two seconds; pause when the page is hidden and stop on terminal status.

## 11. Budget policy and honest completeness

For the current shape: `nights = end − start`, `days = nights + 1`, `rooms = ceil(people / room_capacity)`. Stay subtotal is room-night price × rooms × nights; return transport is per-person return price × people; activities sum selected per-person visit fees × people; meals use a versioned daily allowance × people × days. The current allowance is PKR 1,500 per person/day.

Validate nonnegative integer prices, positive integral quantities and unit compatibility. `total = sum(line subtotals)`, `remaining = budget − total`, `within_budget = total ≤ budget`. `within_budget` alone does not mean every travel expense is covered: show `estimate_complete` plus required unknowns, exclusions and optional buffer. Local transfers remain excluded until sourced. Do not create a tax/transfer fee as a guessed zero. Weather substitutions must recalculate activity costs before publication.

Keep financial facts in server code. Show saved estimates with original observation dates; refresh before relying on changing prices. Mock checkout neither locks prices with suppliers nor changes estimated availability into confirmed availability.

## 12. Security, reliability and operations

- Keep Gemini credentials and Admin credentials on the backend. Use ignored local configuration for development and deployment secret injection/managed identity where available. Never echo keys, bearer tokens or service-account JSON into logs or reports.
- Validate configuration at startup; distinguish optional Gemini absence from missing required persistence configuration. Protected save/job endpoints fail closed if Firestore/auth is unavailable, rather than using a pretend in-memory persistence fallback.
- Restrict production CORS to actual frontend origins when needed; same-origin Next proxy remains preferred. Configure Authorization forwarding for v2. A random result ID is not authorization.
- Apply body-size limits, strict integer validation rejecting booleans/fractions, bounded catalog shortlists, output-size limits and per-owner/IP generation limits. Initial configurable demo policy: 5 generation requests/minute per identity, 2 active jobs/identity and 2 concurrent Gemini calls/worker. Tune with measured usage; anonymous UID creation also needs an IP/provider-level ceiling.
- Treat catalog descriptions and model text as untrusted data. No model-selected URL fetching, executable tools or raw HTML. Prefer catalog-derived display text. No browser-supplied price/total/UID can become authoritative.
- Log request ID, route, safe result code, stage duration, model name, retry count, cache hit and token usage when supplied. Do not log full briefs, prompts, weather payloads, credentials or provider error bodies by default. Map failures to codes such as `GEMINI_TIMEOUT`, `GEMINI_RATE_LIMIT`, `GEMINI_INVALID_OUTPUT` and `WEATHER_UNAVAILABLE`.
- Add cheap `/health/live` and dependency readiness checks that do not spend Gemini quota. An optional AI outage is a degraded capability, not a reason to repeatedly restart an otherwise healthy service.
- Local: API on 8000, Next on 3001, worker as a separate command when introduced. Add a Windows launcher with checked ports, clear logs and stop instructions so localhost is easy to restart after shutdown. No auto-start system changes are required.
- Deploy as separate API and persistent-worker containers/processes on a host supporting long-running workers, backed by Firestore. Do not put provider calls in a request-tied in-memory background task and claim restart durability. Choose host and resource limits before deployment; no provider purchase or public deployment is implied by this plan.
- Keep reviewed catalog exports and a documented database backup/restore process. Test a worker restart and snapshot retrieval in the deployment environment before the demo.

## 13. Optional mock confirmation and receipt

Enable only after owner-scoped saving and result revisions work. Request contains saved-plan ID, expected result revision and explicit mock acknowledgement; idempotency comes in a header. Re-read the server snapshot. Reject unowned/missing/expired references, mismatched revisions and incomplete required estimates. An over-budget plan must be edited/regenerated before this optional confirmation.

Return one immutable receipt ID for repeated identical confirmation. Receipt embeds plan summary, selected records, cost lines, timestamps and `DEMO — NO PAYMENT COLLECTED — NO SUPPLIER BOOKING`. No card fields, payment gateway, real invoice/tax claim or supplier confirmation number. HTML/digital receipt is sufficient initially; PDF export is optional. This agent does not belong inside the generation pipeline.

## 14. Implementation milestones and acceptance gates

| Milestone | Concrete changes | Must pass before proceeding |
|---|---|---|
| M1 — typed foundation | Extract schemas/services; strict input/output; pure costing; v1 compatibility adapter; standard internal provider codes | Existing 16 backend/12 frontend tests; five-destination contract; strict bool/fraction/date rejection; no API shape break |
| M2 — repository and data | JSON/Firestore adapters, importer validation, immutable revisions, Hunza reviewed dataset then four others | Emulator repository tests; rejected bad batch; duplicate/units/provenance checks; catalog change cannot alter old snapshot |
| M3 — actual agent pipeline | Seven planning modules, ranked options, dated activity policy, Gemini shortlist schema, server baseline budget logic | Each selected ID is eligible for its date; weather substitution costs; missing-data result; invalid Gemini repair/fallback; no invented inventory |
| M4 — identity and saved results | Firebase anonymous/signed-in verification, immutable result IDs, save/list/read/delete, idempotency, expiry | Two-user/anonymous ownership denial; duplicate saves; expired result rejection; original snapshot survives catalog change; frontend saved-trip integration |
| M5 — durable jobs | Firestore worker, claims/leases/fencing, progress/cancel, reconnect, rate/deadline limits | Worker-kill recovery; competing workers; late completion rejected; cancel/success race; same-key/different-body 409; one published result |
| M6 — integration and release | v2 frontend adapter, full journey, startup scripts, deployment config, logs/runbook, report/evaluation | Clean-machine start; five destinations; outage behaviour; ownership; resume; cost audit; UI states/print/theme regression |
| M7 — optional receipt | Mock checkout + immutable digital receipt | Duplicate submit same receipt; revision/owner checks; no real-payment/booking claims |

Each milestone lands as a working increment with its own changed-file explanation and verification record. Do not start with a production queue or optional checkout while catalog/data contracts remain incomplete. M1 has now passed its acceptance gate; M2 is the next implementation step. M4's basic identity boundary may be introduced earlier if persisted result IDs become available during M2; no ownerless personal results should be exposed between milestones.

## 15. Verification and FYP evaluation

Use unit tests for policy/cost correctness, HTTP mocks for provider branches, Firebase emulators for repository/auth/race integration, and a small explicitly invoked live smoke suite. Live calls verify actual provider compatibility but must not be required for every local test run.

| Area | Required cases |
|---|---|
| Brief | Five destinations, 1/14-night boundaries, 20 travellers, invalid/missing dates, Pakistan midnight, bool/fraction numeric rejection |
| Catalog | Unknown/cross-destination ID, missing required record, changed/deactivated record, stale source, capacity and return-price basis |
| Weather | Full/partial/outside range, null values/invalid units, timeout/503, fresh/expired cache, location disclosure |
| Gemini | Real configured model smoke; invented IDs/prices; wrong day count; valid repair; unavailable key/model/quota; safe deterministic fallback |
| Costs | Odd groups, variable room capacity, free activity/free time, every dated fee, weather substitution, cheapest baseline still over budget, unknown required fee |
| Identity/storage | Invalid/expired token; user A denied B's resources; anonymous permanent-save denial; idempotent save; unchanged snapshot after catalog edits |
| Jobs | Duplicate create, key/body conflict, reload resume, worker crash, lease theft, late publish, cancellation race, deadline exhaustion |
| Optional receipt | Unowned/missing/stale plan, repeated submit, same immutable total, DEMO labels |

Create a fixed, versioned evaluation set covering all five destinations, 2/5/10-night trips, 1/3/6 travellers and representative low/medium/high group budgets. Pairwise or a curated subset is sufficient; exhaustive combinations are unnecessary. Record catalog revision, prompt/model/policy versions, AI/fallback outcome, reference validity, exact day coverage, arithmetic correctness, budget feasibility, weather evidence and elapsed time. Compare the AI arrangement with the deterministic baseline. A random/repeated arrangement should not be presented as proof that AI improves trip quality. Use a simple human rubric for variety, clarity and supported feasibility; do not invent evaluation results.

Release gates: zero invalid catalog references and arithmetic errors in the fixed suite; no cross-owner access; no false saved/AI/weather/booking state; all required contract/race tests green; measured latency and fallback rate documented. Aim for a usable response within the configured deadline, and report measured p50/p95 from actual runs rather than promising them now.

## 16. Deliverables and simple explanation

Deliver backend source modules, current OpenAPI plus v2 schema examples, validated seed/import files, Firestore rules/index definitions, auth/worker setup, automated test/evaluation records, deployment/startup runbook and architecture/sequence/database diagrams. Add a short viva note per agent: input, tool, output, failure policy and why a deterministic function or LLM was chosen.

Simple explanation: frontend user ki requirements bhejta hai. Orchestrator approved database se hotel, transport aur activities choose karwata hai. Weather agent actual forecast lata hai. Gemini sirf allowed choices arrange karti hai; cost agent final paisay calculate karta hai. Login ke baad plan user ki ownership ke saath save hota hai. Job system refresh ya worker restart par progress recover karta hai. Optional receipt sirf demo confirmation hai.

**Next task:** M2 catalog repository and reviewed-data foundation. M1 implementation and evidence are recorded separately in `m1-implementation.md`; this document remains the architecture plan.
