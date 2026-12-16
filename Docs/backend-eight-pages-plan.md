# Roamify backend plan for the eight-page website

11 November 2026 · Planning deliverable · No implementation added by this document

Execution update: M0, M2 repository/import/catalog APIs and the first reviewed-reference/multiple-option increment are implemented and verified; see [foundation](m2-implementation.md) and [reviewed options](m2-reviewed-options.md). Larger supplier-priced inventory, reviewed weather-suitability tags and live-cloud setup remain pending. The milestone descriptions below retain the full target scope.

M3 update: [core ranked/weather-aware agents](m3-implementation.md) are implemented, including dated allowlists, explicit demo suitability, baseline budgeting, shared forecast cache and UI explanations. Real-site suitability verification and v2 free-time-day support remain follow-up work.

M4 update: [local login and saved trips](m4-implementation.md) are implemented and emulator-verified, including token ownership, immutable result IDs, save/list/open/remove, retry protection and frontend account pages. Live-cloud configuration is not yet deployed.

This is the current execution plan for the implemented eight-module frontend. It supplements `backend-plan.md` and preserves its milestone IDs. If current status or sequencing differs, this document takes precedence. Detailed ownership, retention and worker rules in the original plan still apply. M7 demo receipts must land before the final M6 release gate when Payments/Invoicing are included in the demo.

## 1. Current position

Already implemented: FastAPI, strict trip/catalog/result validation, pure server-side PKR costing, request IDs, safe provider errors, five destinations, synchronous Gemini arrangement with labelled deterministic fallback, live Open-Meteo forecasts and an independent weather lookup with a bounded process-local cache. M1 is complete.

Existing public contracts stay working: `GET /api/health`, `GET /api/destinations`, `POST /api/plan`, `GET /api/weather`. The frontend uses these through its same-origin Next.js proxy. All eight pages currently load. A live browser check on 11 November returned an AI-assisted Lahore itinerary and actual weather; this is an observation, not a guarantee of provider uptime. The previous implementation verification recorded 33 backend and 16 frontend tests; this planning task does not rerun them.

Catalog database persistence is now implemented and emulator-tested; everyday mode remains explicitly JSON unless configured otherwise. Not implemented: personal-trip persistence, authentication, multiple selectable stays/routes, authoritative selection updates, saved trips, durable jobs, payment confirmation and issued receipts. Browser session storage is only a temporary preview. Current stays/routes and prices are sample records, not live supplier availability.

## 2. Page-to-backend delivery map

All `/api/v2/...` routes below are proposed. They are not available yet.

| Frontend page | Backend responsibility | Proposed connection | Acceptance result |
|---|---|---|---|
| Trip Planner | Validate brief, resolve approved choices, orchestrate agents, publish a result | Initially keep `/api/plan`; later `POST /api/v2/results`, then optional jobs | Complete dated itinerary; traceable selections, server total and truthful AI/fallback state |
| Accommodation | Filter approved stays, calculate required rooms, support a validated alternative | `GET /api/v2/catalog/stays`; shared selection endpoint below | Only destination-eligible choices; room capacity and full-trip subtotal visible |
| Transportation | List approved Islamabad return routes and per-group estimates | `GET /api/v2/catalog/transport`; shared selection endpoint | Known price basis; unverified seats/schedules explicitly unknown |
| Activities | List approved activities; validate dated selections and weather suitability | `GET /api/v2/catalog/activities`; shared selection endpoint | No invented attraction; each date has an eligible activity or supported free-time state |
| Weather | Independent forecast, cache freshness, location/source and missing-data states | Preserve `/api/weather`; share provider/cache service with planning | Forecast lookup never invokes Gemini; refreshing weather never silently changes a saved itinerary |
| Cost & Budget | Recalculate quantities, totals, remaining/shortfall and exclusions | Cost ledger returned with each server result | Totals always match selection revision; browser totals cannot become authoritative |
| Payments | Owner-scoped review and explicit demo confirmation | `POST /api/v2/mock-confirmations` | One immutable demo receipt; no money collected and no supplier reservation |
| Invoicing | Owner-scoped receipt register/detail; printable digital receipt | `GET /api/v2/receipts`, `GET /api/v2/receipts/{id}` | Issued demo receipt is distinct from a printable estimate; original amount stays unchanged |

Catalog list queries use destination ID, bounded page size and cursor; only supported filters enter the contract. Result details contain the chosen record snapshots and source labels, so every page reads the same server facts. Do not create eight disconnected databases or eight different cost implementations.

## 3. Architecture and data

Keep one modular FastAPI API, existing provider clients and pure costing. Add repository interfaces with explicit JSON-demo and Firestore adapters. Add one worker process only when M5 is reached. No additional agent framework or microservices are needed for this scope.

