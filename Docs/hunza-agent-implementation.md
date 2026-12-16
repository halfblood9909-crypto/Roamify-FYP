# Hunza tool-using AI slice — 16 November 2026

Originally implemented as the first-destination planning slice; now extended to all five destinations in [the shared travel workflow](travel-agent-destinations.md). No fine-tuning, training dataset, reservation, booking or payment capability is claimed.

## What executes

Authenticated browser → FastAPI → LangGraph → seven Gemini role loops → validated itinerary → canonical supplier costing → private Firebase save/reopen.

| Role | Actual tools available | Validated model decision |
|---|---|---|
| Supervisor | inspect_requirements, inspect_capabilities | Proceed with the confirmed brief or ask about a contradiction |
| Accommodation | search_stay_references, search_exact_stay_quotes, inspect_reference | IDs from the retrieved hotel/quote shortlist |
| Transport | search_transport_references, search_exact_transport_quotes, inspect_reference | IDs from the retrieved route/quote shortlist |
| Weather | get_forecast | Available, partial or unavailable, matching actual Open-Meteo output |
| Activities | search_activity_references, inspect_dated_weather | Retrieved activity IDs and bounded reason codes |
| Itinerary | get_approved_options | One activity suggestion per requested date, only approved IDs and requested pace |
| Budget | calculate_verified_costs | Available tier preference or a request for alternatives; never model-authored prices |

These are genuine Gemini function calls, using `parametersJsonSchema`, server-executed tools and function responses. Required evidence tools must return before each role can submit its typed decision. LangGraph enforces the planning dependencies in this first slice; the Supervisor decides proceed/clarify, rather than dynamically inventing arbitrary task graphs. Budget may request one bounded replan when complete options exceed the group budget. Hotel/transport shortlist decisions, activity choices and itinerary decisions come from Gemini, not the previous sample-ranking agents.

## Data and prices

Hotel/route/activity discovery uses existing reviewed source references. They are not live supplier availability. Exact quotes come from the published, reviewed Firestore registry. Weather uses the existing live forecast service/cache. No external hotel/transport booking API or arbitrary web-browsing tool is connected.

The calculator restricts input to approved hotel/transport shortlists and the itinerary's exact dated activity IDs. A whole-trip package's activity coverage must explicitly include those IDs. Administrators can now select those covered references in quote entry. Unknown activity coverage invalidates the complete total; it is never treated as zero. Existing non-agent comparison remains compatible with older quotes.

Canonical Economy/Standard/Premium amounts remain integer minor units and require genuine distinct complete quote levels. Exact rooms, dates, adult party, origin, visitor category, independent return fare, mandatory taxes, meals, local transfers and activities are checked. Quote revisions, fingerprints and expiry are reread transactionally before a priced result is committed or a selected quote snapshot is saved.

Itinerary validation confirms IDs, dates, requested pace and price alignment. Opening hours, access/effort, travel duration and operational feasibility are still unknown unless a future authoritative tool provides them. The UI explicitly presents a **provisional** itinerary. Forecasts do not establish road safety or site opening.

## Use locally

1. Open http://localhost:3001/planner and sign in with the existing Google/email account.
2. Choose Hunza, future departure/return dates, travellers and whole-group budget.
3. Under **Let the agents plan your journey**, enter rooms, departure city, visitor category and preferences; confirm the adult party.
4. Choose **Run Hunza AI agents**. Provider pacing can take several minutes; the workflow has a 240-second execution budget.
5. Inspect the provisional days, source links, weather and **See actual AI agent tools**.
6. Save the AI itinerary, then reopen it from Saved trips. Reopened results are explicitly historical; rerun to refresh providers.
7. Only when complete matching quotes exist, select a priced tier and save its canonical quoted snapshot separately.

## API, state and boundaries

- `POST /api/real/agent-plan`: signed Firebase owner, idempotency key, typed `AgentPlanRequest`; Hunza only. Browser prices and unknown fields are rejected.
- `GET /api/real/agent-plan/{run_id}`: owner-only run status, stage progress and historical result.
- `POST /api/real/agent-plan/{run_id}/save`: owner-only idempotent provisional itinerary save.
- `real_agent_runs`: owner, request hash/scope, lease/deadline, stage statuses, validated final result or safe error code.
- Existing `real_trip_owners/.../trips` stores `agent_itinerary` alongside requirement and quoted-plan snapshots.
- Existing `/api/real/plans/{id}/save` remains the authority for quoted snapshots.

Roles have separate tool allowlists, maximum four model turns and seven evidence tool executions per role. Only typed decisions and tool name/status traces are returned; provider thought text/signatures, credentials and raw responses are not persisted or exposed. Tool calls are process-paced; HTTP 429 receives one bounded retry. Errors return an explicit failure, never a fabricated fallback. This is not a distributed provider-quota service.

Execution is synchronous and bounded. Final results/progress persist, but this slice does **not** add durable LangGraph checkpoints, automatic crash resume, a new booking queue or transaction approvals. A timed-out browser may leave a read-only run finishing on the server; an expired run is inspectable as interrupted. Existing M5 jobs are unchanged. Full provider booking, payments and durable agent execution remain later milestones.

## Verification

Offline contracts cover evidence-before-submit, allowlists, unseen IDs, wrong dates/weather, deadlines, unknown-price preservation, exact activity coverage and integer three-tier costing. Frontend checks cover typed requests, unknown-price display and account isolation. Isolated Firestore checks verify real canonical transactions and ownership with explicitly synthetic QA quotes, cleaned afterward. Live-browser evidence is recorded separately in `hunza-agent-live-check.json` only after a successful actual provider run; synthetic QA prices are never published as production offers.


Verified on 16 November 2026: all seven real Gemini roles completed in a headless browser with actual Open-Meteo coverage. AI itinerary save, browser reload, reopen, preference restoration, owner isolation and mobile checks passed. The actual production registry had zero published quotes, so every full tier total remained null. Existing Google account remained enabled and linked, with its two original saved trips intact. This does not claim a new interactive Google OAuth login was performed by automation. The existing real Firebase requirement save/edit/resave regression also passed. Backend: 51 tests; frontend: 39 tests; production build and dependency consistency passed. See `hunza-agent-live-check.json`, `hunza-existing-account-check.json` and `real-saved-trips-browser.json`.
