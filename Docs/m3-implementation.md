# M3 ranked, weather-aware planning agents

11 November 2026 · Core agent increment implemented; v1 compatibility retained

## What changed

`Backend/services/planning.py` now pins one catalog snapshot and delegates to `Agents/orchestrator.py`. Focused Python modules implement accommodation, transportation, activity, weather, itinerary and cost decisions. No additional agent framework or dependency was introduced. Provider clients and persistence stay separate from decision logic; the cost agent delegates to the existing pure calculation function.

| Module | Responsibility |
|---|---|
| `accommodation.py` | Eligible priced stays, group room capacity and full-stay subtotal; stable `(subtotal, ID)` ranking |
| `transportation.py` | Approved per-person return routes from Islamabad, full-group subtotal and stable ranking |
| `activities.py` | Date-specific forecast policy and allowed activity IDs |
| `weather.py` | Shared bounded 15-minute forecast cache used by standalone lookup and planning |
| `itinerary.py` | Dated selection validation, varied deterministic arrangement and cheapest permitted baseline |
| `cost.py` | Authoritative room-nights, return fares, dated admission fees and meal allowance |
| `orchestrator.py` | Snapshot, shortlists, providers, budget improvement, validated result and explanations |

Contracts are typed in `Agents/contracts.py`. Existing `/api/plan`, `/api/destinations`, `/api/weather`, catalog paths, numeric money units and frontend response fields remain available. `planning` is additive metadata; earlier browser-session results without it still render.

## Ranking and budget behaviour

Stays rank by `ceil(people / room_capacity) × nights × nightly_price`, not just the advertised nightly number. Routes rank by `people × per-person return fare`. Ties use the stable catalog ID. Known-unavailable records are excluded. Quote-only reviewed references are never ranking candidates or model choices.

Shortlists contain at most five eligible stays/routes and twelve eligible activities per date. Larger activity sets retain the cheapest twelve with a stable ID tie-break; the cheapest baseline option is never truncated. A valid explicit user preference restricts its shortlist to that record; ranking never silently overrides it. An unavailable, unknown or other-destination preference fails before weather/AI calls.

Before calling Gemini, calculate a cheapest permitted baseline from the constrained cheapest stay/route plus the cheapest allowed activity on every date. Repetition is supported by the current sample plan contract; operating hours and route timing are not inferred. If this baseline already exceeds budget, skip Gemini, return its exact shortfall and explicitly label the deterministic result. Otherwise Gemini may arrange allowed choices. If its valid proposal exceeds budget and a cheaper approved baseline exists, replace it once and recalculate every cost line. No unbounded retry/optimization loop is used.

For three people/two nights in the default Hunza demo catalog without adverse weather: the family room costs PKR 17,000 for the stay, versus PKR 26,000 for two smaller rooms. Deterministic varied activities produce PKR 71,000 with the cheapest return bus; the cheapest repeated-activity baseline is PKR 65,000. These are sample fixtures, not supplier quotes. Tests retain the original explicit-selection and pure-costing cases while updating automatic-ranking expectations.

If a model arrangement is replaced entirely by the budget baseline, the published generation method becomes deterministic (`PLAN_BUDGET_BASELINE`), so the UI does not falsely call the final arrangement AI-assisted.

## Weather policy v1