Flow: frontend → same-origin API proxy → validated routes/identity → services → focused agents → repositories/providers. Only services publish validated results. Gemini selects approved IDs; Python validates eligibility and calculates money.

| Data group | Stored records |
|---|---|
| Catalog | Destinations, stays, return routes, activities, immutable catalog revisions and import evidence |
| Personal trips | Immutable result snapshots, owner UID, request, selections, forecast snapshot, cost lines, schema/policy versions, created/expiry times |
| Saved trips | Owner-scoped pointers/titles referencing immutable results |
| Jobs | State/stage, owner, canonical request hash, attempts, deadline, lease and result reference |
| Demo receipts | Owner, immutable trip/amount snapshot, confirmation time and explicit demo status |
| Supporting records | Idempotency keys and persistent weather-cache records when needed |

Store prices as integer whole PKR. Preserve current formulas: room-night price × required rooms × nights; per-person return fare × travellers; dated activity fees × travellers; meals allowance × travellers × days. Record the allowance/policy version. Unknown mandatory fees cannot be silently zero. Estimates retain exclusions such as local transfers.

## 4. Ordered milestones

### M0 — local run reliability (small prerequisite)

Create a Windows launcher for API port 8000 and frontend port 3001, with checked port ownership, readable separate logs and stop/restart instructions. Detect an already-running app rather than killing unknown processes. Configure cheap liveness/readiness checks without Gemini calls. Retain the existing same-origin proxy and configure explicit allowed origins/headers if direct browser access is enabled.

Done when: a normal restart opens the website and `/api/health`; a port conflict produces a clear message; no key appears in logs. This is pulled forward from M6 because localhost startup has repeatedly interrupted the demo.

### M1 — typed foundation (complete)

Retain implemented schemas, pure costing, planning service, v1 compatibility, request IDs and safe provider failures. Do not rebuild this milestone.

### M2 — repository, database and catalog APIs (next main implementation)

1. Introduce a catalog repository contract around the existing JSON catalog; keep public v1 responses compatible.
2. Add Firestore adapter, local emulator configuration, indexes and restricted client rules. Backend Admin access must still enforce authorization itself.
3. Implement an import validator and immutable catalog revisions. Invalid batches must never replace a working revision.
4. Add bounded catalog list APIs for the Accommodation, Transportation and Activities pages.
5. Prepare reviewed Hunza records with dated price basis, capacity, suitability tags and source evidence; then extend the other four destinations. Keep sample records clearly labelled. Do not invent alternatives to satisfy an inventory target.

Dependencies: local database/emulator tooling; a Firebase project and server credentials only for live Firestore. JSON demo mode remains an explicit usable option; database failure must not silently pretend persistence succeeded.

Done when: JSON and emulator adapters pass the same repository cases; duplicates, wrong units and cross-destination IDs fail import; list filtering/pagination works; an old snapshot survives a catalog update. M3 selection architecture can use validated sample fixtures while reviewed-data collection continues, but the data must retain its sample label.

### M3 — agents, alternatives and authoritative recalculation

Separate orchestration, accommodation, transportation, activity, weather, itinerary and cost responsibilities around the current working services. Rank eligible alternatives deterministically; calculate the cheapest valid baseline. Gemini receives only bounded dated candidate IDs. Enforce one repair within an overall deadline, then the existing truthful fallback.

Add versioned activity weather rules only after suitability tags exist. Missing weather remains uncertainty. Introduce free-time days only with a coordinated v2 schema and frontend adapter. Reuse the forecast service/cache in both weather lookup and planning.

Done when: selected IDs match destination/date eligibility; odd-sized groups receive enough rooms; every alternative/substitution recalculates all affected lines; a genuinely insufficient budget stays over budget; provider failure never produces fabricated weather or inventory. No persisted result API is exposed until M4 ownership exists.

### M4 — identity, results, selections and saved trips

Verify Firebase ID tokens on the backend; derive owner UID only from the verified token. Anonymous users may own temporary results; permanent saving and demo receipts require a signed-in account. Configure token forwarding through the frontend proxy.

Proposed contracts:

- `POST /api/v2/results`: generate and persist a validated owner-scoped snapshot.
- `GET /api/v2/results/{id}`: return the owner's unexpired snapshot.
- `POST /api/v2/results/{id}/selections`: accept only stay/route/dated activity IDs plus expected revision; validate and recalculate server-side; return a new immutable result ID. It never changes saved history.
- `POST /api/v2/saved-plans`: save a server result ID/revision, not browser itinerary JSON.
- `GET /api/v2/saved-plans`, `GET /api/v2/saved-plans/{id}`, `DELETE /api/v2/saved-plans/{id}`: owner-scoped list/read/remove-save operations. Removing a saved pointer must not mutate a receipt.

