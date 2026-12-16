# Five-destination tool-using AI implementation

16 November 2026. Hunza's existing planning slice now also supports **Skardu, Murree, Swat and Lahore** through the same destination-scoped workflow. No model fine-tuning or training data is required.

## Changes

`Agents/travel_workflow.py` provides the shared `TravelWorkflow`. Every run binds its discovery tools, quotes, weather query, itinerary validation and costing to the validated trip destination. The seven logical Gemini roles retain their separate instructions, allowlisted tools, typed decisions and bounded execution. `Agents/hunza_workflow.py` retains compatibility imports for existing code.

| Destination | Reviewed hotel references | Route references | Activity references |
|---|---:|---:|---:|
| Hunza | 5 | 3 | 5 |
| Skardu | 5 | 3 | 5 |
| Murree | 5 | 3 | 5 |
| Swat | 5 | 3 | 5 |
| Lahore | 5 | 4 | 5 |

These are existing source references, not dated available supplier offers. No new supplier facts or prices were invented for this extension.

`POST /api/real/agent-plan` accepts the five supported destinations. Authentication, idempotency, owner-only run lookup, canonical quote checks and save authorization remain unchanged. Saved titles now reflect the actual destination, for example **Skardu AI itinerary**. Existing Hunza saved records and old result shapes remain readable.

`Frontend/components/travel-agent-planner.js` displays the selected destination in the run button and result heading. Switching destinations discards the previous private result and remounts the destination form; late responses cannot replace the new trip. Existing Hunza component imports are retained through a small compatibility export.

## Invariants

- Model-selected hotel/route/activity IDs must belong to the retrieved destination-specific shortlist.
- Cross-destination quotes cannot satisfy costing, even when party size, dates or budget happen to match.
- Complete prices require exact-scope published quotes, all mandatory taxes/fees, independent return fares and coverage for the itinerary's actual activity IDs, meals and transfers.
- Missing prices stay null. Budget is a user constraint, never a substitute for a supplier price. Economy/Standard/Premium are not manufactured through percentages or repeated options.
- Open-Meteo receives the actual selected destination; partial/unavailable forecasts remain explicit.
- Itineraries remain provisional where hours, access, travel duration or date-specific availability are unknown. No supplier booking or payment tools were introduced.
- Reopened itineraries remain historical; rerun to refresh weather and quotes.

## Local use

Open http://localhost:3001/planner, sign in, select a destination, and enter dates, travellers and group budget. In the AI section enter rooms, departure city and preferences, confirm the adult party, then use **Run [destination] AI agents**. Expand **See actual AI agent tools**, inspect missing-cost notices, save the itinerary and reopen it from Saved trips.

## Verification

Backend tests exercise all five seven-role graphs, destination-specific source/forecast routing, cross-destination model-ID rejection, cross-destination price rejection and full-cost activity alignment. Synthetic complete quotes are in-memory tests only, never production offers. Existing auth, saved-trip, real quote, assistant and weather contracts are included. Frontend tests cover all five destination labels, typed submissions, null-cost display and clearing results on account/destination changes.

Live browser verification uses disposable verified Firebase accounts, actual Gemini function calls and actual Open-Meteo. Each destination's result is recorded separately in `skardu-agent-live-check.json`, `murree-agent-live-check.json`, `swat-agent-live-check.json` and `lahore-agent-live-check.json` only when its run and save/reload/reopen assertions pass. Screenshots are under `Docs/design/travel-agents/<destination>/`. No Windows screen-capture session is used.

The execution/booking boundaries documented in [the original planning slice](hunza-agent-implementation.md) still apply: bounded synchronous execution, persisted final results/progress, no automatic LangGraph crash resume and no real supplier bookings or merchant payments.


Transient Gemini transport failures and HTTP 500/502/503/504 now receive at most one read-only retry within the existing call/workflow deadline. Authentication and invalid-schema requests are not retried. Repeated failure still stops with an explicit provider error; there is no fabricated fallback. Offline retry tests cover timeout recovery, transient status recovery, exhausted retries and auth/schema non-retry behavior.


## Verified outcome

All four new destinations passed actual browser runs on 16 November 2026: seven real Gemini roles, exact destination-scoped activity IDs/dates, live Open-Meteo coverage, null full-trip totals, Firebase save/reload/reopen, restored preferences, repeated-save idempotency, owner isolation and mobile layout. Actual production published quote count was zero; no synthetic quotes were published. The original Google account remained enabled and linked with its two existing trips intact. A fresh interactive Google OAuth consent/login was not automated.

58 backend tests, 40 frontend tests and the production build passed. Existing real Firebase requirement save/reopen/edit/resave, cross-tab login and owner isolation also passed. See `travel-agents-live-summary.json`, the four destination evidence files and `travel-agents-existing-account-check.json`. The first Murree provider request failed safely; the rerun after adding bounded transient retries passed. Temporary test identities and their snapshots are cleaned after verification.


A fresh four-destination browser demonstration additionally compared every mandatory tool name/status and the exact stored agent traces, itinerary and costing after save/reload/reopen. All four snapshots matched, with available actual weather and null full-trip totals. The browser check also recognizes explicit unavailable forecasts and blank, unconfirmed activity days as unknown data rather than inventing replacements; named activities must still match the destination's source records. Fresh evidence is in `travel-agents-live-summary.json` and each destination's screenshot folder.
