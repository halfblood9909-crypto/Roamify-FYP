# Backend implementation checklist

Current execution order and page/API scope: [eight-page backend plan](backend-eight-pages-plan.md), 11 November 2026. M1 is complete. Add M0 local startup before M2; deliver M7 before the final M6 release if Payments/Invoicing are in the demo. Historical test counts below describe their original verification dates; the later eight-page increment recorded 33 backend and 16 frontend tests.

## M0 — local startup reliability (pulled forward from M6)

- [x] Windows launcher with checked ports, separate logs and stop instructions.
- [x] Cheap liveness/readiness without Gemini calls.
- [x] Verify normal restart and clear port-conflict behaviour.

Evidence: [launcher/M2 verification](m2-implementation.md), 11 November 2026.

27 October 2026 · Execute with `backend-plan.md`; unchecked items are future work.

## Working baseline

- [x] Five-destination synchronous FastAPI planner and Next.js proxy.
- [x] Stable sample catalog IDs/provenance and strict selection resolver.
- [x] Live dated Open-Meteo weather with missing/partial/out-of-range states.
- [x] Live Gemini 3.5 Flash Lite arrangement; invalid output/provider failure fallback.
- [x] Server whole-PKR arithmetic and catalog room capacity.
- [x] 16 backend and 12 frontend tests verified in prior implementation work.

## M1 — typed foundation: completed 27 October 2026

- [x] Add strict input, catalog, weather, generation, cost and result schemas.
- [x] Extract planning service and pure cost calculation from `main.py`.
- [x] Keep current v1 paths/shape through one compatibility adapter.
- [x] Add safe provider error codes, request IDs and configuration validation.
- [x] Reject boolean/fraction values for money/party and map date errors to fields.
- [x] Pass existing contracts and meaningful new boundary tests.

Evidence: `m1-implementation.md`; 29 backend tests, 12 frontend tests and live Gemini/weather checks for all five destinations passed. Typed contract snapshot: `api/openapi-v1.json`. Next: M2 repository and reviewed data.

## M2 — Firestore catalog and reviewed data

- [x] Repository interface; explicit JSON versus Firestore configuration.
- [x] Firestore revision-bundle schema, index exemption, restricted rules and emulator setup (live-cloud deployment pending).
- [x] Validated import tool; immutable catalog revisions.
- [x] First Hunza hotel/transport reference batch with original price basis and evidence; incomplete quotes excluded from planning.
- [x] First reviewed-reference batch extended to Skardu, Murree, Swat and Lahore.
- [x] Multiple priced demo hotel/transport options, safe user preferences and source-aware browsing UI.
- [ ] Larger reviewed inventory and complete supplier quotes eligible for planning.
- [ ] Reviewed activity weather-suitability tags (schema exists; values remain unreviewed).
- [x] Test rejected batches, units, duplicate IDs and snapshot stability.
- [x] Read-only filtered/paginated stays, transport and activities APIs.

Latest: [reviewed-options implementation](m2-reviewed-options.md). The first batch and multiple-option flow are delivered; larger supplier-priced inventory, suitability review and live-cloud setup remain pending.

## M3 — agent pipeline

- [x] Orchestrator + accommodation + transport + activity + weather + cost + itinerary modules.
- [x] Ranked multiple options and cheapest valid baseline; explicit preferences retained.
- [x] Dated demo eligibility/weather policy, reasons and versioning.
- [x] Gemini receives bounded candidates and dated allowlists; strict per-date output validation.
- [ ] Explicit unscheduled free-time representation after v2/UI support.
- [x] Planning admission budget/provider deadlines, shared cached weather and safe fallback diagnostics.
- [x] Test weather substitutions, budget improvement and incomplete options.

Evidence: [M3 implementation](m3-implementation.md). Core agents are delivered. Free-time schema/UI support and real-site suitability review remain follow-up work; no eligible option currently yields an explicit incomplete-options error.

## M4 — identity, snapshots and saved plans

- [x] Firebase ID token verification, anonymous identity and signed-in identity (local emulators verified).
- [x] Server-owned immutable results with expiry/revision.
- [x] Owner-scoped save/list/read/delete and cursor pagination.
- [x] Idempotent saves; no browser-supplied totals or owners.
- [x] Retention/cleanup that preserves saved and receipt snapshots.
- [x] Two-user denial, expired token/result and duplicate-submit tests.
- [x] Frontend adapter/auth/saved-trip integration behind readiness flags.

Evidence: [M4 login/saved trips](m4-implementation.md). Local account save/reopen flow is implemented. Live Firebase project/credential/provider deployment remains an environment-specific follow-up.

## M5 — durable jobs

- [x] Atomic job/idempotency creation and owner-scoped status endpoints.
- [x] Separate worker, transactional leases/heartbeats and publication fencing.
- [x] Cooperative cancellation and atomic result/status publication (already-sent provider calls may finish; publication is fenced).
- [x] Bounded attempts/deadline/rate limits and reconnect polling.
- [x] Worker-kill, competing claims, stale completion and cancellation publication-fence checks; see M5 evidence.
- [x] Real queued/running progress and reload resume; no invented percentage.

## M6 — release and viva

- [x] Protected v2 generation/results/saves/jobs/receipts/assistant and frontend integration; public v1 compatibility retained.
- [x] Local Windows launcher and readable API/worker logs.
- [x] Local runbook/secrets/readiness and isolated backup-restore validation. Cloud deployment remains unconfigured/unverified.
- [x] Fixed five-destination AI/baseline comparison and single-run service latency evidence (not a statistical benchmark).
- [x] Full owner-safe plan → generate → review → save → reopen journey, including actual headless assistant and signed-in UI.
- [x] Architecture, sequence, database diagrams and per-agent viva notes.
- [x] Record release gates and known data/availability limitations.

## M7 — optional mock receipt

- [x] Server saved-plan revision + explicit demo acknowledgement.
- [x] Immutable receipt and idempotency checks.
- [x] Digital receipt clearly states no payment and no supplier booking.
- [x] Direct owner-only itinerary and demo-receipt PDF downloads; see `pdf-export.md`.

Checkmarks describe implemented and verified capabilities; unchecked items remain follow-ups. See dated implementation/evidence records for scope.

M7 local demo receipt evidence: [implementation](m7-implementation.md). Browser printing and direct PDF downloads delivered; see [PDF export](pdf-export.md).

M6 local release work: [release gates/runbook](m6-release.md), [architecture and viva](architecture-and-viva.md), [live evaluation](evaluation-latest.json). Local browser/mobile/print and isolated restore gates passed; real-cloud deployment remains open.

12 November: requested local M6 acceptance completed headlessly without Windows screen capture. See final evidence in [M6 release](m6-release.md); real-cloud deployment and supplier inventory expansion remain follow-up scope.

Reviewed-data expansion: [five-destination source batch](reviewed-dataset-expansion.md) adds real hotel/transport/activity browsing coverage (66 references). Full supplier-priced eligible inventory remains outstanding; unknown quotes are not promoted into planning totals.


## Three-plan extension — 14 November 2026

- [x] Distinct Economy/Standard/Premium candidates with shared catalog/forecast and exact group arithmetic.
- [x] Honest over-budget/limited-inventory states; no invented price premiums or supplier fees.
- [x] Versioned durable output mode, atomic owner-scoped set/child publication, recovery/cancellation and retention.
- [x] Responsive comparison, explicit selection, selected-plan assistant/save/PDF/demo receipt and old-snapshot compatibility.
- [x] Live headless/browser and regression checks; see [implementation/evidence](three-plan-implementation.md).