Use idempotency for create/save/selection operations, with conflicting key/body combinations returning 409. Return indistinguishable not-found responses for missing and other-user resources. Keep the original snapshot dates visible; refresh creates another result. Reconcile retention with saved pointers/receipts before cleanup.

Done when: user A cannot access B's resources; invalid/expired tokens fail; duplicate save is safe; session reload can reopen a saved trip; changed prices cannot alter a saved total; rejected selections preserve the original result. Enable cloud-save/selection controls only when these endpoints are ready.

### M5 — durable generation and progress

Add `POST /api/v2/plan-jobs`, owner-scoped `GET /api/v2/plan-jobs/{id}` and `POST /api/v2/plan-jobs/{id}/cancel`. Use a separate worker with transactional claim/lease, bounded attempts, deadline, heartbeat and publication fencing. Result publication and terminal job state must be atomic. Client reload resumes polling the owner's existing job, rather than silently starting another paid AI call.

Done when: worker restart recovers work; competing workers publish one result; a stale worker cannot publish; cancellation races are deterministic; owner/IP request limits and idempotency work. Keep synchronous v1 planning until the new job path and frontend migration pass regression checks. Introduce jobs after the core saved-trip flow, not as a prerequisite for basic weather/catalog pages.

### M7 — functional demo Payments and Invoicing

Implement after M4; it may precede M5 if demo checkout is the immediate product priority. Re-read the owner's signed-in saved result and expected revision. Reject stale, incomplete, unowned and over-budget confirmations. Require an explicit demo acknowledgement and idempotency key.

Create a single immutable receipt for repeated identical submissions. Payment page shows demo confirmation status; Invoicing shows real stored demo receipts and printable details. PDF export is a later enhancement after the digital flow passes. Show `DEMO — NO PAYMENT COLLECTED — NO SUPPLIER BOOKING` on every receipt.

Done when: double-click/retry returns the same receipt, tampered browser amounts are ignored/rejected, owner checks pass, and saved-plan changes cannot change a receipt. No card, wallet PIN or OTP collection is part of this milestone.

Real gateway payments are a separate optional scope requiring provider/currency decisions, sandbox credentials, server-created amounts, verified webhook events, reconciliation and refund/status handling. A browser redirect alone cannot establish payment success. The current plan delivers an honest FYP demo flow without claiming a real booking.

### M6 — integrated release and FYP handoff (final)

Migrate the eight pages to v2 behind readiness flags while retaining tested v1 compatibility. Finish end-to-end generate → browse/change choices → budget → save → reopen → demo confirm → receipt. Weather lookup remains independently usable.

Complete safe logs, deployment configuration, backup/restore notes, secret setup, API documentation, architecture/database/sequence diagrams and short per-agent viva notes. Record measured AI/fallback outcomes and latency using a fixed five-destination evaluation set. Validate mobile/desktop layouts, loading/error/retry states, print output and images after API integration.

Done when: clean local startup, owner isolation, cost integrity, provider outages, reconnect/restart and demo receipt tests pass. Record known sample-data/provider limitations; do not label an untested deployment or provider as working.

## 5. Regression and delivery rules

Every milestone is a working increment with a changed-file explanation and verification record. Preserve existing paths, field-error mapping, response adapters, cancellation/stale-response handling and session-preview behaviour until replacement tests pass. Run existing relevant backend/frontend tests plus new boundary cases; use emulator integration tests for persistence/security and controlled provider mocks for outage cases. Actual Gemini smoke calls are explicitly run sparingly, not on every page open or unit test.

Critical scenarios: five destinations; 1/14-night boundaries; 1/3/20 travellers; low budget; invalid/cross-destination selections; unavailable weather; Gemini timeout/invalid IDs; stale revisions; duplicate submits; cross-owner access; database outage; worker restart; receipt immutability. Never log credentials, tokens or provider error bodies.

## 6. Immediate implementation package

Start with M0 and M2a: local launcher/runbook, repository interface and JSON adapter, unchanged-v1 regression tests, then explicit Firestore/emulator configuration. Next add validated catalog APIs and connect the three browsing pages. Leave protected save/confirmation controls disabled until M4/M7 pass. No credentials, infrastructure purchase or deployment is needed just to approve or review this plan.

Sequence: **M0 → M2 → M3 → M4 → M7/M5 → M6**, with M1 already complete. Database-backed features and reviewed-data collection have separate evidence gates; neither is marked complete in advance. Timeline estimates should follow the first repository/emulator increment and available source data, rather than promising a deadline now.
