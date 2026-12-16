# Three-plan recommendations — implementation plan

14 November 2026. Planning only; this document does not mean the feature has been implemented.

## 1. Confirmed requirement and current gap

The user's clarified requirement is one trip brief producing three alternatives: Economy (cheapest), Standard (middle), and Premium (most expensive of the displayed alternatives). Inputs remain destination, dates, number of travellers and whole-group budget. Dates are necessary for nights, activity coverage and weather. This plan follows that clarification without claiming an independent new review of the original proposal.

Currently `Backend/services/planning.py` calls `Agents/orchestrator.py` for one `PlanV1`. The orchestrator ranks group costs, calls weather/Gemini and replaces an over-budget proposal with its cheapest baseline. Jobs, saved results, assistant questions, PDFs and receipts reference one immutable result. Calling that use case three times would repeat work and can collapse the alternatives to the same cheapest plan.

Build a separate recommendation use case with shared planning context. Preserve the existing single-plan contracts for old clients, jobs and saved snapshots.

## 2. Product rules

| Alternative | Selection rule | What the label does not establish |
|---|---|---|
| Economy | Lowest valid full-group cost under the documented catalog/eligibility scope | A live supplier booking or globally cheapest market offer |
| Standard | A distinct middle-cost alternative from the selected candidate pool | Unverified hotel stars, facilities or service quality |
| Premium | A distinct higher-cost alternative | Luxury or better service inferred merely from a higher price |

Initially tiers are **cost bands**, using the current approved demo inventory. Verified quality/amenity metadata would be needed before promising comfort upgrades. Do not invent facilities or raise a price by a percentage to manufacture a tier.

Budget policy:

- Prefer three distinct within-budget alternatives. Sort the feasible candidate pool by computed group total and stable tie breakers; choose the minimum, middle and highest distinct price levels in that affordable pool.
- If only one or two distinct affordable levels exist, keep them and fill remaining comparison positions with the nearest higher-priced valid alternatives. Mark each over-budget option and its exact shortfall. Explain that three affordable choices were unavailable.
- If no option fits, show the lowest available distinct cost levels as explicitly over-budget alternatives, including the minimum shortfall. Do not claim a feasible plan exists.
- Order the final displayed options by cost. Three different tiers require three different totals and actual inventory/activity differences. Alternatives that differ only by prose, date ordering with identical choices, or a fabricated surcharge are duplicates.
- If fewer than three distinct valid choices exist, show the available options and an explicit unavailable state for remaining positions. Never clone a plan or invent inventory to fill a card.
- Explicit hotel/transport preferences constrain every candidate. Explain limited diversity rather than silently ignoring a locked preference.
- Over-budget plans may be viewed, saved and exported with their warning; demo confirmation remains blocked by existing budget checks.

## 3. Agent generation and authoritative costing

One recommendation run uses one validated brief, one immutable catalog revision and one forecast snapshot for all alternatives.

1. Accommodation and transport agents evaluate actual eligible records using whole-group costs, capacity, room rounding, nights and both-person quantities as appropriate to the current demo contract.
2. Activity/weather agents produce per-date allowlists once. Missing forecast remains unknown; forecasts do not establish road safety or venue opening.
3. Generate a bounded, documented pool of distinct combinations and activity sequences. Always include the true cheapest valid baseline for the supported catalog scope. The pool-selection rule must not silently discard that baseline. Limit exploration explicitly and report that alternatives are from the approved catalog, not a market-wide optimum.
4. Cost agent calculates every candidate using existing server arithmetic. Remove invalid, duplicate and ineligible combinations; apply the budget/tier policy above.
5. Gemini may arrange the three alternatives in a single bounded structured call. It receives allowed IDs and date constraints, not authority over prices. Validate each final arrangement, recalculate totals, rerank and deduplicate. If AI breaks tier/order/eligibility constraints, use the corresponding deterministic candidate instead.
6. Attach a truthful per-option AI/fallback status and a short server-grounded explanation of concrete differences. Do not call every alternative AI-generated when only some were assisted.

Current real references and dated fare snapshots remain separate from eligible demo inventory. Unknown hotel taxes, activity fees or return charges cannot become zero or a demo substitute in a real-priced plan. Supplier API access is not required to implement the demo comparison feature.

## 4. Contracts, jobs and storage

Add a versioned recommendation-set contract containing the shared brief/revision, available alternatives, tier/availability information and server-owned child result references. Each available child retains its validated `PlanV1`, ID and revision, so existing result readers and immutable exports can continue operating.

Persist recommendation ownership and child membership on the server. A browser sends selected result IDs, never its own plan, price, owner or tier claim.

Extend durable job execution with an explicit output mode/version that defaults to the legacy single-plan mode for existing jobs. The new job-status/result contract must distinguish a recommendation-set reference from a single-result reference; do not put a set ID into a field whose consumer expects `GET /results/{id}` to return one plan.

