# Published supplier quotes → real price tiers — 15 November 2026

## Use

Sign in, enter destination, dates, adult travellers and whole-group PKR budget in Trip Planner. In Compare real quoted plans, enter exact requested room quantity, departure city and visitor category, and explicitly confirm the party is adult-only. Compare published plans reads actual reviewed supplier records. The earlier basic readiness check only validates requirements and requests this additional scope; it does not claim that the quote registry is globally unavailable.

Economy is the lowest complete quoted combination. Premium is the highest complete nonredundant quoted combination considered. Standard is a deterministic balanced, strictly intermediate priced alternative, not a luxury/quality claim or a claim of a statistical median. Candidates use exact-date/group hotel and independently priced return transport options. Component choices are never scaled to different quantities, dates, origins or visitor categories. Two price levels produce Economy/Premium and an unavailable Standard; one level produces only Economy. No duplicated price is presented as a newly invented tier. Above-budget plans remain explicitly above budget.

Full cost requires hotel, independent outward/return transport, all planned activity/admission coverage, all required trip meals and planned local transfers. Activities are either a quoted activity per itinerary day or an explicitly supplier-confirmed full-range package. Mandatory component taxes/fees must reconcile; included taxes are not added twice. Amounts and sums are integer PKR paise. Unknown components mean total_minor=null and within_budget=null. No meal allowance, free admission assumption or doubled return fare fills a gap. Total covers the listed service scope; supplier exclusions and optional/unplanned personal spending are not silently included.

## Admin coverage

The quote desk now also supports full-trip meal and local-transfer services. Their registry references are service types, not fabricated suppliers; actual company, source, terms and evidence are required. Publication requires explicit full-service confirmation and a substantive scope statement. Hotel/return-transport packages can explicitly cover all trip meals, transfers and/or activities for every adult and all dates, backed by the inclusion statement. Breakfast alone does not satisfy full meals. Multi-day activity packages need explicit full-service confirmation before replacing per-day activity quotes. All flags default false and scope changes clear them with the old prices/evidence.

## Canonical results and saved plans

POST /api/real/plans accepts RealPlanRequest and an Idempotency-Key; only signed-in members can use it. A bounded query reads published destination quotes, validates evidence hash, stored total, exact scope, availability, current supplier expiry and 24-hour recheck deadline. Reference IDs must remain in the reviewed registry. Invalid storage/integrity fails visibly; no sample fallback. Candidate expansion is bounded and fails rather than silently truncating authoritative options.

Complete available tiers are stored as owner-only real_plan_results. A Firestore transaction rereads every selected quote's revision, status, price, evidence and full quote fingerprint before publishing the canonical result. Expiry/revocation during comparison aborts with 409. Retried canonical sets are rechecked. No complete result is stored for an incomplete comparison.

POST /api/real/plans/{id}/save accepts only a tier. The server loads the owner's canonical set and stores the selected trusted snapshot; no browser price, total or component list is accepted. Save is idempotent per set/tier. An expired/changed quote prevents a new save. Other owners receive 404. Existing requirement saves remain unchanged.

Saved quoted snapshots include source references, component breakdowns, quote revisions, original scope and effective expiry. Reopening through /api/real/saved-trips/{id} rechecks supplier status/revision/expiry. An expired/changed snapshot retains its historical amount and displays a recompare warning instead of claiming current budget fit. Listing always labels quoted prices historical pending reopen. Form edits invalidate selection, and account changes cannot render another owner's selected price. Cost & Budget shows the selected quoted breakdown; without one it asks for a selection. Google sign-in, old saved requirements, natural-language Gemini extraction and standalone weather remain connected.

No booking, stock reservation, payment or receipt is created by comparing/saving a quote. Never treat manual quote confirmation as inventory reserved.

## Verification and actual data status

43 backend boundary/costing tests, 38 frontend tests and production build passed. Tests cover strict distinct tiers, missing costs, included charges, independent return legs, package-versus-separate-service price ranking, partial meal rejection, exact rooms/origin/party, expired/revoked records, honest over-budget status and stale snapshot display.

Real Firestore generation/save/open transaction checks ran only in isolated QA collections: three canonical totals, retry behavior, owner isolation, browser-price rejection, revocation on reopen and expiry on save passed. Isolated records were removed. Evidence: real-plan-transactions.json.

A real Firebase browser login exercised the production empty-quote response: incomplete tiers and no totals. Positive three-tier selection/save/open display, Cost page and mobile rendering used a clearly synthetic response contract derived from the isolated Firestore run; these were not production supplier prices. Evidence: real-plan-ui-browser.json and design/real-quoted-plans. Temporary browser identities were removed.

Existing live Firebase requirement save/reopen/edit-resave/cross-tab/owner-isolation checks passed. Actual Gemini/weather and provider/page checks passed. The original Google account and its saved trips remain intact. No synthetic quote or priced itinerary was published in production. Actual customer-price totals will appear only after genuine complete matching quotes are entered and published by the administrator.
