> Historical local test milestone. Current default is real-only; see [current availability](real-only-conversion.md). Simulated workflows described below are not active in real mode.

# Three-plan comparison — implemented local release

14 November 2026. Economy, Standard and Premium comparison is implemented in the authenticated/anonymous-local account planner, using approved demo inventory. Live supplier pricing remains separate and unverified.

## Delivered behavior

One reviewed trip brief generates a durable recommendation set. Desktop shows three comparison cards; mobile stacks them. Each available alternative has a genuinely different total and actual hotel/transport/activity choices. The user explicitly selects a child itinerary before viewing its full details, saving, asking itinerary questions, exporting a PDF or confirming a demo receipt. No plan is automatically saved or confirmed.

The latest actual browser case used Hunza, three travellers, two nights and a PKR 100,000 group budget. It returned Economy PKR 65,000, Standard PKR 78,800 and Premium PKR 93,200. These are dated test-run demo estimates, not market prices or supplier quotations. Premium means the higher displayed price band, not verified luxury.

## Generation and budget policy

`Backend/services/recommendations.py` shares one immutable catalog and forecast across all alternatives. Accommodation/transport agents rank full-group quantities; dated activity/weather allowlists are reused. The candidate pool combines all eligible stay/route pairs with per-day low/middle/high/varied approved activity scenarios, plus at most one validated Gemini-proposed sequence. It is bounded at 5,000 candidates; overlarge input is rejected rather than silently dropping the minimum.

The exact minimum scenario is included. Candidates are deduplicated by actual selections, then represented at distinct total levels. With at least three affordable levels, choose lowest, middle and highest affordable levels. With one/two affordable levels, retain them and add the nearest higher-priced levels, clearly over budget. With none affordable, show the lowest available distinct levels and exact shortfalls. Insufficient distinct inventory produces explicit unavailable cards, never cloned options or fabricated markups. Explicit stay/transport preferences are respected across the set.

Implementation detail relative to the plan: one existing bounded Gemini call contributes an approved activity scenario to the common pool; it is not three independent model calls or an AI-authoritative price response. The server selects the cost bands. `ai_proposal` records whether that proposal was actually accepted; every child records its own assisted/deterministic status. In the latest browser case the proposal was assisted, but the selected cost levels used deterministic scenarios, so none of those children was falsely labelled AI-generated. If even the cheapest candidate exceeds budget, AI is not called. Unknown supplier prices do not enter this pool.

## Contracts and persistence

- `CreateJobRequest.mode`: legacy `single` by default, or `three_plans`. Mode/version participate in new-mode idempotency hashing; legacy retry hashes remain compatible.
- Existing `/api/v2/plan-jobs` queues both modes. Success exposes either `result_id` or `recommendation_set_id`, never an ambiguous ID. Worker dispatch preserves old jobs lacking mode.
- GET `/api/v2/recommendations/{id}` is bearer-authenticated, owner-scoped and no-store. It returns the set and authoritative child envelopes. Parent hash binds content and child references; child revisions and owner/integrity checks are verified on read.
- Set and children publish in one Firestore transaction under the renewable lease/deadline/nonce fence. Duplicate/stale workers and cancellation cannot publish partial/orphan comparison children.
- Children remain ordinary immutable result snapshots with optional `recommendation_tier`. Existing save, Q&A, PDF and receipt boundaries accept the selected child ID/revision, never browser prices.
- Selected saved plans preserve their tier in the server title, PDF and receipt. Reopening a saved child can reopen its original comparison while the container is still valid. A container expires after 24 hours for guests or seven days for members; saved/receipt child retention is independent.
- `scripts/cleanup_comparisons.py` is bounded and dry-run by default; `--apply` removes expired comparison containers only. Existing result cleanup separately protects saved/receipt snapshots. New map/array index exemptions are included in `firestore.indexes.json`; no production rules/index deployment is claimed.

Legacy v1 generation and legacy single-mode jobs remain one-plan compatibility paths. With local account services ready, the current UI requests three-plan mode, including anonymous account planning. If account services are disabled, the old public preview remains single-plan and cannot claim private comparison persistence.

## UI and existing integrations

Owner-scoped session state stores the comparison reference and selected result. Reload fetches the comparison from the server without regenerating. Changes to the brief mark the whole set stale. Switching alternatives cancels late save work, clears obsolete answers/demo acknowledgement and points every module to the selected snapshot. Account changes hide/clear private comparison state.

The live browser found an existing timing issue where late account-preview hydration could overwrite a destination entered immediately after reload. Controls now wait for hydration; a regression test covers this. Explicit cancellation also clears the old retry key so a new attempt does not reopen a cancelled job.

Natural-language brief extraction starts the same recommendation job. Q&A requires an explicitly selected child. Saved-trip reopening, selected-tier PDFs, demo receipts, standalone weather and all eight module routes remain supported. Source labels continue to distinguish demo prices, reviewed reference evidence and unavailable complete supplier quotes.

## Verification

- Backend: 132 cases, 131 passed and one explicitly gated catalog integration skipped. Local account/job emulator gates enabled. Added coverage for five destinations, quantity boundaries, one/two/no affordable levels, insufficient diversity, invalid AI IDs, shared context, idempotency/mode conflicts, stale lease recovery, cancellation, owner denial and saved-child retention after expired-container cleanup.
- Frontend: all 31 tests passed; production build passed. Comparison adapters reject duplicate/mismatched tiers/totals/weather; UI requires explicit selection and saves the correct child. Hydration and old-account PDF cancellation remain covered.
- Actual headless browser: three distinct options, reload before selection, all three selections/save/PDF/Cost flows, Premium demo receipt, original Standard saved snapshot reopening, Standard-specific live assistant total, foreign-owner 404, mobile and light/dark layout passed. Evidence: `three-plan-browser.json`; screenshots/exports: `design/three-plans/`.
- Full assistant journey rerun: real Roman Urdu extraction → three-plan generation → Standard selection → live itinerary questions → save → sign out/in → reopen → reload without another job → Q&A; mobile images on all eight modules plus login/saved trips and print PDFs passed. Recorded in updated `m6-browser-evidence.json`.
- Downloaded Economy/Standard/Premium PDFs and Premium receipt contain the correct cost-band label. Selected Premium itinerary/receipt pages were rendered for visual verification.
- No Windows screen capture or native capture helper was used. No real booking, payment, supplier quote integration or cloud deployment was performed.

## Reproduce and rollback boundary

Install `Backend/requirements.txt` (plus `requirements-dev.txt` for PDF test tools), build Frontend, and restart the owned backend/frontend/worker together through the local launcher. New worker code must accompany the new job mode. Run `node scripts/verify_three_plans.mjs` and `node scripts/verify_browser.mjs`; these create synthetic local accounts only. Legacy single-mode job/result APIs remain available for compatibility; do not point old workers at newly queued three-plan jobs.

Creation schema: `api/recommendation-content.schema.json`. Current route schema: `api/openapi-v1.json`. Original implementation plan: `three-plan-implementation-plan.md`. Supplier access limitations: `supplier-api-setup.md` and `real-pricing-integration.md`.