Publish the set and its available children atomically under the existing worker lease/publication fence. Include generation mode/version in idempotency hashes. Recovery reopens the same published set rather than generating another three plans. Cancellation or a stale worker must not publish partial/orphan alternatives. Apply existing owner checks, retention and saved/receipt references to child snapshots and set cleanup.

No migration may reinterpret an existing saved single plan as three alternatives. Old saved trips and receipts remain readable without regeneration.

## 5. Frontend comparison and selection

After Generate, show three side-by-side cards on desktop and stacked cards on mobile. Each card shows the cost band, whole-group total, budget state/shortfall, accommodation, room count, return transport, activity highlights and the actual source/AI status. Keep the existing visual theme and labelled illustrative imagery.

Provide **View details** and **Choose this plan**. A comparison view may explain category cost differences, but no alternative is silently saved or demo-confirmed.

Once selected, shared trip state points to that child's actual server ID/revision. Accommodation, Transportation, Activities, Weather, Cost, Payments and Invoicing all use that selection. Selecting another alternative clears stale assistant answers, save status, demo acknowledgements and receipt context; it does not recalculate or overwrite the old immutable result.

Preserve the recommendation set and selection across page navigation/reload in owner-scoped state. Identity changes clear private comparison data. A changed brief marks the entire set stale and disables confirmation/export until the user generates or deliberately reopens an original saved plan. Loading, failed generation, retry, cancellation and fewer-than-three states must be explicit. No invented progress percentages.

## 6. Existing integration behavior

- Natural-language assistant extracts one reviewed brief and starts the recommendation flow. Q&A uses the explicitly selected child result. Before selection, ask the user to choose an alternative rather than answering about an ambiguous total.
- Save stores the selected child result using the existing authoritative ID/revision boundary. Preserve tier/set provenance as optional server metadata without breaking old snapshots.
- PDFs export only the selected immutable itinerary and clearly identify the selected cost band when server provenance exists. Old exports continue working.
- Payments/demo receipt refer to the selected saved child, retaining explicit acknowledgement and no-real-payment/no-booking notices. Switching comparison cards cannot reuse another child's acknowledgement or receipt reference.
- Weather is shared across the three contemporaneous alternatives; original saved forecast snapshots remain unchanged.
- Keep the current supplier readiness/pricing checker isolated. Three demo options do not imply three verified real supplier quotes.

## 7. Implementation order

| Milestone | Deliverable | Acceptance gate |
|---|---|---|
| T1 — contracts and candidate policy | Recommendation schema, deterministic distinct candidate generation, cost/budget/tie rules | Correct group quantities, ordered distinct tiers, honest limited-inventory states; old single-plan tests pass |
| T2 — agents and Gemini | Shared forecast/catalog context, validated three-option arrangement, per-option fallback | No fabricated IDs/prices; AI cannot defeat budget, eligibility or uniqueness policy |
| T3 — durable persistence | Versioned job mode, owner-scoped set/child snapshots, atomic publish/recovery | Reload, worker kill, duplicate request, cancellation and cross-owner tests pass |
| T4 — comparison UI | Three responsive cards, details and explicit selection across modules | Selected data remains consistent; mobile overflow, retry and stale-state checks pass |
| T5 — existing flows | Assistant, save/reopen, PDF, demo receipt and old-snapshot compatibility | Every action references the correct selected child, without browser-supplied prices |
| T6 — full acceptance and handoff | Browser checks, regression, current docs/demo walkthrough | Genuine three-plan journey and existing integrations verified; supplier limitations remain visible |

Implement T1 first. Do not enable comparison UI before server contracts and authoritative selection exist. Feature-gate rollout; restart/update both worker and backend together when introducing the new job mode. Retain the legacy single-plan path as the compatibility rollback, not a hidden fake three-card fallback.

## 8. Verification matrix

- All five destinations; 1/14 nights; 1/3/20 travellers; odd room capacity rounding.
- Three affordable alternatives; one/two affordable; all over budget; equal totals; insufficient distinct inventory; explicit locked choices.
- Cost order, exact ledger sums, no percentage markup, no copied variants, shared brief/catalog/forecast.
- Adverse/missing weather, no eligible priced options, partial AI failure, invalid AI IDs, timeout and total-deadline behavior.
- Owner denial, idempotency/mode mismatch, partial publish prevention, worker recovery, cancellation and pending-set reload.
- Select Economy/Standard/Premium in turn; all relevant pages, assistant answer, save/reopen, PDF and demo receipt must identify the selected child.
- Old single results, saved plans, receipts, assistant questions and PDFs continue working.
- Actual desktop/mobile browser flow; clear source labels and unavailable alternatives; no Windows screen capture/yellow border.

Completion means three genuine comparable alternatives when eligible inventory supports them, transparent exceptions when it does not, and unchanged correctness/privacy of existing integrations. This plan does not claim live supplier prices or cloud deployment.


## Implementation update — 14 November 2026

The local three-plan extension is now implemented and verified; see `three-plan-implementation.md` for exact scope, the one-call Gemini candidate strategy, compatibility and measured evidence. Original planning language above remains historical. Complete real supplier pricing and production deployment are not claimed.
