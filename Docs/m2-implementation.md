# Local launcher and M2 catalog foundation

11 November 2026 · M0 complete; M2 foundation implemented, reviewed-data work remains

Latest increment: [reviewed references and multiple options](m2-reviewed-options.md) adds a source-reviewed batch for all five destinations, multiple priced demo alternatives, preference selection and frontend integration. The remaining-work section below describes the earlier foundation handoff; consult the latest increment for current scope and limits.

## Delivered

- `Start-Roamify.cmd` / `Stop-Roamify.cmd`: double-click Python-based launcher, hidden API/frontend processes, bounded identity/readiness probes, separate ignored logs, atomic process-state writes and launcher locking. Stop verifies PID creation time, command and workspace before stopping the recorded tree. Existing healthy servers are reused; unrelated/broken port occupants are refused. It does not alter execution policy or system startup.
- `Backend/repositories/`: shared validated snapshot, JSON adapter and Firestore adapter behind an explicit repository contract. Planning obtains one snapshot before any provider call and resolves/costs against that same snapshot. Existing v1 response shape and sample revision remain compatible.
- Firestore catalog revision bundles, content-hash validation, transactional expected-revision publication and immutable historical reads. Entire batches validate before writes. A 700 KB cap bounds the small-FYP bundle implementation. Normalized multi-option collections remain future schema work.
- `Backend/import_catalog.py`: local validation or explicit server-side publication; retains all five destinations. Duplicate IDs, wrong units, invalid capacities/prices and cross-destination references reject the batch. Exact publication retry is idempotent; changed concurrent imports conflict.
- Three read-only APIs: `/api/v2/catalog/stays`, `/api/v2/catalog/transport`, `/api/v2/catalog/activities`. They support destination ID filtering, a maximum page size of 50, stable ID order and revision/filter-scoped cursors. A changed catalog yields 409 on an old cursor. No browsing request generates AI.
- `/api/health/live` and `/api/health/ready` separate process liveness from validated catalog readiness. Storage failures return a safe 503; configured Firestore never silently falls back to JSON.
- Official Firestore Python client, locked dependencies, local Firebase CLI tooling, emulator configuration, deny-all browser rules and an index exemption for revision records. Portable Java was downloaded only into ignored workstation-local tooling, without changing global Java settings.
- [Local startup/database runbook](local-development.md) includes default JSON mode, Firestore emulator mode, imports, live-cloud credential setup and regression commands.

The existing frontend still receives its original `/api/destinations` response, now through the repository. This avoids an unnecessary frontend rewrite: all three browsing pages already consume that catalog. New paginated APIs provide the next catalog interface; the current frontend has not been migrated to pagination or alternative-selection controls.

## Verification performed

1. Original 33 backend cases passed after the repository extraction. The combined backend suite ran 40 cases: 39 passed and the explicit emulator integration case skipped in ordinary offline mode. That integration case was then run against the actual local Firestore emulator and passed separately.
2. New boundary cases cover detached snapshots, invalid imports, strict configuration, safe storage errors, liveness during storage failure, filtering/pagination, invalid and cross-kind cursors, changed revision conflict, unchanged v1 destination shape and one-snapshot-per-generation.
3. Emulator integration exercised transactional publication, exact retry, expected-revision conflict, invalid-batch preservation, historical reads, repository selection, readiness and API catalog reads. Anonymous emulator REST read/write requests against the configured project both returned 403.
4. A Firestore-backed FastAPI live smoke returned Hunza `generation=assisted`, `forecast=available`, a matching catalog revision and PKR 80,000 total for three travellers/two nights. Provider availability can still vary; existing labelled fallback remains supported.
5. All 16 existing frontend tests passed. `check-modules.mjs` passed all eight routes and standalone available weather through `localhost:3001` after restart. Frontend source/build was unchanged, so no new production build was necessary.
6. Final launcher exercised start, identical repeat-start, stop of both process trees, released ports, refusal of an unrelated test HTTP server on 8000 without terminating it, and successful restart. Earlier PowerShell readiness/policy issues were resolved by the final Python launcher; those earlier scripts are not retained as alternate launch paths.
7. Final live checks through the existing Next.js proxy returned 200 for all three new catalog lists and a Gemini-assisted Hunza plan with available weather and PKR 80,000 server total. Both everyday servers were left running on 8000/3001.

No API key or service-account credential was printed. Live Firestore cloud credentials/project were not configured. App defaults remain explicit JSON sample mode, so the everyday launcher does not depend on an emulator running. Firestore mode was tested independently using the same repository/service/API contracts.

## Remaining M2 work

- Source-reviewed Hunza inventory with evidence/price basis, then the other four destinations. No reviewed supplier records were fabricated or published. A successful schema validation is not supplier verification.
- Schema support for multiple stays/routes, extra source-review metadata and activity suitability tags, then associated browsing UI improvements and M3 ranking.
- A live Firebase project/IAM/configuration and deployed rules/indexes, when that environment is supplied. Local emulator success is not a live-cloud verification.

Firestore currently stores a bounded catalog bundle per revision rather than the original plan's separate hotel/route/activity collections. This keeps immutable publication small and testable with the existing v1 one-stay/one-route shape. Split the revision storage before exceeding the size gate or adding a larger catalog. No saved user trips, authentication, jobs, payments or receipts were implemented by this catalog increment.

Next: reviewed-data/schema increment within M2. Preserve all existing tests and the working JSON/Firestore adapters before moving to M3.