The numeric code meanings follow [Open-Meteo's WMO documentation](https://open-meteo.com/en/docs). Codes 56/57/66/67 (freezing precipitation), 65/82 (heavy rain/showers), 75/86 (heavy snow/showers), and 95/96/97/99 (thunderstorms) trigger an indoor preference. A precipitation probability of at least 60% also triggers it. The threshold and preference are Roamify demo planning heuristics, not provider safety advice. Ordinary light drizzle (51) does not automatically trigger the freezing-precipitation rule.

On a restricted date only explicitly indoor-labelled catalog activities with a suitability basis are eligible. Unknown/mixed labels are not treated as confirmed indoor options. On a missing forecast date, preserve uncertainty and do not claim substitution. Each date returns its allowed IDs, restriction flag and reason. Actual weather temperatures/probabilities are never fabricated.

Five explicitly fictional indoor culture-session records were added as `activity_options`, one per destination, PKR 500/person. Their suitability basis is a sample activity design, not a supplier/site review. Existing activities retain their unreviewed suitability labels. This makes the FYP policy demonstrable without inventing claims that a real attraction is indoors or open. Opening hours, access, supplier capacity and road conditions remain unverified. Forecasts represent the existing town-centre coordinates, not every valley or activity location.

If no eligible activity exists, return a safe field/form-linked 422 with `NO_ACTIVITY_OPTIONS`; no invented attraction or zero-priced missing charge is inserted. Full unscheduled/free-time days require a coordinated v2 schema/UI change and remain deferred, as allowed by the original plan. Missing stays/routes similarly return explicit `NO_STAY_OPTIONS` / `NO_TRANSPORT_OPTIONS` errors.

## Gemini, deadline and provenance

Gemini receives only the bounded priced shortlists, approved activities, dated allowlists, request and actual forecast. Reviewed quote-only listings stay out of the prompt. Its global enum restricts inventory IDs; server validation additionally checks each array index against that date's allowed IDs. One invalid-output repair is allowed within the remaining time budget, then the existing honest deterministic fallback applies. Model prices, unknown IDs and ineligible dated choices never become authoritative.

The orchestrator uses a 20-second planning admission budget, provider timeouts are reduced to remaining time, and late proposals are discarded. This is synchronous bounded provider work, not a durable job or a guaranteed hard wall-clock cancellation of DNS/OS/network operations. Frontend abort/stale-response handling remains in place; durable jobs are M5 work.

The same bounded process-local forecast cache now serves planning and standalone weather. It stores only available/partial normalized forecasts, has 64-entry/15-minute limits and returns detached copies. Provider identity in cache keys isolates injected test clients while real requests share the same provider key. No cache value changes a saved or previously displayed plan silently.

## Frontend

Results offer “How your trip was chosen”: full-group ranked stay/route costs, cheapest baseline, budget-adjustment explanation and number of restricted dates. Daily notes contain actual dated policy reasons. Activities browsing includes the new labelled demo options and explains the policy boundary. The adapter validates selected prices, baseline bounds and dated allowed IDs before displaying the new report; older results remain compatible.

## Verification

- 60 backend cases: 59 passed in ordinary mode, one emulator-only case skipped there and passed separately against local Firestore.
- Twelve new M3 tests cover capacity-aware/tied ranking, explicit preferences, partial/missing weather, drizzle versus freezing codes, precipitation threshold, empty suitable inventory, unavailable stays/routes, recosted budget improvement/shortfall, no unnecessary AI for infeasible budgets, dated Gemini repair, deadline fallback, shared cache, report integrity, bounded activity shortlists and false-assisted-state rejection.
- All 20 frontend tests passed, including server ranking display and invalid dated-report rejection.
- Production Next.js build passed for homepage and eight module pages.
- Five-destination live proxy checks passed for hero image delivery, exact server quantities/costs, available weather, valid references, budget shortfall and date validation. Murree returned actual Gemini-assisted generation; other runs used labelled fallback/baseline states. Provider uptime is not guaranteed.

Actual browser verification returned an AI-assisted Hunza plan for three travellers/two nights: one indoor-labelled demo activity on a restricted forecast date, no restriction on a light-drizzle date, PKR 67,100 total, and correctly ranked PKR 17,000/26,000 stay subtotals plus PKR 30,000/37,500 group route subtotals. The explanation panel shows the PKR 65,000 baseline and cautions. Screenshot: `design/m3-ranking-weather.png`. At a 390px mobile viewport, both ranking sections remained present with no document overflow or broken loaded images. All eight routes and standalone weather passed the final local check.

No provider key was printed or changed. No auth, saved-plan, job or payment capability was introduced by M3.
