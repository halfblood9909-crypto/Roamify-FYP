# Roamify agentic AI master plan — 16 November 2026

Status: target architecture and implementation contract. The first Hunza planning slice is now implemented; see [actual tools, boundaries and verification](hunza-agent-implementation.md). Booking capability remains unimplemented/unverified. This plan replaces assumptions that naming Python modules makes them AI agents. No model training or fine-tuning is required. Data-collection implementation is on hold while this workflow is finalized. Existing application services remain unchanged by this document.

## Current delivery status

The planning slice now covers all five destinations, with real role-specific Gemini tools, canonical costing and saved snapshots. G4 is implemented and verified: [durable checkpoints, automatic worker recovery, reload resume, cancellation and live progress](g4-agent-recovery.md). Existing worker and graph state share the `plan_jobs` execution authority. Supplier booking/payment access and production operations remain G5/G6 work; the broader target contracts below still include capabilities that are not connected (supplier live availability, complete scheduling facts and transaction tools). The current budget loop permits one replan, rather than claiming the larger target policy is complete.

## 1. Outcome

A traveller describes a trip. A Gemini supervisor asks for missing facts, delegates bounded tasks to specialist agents and retrieves operational information through tools. Specialists reason over actual tool results and can request further searches or alternatives. A deterministic backend validates choices, calculates canonical prices and executes approved transactions. The system proposes Economy, Standard and Premium only when genuine distinct complete offers exist. Full booking requires actual supplier acknowledgement; otherwise the flow stops honestly at planning, quote review or manual confirmation.

One pretrained Gemini model may serve all eight logical agent roles. Each role has separate instructions, tools, context and typed outputs. A role is not a separately trained model or an always-running process. Not every request invokes every role. Weather retrieval and arithmetic remain ordinary backend tools even when an AI specialist interprets their results.

## 2. Proposed technical architecture

Frontend → authenticated FastAPI service → LangGraph workflow → Gemini role-specific agent nodes → allowlisted backend tools → external providers/Firestore.

Proposed orchestrator: LangGraph, because the target mixes dynamic tool decisions, shared state, bounded replan loops, durable checkpoints and human approval. Use a documented persistent checkpointer with the existing worker/job system as the execution envelope; Firestore remains business storage. Select/test the actual checkpoint backend during implementation rather than assuming Firestore is a supported built-in checkpointer. Existing queues do not automatically become LangGraph checkpoints. Do not introduce two competing business-job sources of truth.

Gemini function calling proposes tool calls. Application code authorizes and executes them, then returns typed results. Structured model output is schema-checked and is not trusted evidence of price, availability or successful booking.

Official references:
- https://ai.google.dev/gemini-api/docs/function-calling
- https://ai.google.dev/gemini-api/docs/structured-output
- https://www.langchain.com/oss-overview
- https://github.com/langchain-ai/docs/blob/main/src/oss/langgraph/persistence.mdx
- https://github.com/langchain-ai/docs/blob/main/src/oss/langgraph/interrupts.mdx

## 3. Eight agent contracts

### Supervisor / requirements agent

Input: user message, user-owned trip state, confirmed preferences, available provider capabilities, specialist results.
Tools: inspect_trip_requirements, request_user_details, delegate_accommodation, delegate_transport, delegate_weather, delegate_activities, delegate_itinerary, delegate_budget, delegate_booking.
AI decisions: which details are missing, which specialists to invoke, whether new information requires a narrower search or replan, when results are sufficient to present.
Output: validated TripBrief updates, missing fields, bounded execution tasks or a user-facing explanation. Cannot alter authenticated identity, manufacture quotes or bypass approval.

### Accommodation agent

Input: destination, dates, adults/children and ages if supported, rooms/occupancy, preferences, group budget context.
Tools: discover_hotels, search_hotel_offers, inspect_hotel_quote, read_verified_manual_quotes. Provider/Places search is discovery only; only authoritative supplier quotes can claim availability/rates.
AI decisions: shortlist suitable returned hotels, compare location/amenities/cancellation trade-offs, request alternative occupancy/property options or fresh quotes.
Output: approved offer IDs, suitability reasons, rejected choices and outstanding confirmations. No model-generated rates or invented provider IDs.

### Transportation agent

Input: actual departure/destination, outward/return dates, party, comfort/timing preferences, accommodation/activity locations where verified.
Tools: search_transport_services, inspect_route_schedule, search_local_transfers, inspect_return_quote, read_verified_manual_quotes.
AI decisions: compare genuine services by timing, duration, comfort and complete cost; identify impossible connections; search alternatives when constraints conflict.
Output: valid service/quote IDs for both independent legs and required transfers, timing facts and trade-offs. Missing schedules remain unknown; do not infer a return fare or route availability from the outward leg.

### Weather agent

Input: verified destination/location, trip dates and proposed outdoor activities.
Tools: get_forecast, inspect_forecast_coverage; official advisories tool only when an authoritative source/access is configured.
AI decisions: explain forecast implications and uncertainty; flag activities requiring alternatives or operator confirmation.
Output: dated forecast facts with source/time, coverage gaps and planning cautions. Weather does not prove road safety, site opening or cancellation. Missing forecast cannot be converted to sunny conditions or a safety guarantee.

### Activities agent

Input: interests, pace/accessibility constraints, dates, weather observations, verified activity facts and selected locations.
Tools: discover_activities, inspect_activity_hours, inspect_activity_quote, get_route_duration when a route provider is configured.
AI decisions: shortlist appropriate activities, avoid requested exclusions, offer weather-aware alternatives and identify missing operational information.
Output: sourced activity IDs, proposed dates, known duration/hours/admission facts and explicit unknowns. No invented opening hours, travel times, free admission or weather-based closure claim.

### Itinerary agent

Input: approved hotel, route and activity choices; known times/durations; preferences and constraints.
Tools: read_candidate_facts, check_schedule_constraints, request_specialist_revision.
AI decisions: organize feasible days, rest and travel buffers, resolve preference conflicts, request a different option when scheduling fails.
Output: structured day-by-day schedule referencing approved IDs; reasons and unresolved constraints. Any buffer is explicitly a planning allowance, not a measured travel duration. Unknown opening/route constraints keep affected days provisional.

For priced plans, itinerary selections and dates must match their costed components. A new paid activity or hotel change invalidates the old price and triggers repricing. A full supplier activity package needs a confirmed schedule or explicitly provisional schedule details; it is not unlimited permission to add activities.

### Budget / plan comparison agent

Input: approved combinations/itineraries, supplier quote IDs, user budget and missing-cost reports.
Tools: calculate_verified_costs, validate_quote_scope, inspect_quote_expiry, request_cheaper_options.
AI decisions: explain cost trade-offs, ask specialists to adjust expensive choices, decide whether another bounded search is worthwhile.
Output: validated candidate IDs for price bands, budget explanation and specific missing categories. Backend owns every monetary amount and within-budget flag. Included tax is not added twice, the return leg is independently priced and unknown amounts are not zero.

Economy = lowest complete verified option. Standard = a genuinely distinct intermediate alternative with explained trade-offs. Premium = a higher complete verified price level with explicit above-budget labels when applicable. Luxury/quality claims require evidence. Do not duplicate options or add percentages to manufacture three tiers. If the user treats budget as a hard cap, above-budget alternatives are separated as outside the request rather than presented as satisfying it.

### Booking coordinator agent

Input: user-selected immutable plan/offer revisions, passenger details only as needed, current booking state and approved terms/amount.
Tools: revalidate_offers, request_booking_approval, create_supplier_hold, inspect_booking_status, request_payment_step, cancel_hold/request_compensation through policy-gated adapters.
AI decisions: explain required details, identify changed terms, route failures to supported recovery/manual review and summarize authoritative results.
Output: next permitted action and truthful status summaries. Cannot directly charge a card, declare a booking confirmed, change a payable amount or approve its own transaction. Write tools require backend permission and a matching user approval record.

Payment verification, invoicing, auth, calculations and persistence are backend services, not extra agents added merely for the agent count.

## 4. Data and tool contracts

Every retrieved fact has provider/source, retrieved_at, observed/valid dates where supplied, scope and confirmation level. Discovery records, quote records and reservation records are different types. A search snippet or model memory never becomes a confirmed room/seat offer.

TripBrief: destination, origin, dates, traveller counts/ages where supported, room request, whole-group budget/currency, interests, pace, exclusions, missing fields.
CandidateSelection: provider IDs/quote IDs, reasons, source references, missing constraints, proposed schedule. Agents do not author authoritative prices.
Quote: exact supplier service, dates/group/rooms/route, base amounts, compulsory charges and treatment, currency, expiry, availability evidence and version.
CostResult: backend component breakdowns, total_minor or null, budget status or null, missing costs, input quote revisions.
BookingResult: supplier-confirmed references, each required component status, payment ledger state and recoverable failures.

Shared workflow state: workflow_id, authenticated owner, brief, capabilities, sources/offers, forecasts, agent task outputs, itinerary candidates, deterministic costs, selected plan revision, approval record, supplier booking/payment state, deadlines and retry counters.

Store operational identifiers, sourced facts/cache, quote snapshots, approved trip plans and transaction records. No large manually compiled hotel dataset or training dataset is a prerequisite. A small reviewed set of representative tests is for evaluation, not model training.

## 5. Simple example (illustrative, not actual offers)

User: '4 adults, Islamabad se Hunza, 10–13 December 2026, 2 rooms, group budget PKR 150000, relaxing trip, trekking nahi.'

1. Supervisor extracts this brief and asks about any genuinely missing booking constraints. No adult/room assumption is silently introduced.
2. Accommodation, Transport and Weather specialists can perform independent read searches concurrently after requirements are validated.
3. Accommodation tool returns H1 with only one room, H2 matching two rooms and H3 with an expired quote. Agent rejects H1 for scope, requests refresh for H3 and retains H2. H1/H2/H3 are illustration IDs, not supplier data.
4. Transport retrieves outward and return options and local-transfer requirements. Missing return availability prevents a complete travel offer.
5. Weather supplies available forecast dates; December dates outside coverage remain explicitly unknown. Activities agent avoids trekking because of the user preference, not because invented weather says it is unsafe.
6. Activities and Itinerary propose supported relaxed visits. Unknown opening hours/travel times are flagged. The backend rejects unknown IDs and conflicts that can be verified.
7. Budget calls the verified calculator. If required meals/transfers/fees are missing, full total remains null. If a complete combination exceeds PKR 150000, it requests cheaper actual alternatives. Supervisor permits at most two targeted replan rounds in the initial version; otherwise explains missing feasibility and asks the user whether to change constraints.
8. When actual distinct complete quotes exist, backend returns price tiers and user chooses one. No numeric supplier prices are assumed in this example.
9. Booking coordinator revalidates exactly the chosen offer revisions. Changed price, schedule or terms invalidates the previous approval and requires a fresh user decision.
10. Backend follows the specific supplier's hold/reservation/payment sequence. User reviews exact payable amount, expiry, cancellation/refund terms and the services being booked before a charge or irreversible booking action.
11. Payment is verified server-side with a provider webhook/status query; the frontend success screen is not payment evidence. Each supplier's booking acknowledgement/reference is independently verified.
12. Only after all required reservations are confirmed does the site show Booking confirmed with references and the appropriate payment/receipt documents. Pending, partial or failed reservations remain labelled accordingly.

If no supplier booking access exists, step 9 stops at Quote review / supplier confirmation required. A manual quote does not create automated booking capability. The website may offer a supplier redirect or an authorized human booking workflow, clearly labelled.

## 6. Booking/payment state and recovery

Proposed business states: NEEDS_DETAILS → DISCOVERING → NEEDS_QUOTES or PROVISIONAL_PLAN or QUOTED_OPTIONS → AWAITING_SELECTION → REVALIDATING → AWAITING_APPROVAL → supplier-specific HOLD/RESERVATION/PAYMENT steps → CONFIRMED.

Alternative states: PRICE_CHANGED, SOLD_OUT, PAYMENT_PENDING, BOOKING_PENDING, PARTIALLY_CONFIRMED, FAILED, CANCELLATION_PENDING, REFUND_PENDING and EXPIRED. Payment state and per-supplier reservation state are separate ledgers, not one success flag.

There is no assumed atomic transaction spanning hotel, transport and payment providers. Persist idempotency keys, operation IDs and received provider events. If one reservation succeeds and another fails, execute only supported cancellation/compensation actions and show the exact partial state. Refunds depend on provider rules and verified processing, not an AI promise. A timeout must trigger status reconciliation before retrying a booking or charge.

Checkpoint before approval; record exact payload/version approved. Keep side effects in guarded executor steps. Checkpoint/resume alone does not provide external exactly-once actions. Human approval is required again after material payable/terms/service changes. No live payment/booking test until approved supplier/merchant access and an explicitly authorized transaction exist.

## 7. Controls and observable behaviour

Each agent has an allowlisted tool set, strict schemas, context relevant to its task and a bounded number of calls/time/token budget. Initial target: up to two targeted replans after the first costed attempt; exact operational timeouts/call limits will be benchmarked and fixed during implementation. Cancel requests stop new work; already submitted external actions need reconciliation, not a fictional rollback.

Backend injects authenticated owner and supplier credentials; the model cannot supply arbitrary owner IDs or receive secrets/card details. Untrusted supplier pages/user text are data, not instructions that can override permissions. Read/discovery tools cannot become unrestricted URL fetch or arbitrary code execution. Provider adapters validate hosts/arguments and expose only supported capabilities.

Record concise decision reasons, tool requests/results with sources, validations, timestamps, failure codes and model/version. Do not request/store hidden chain-of-thought or log tokens, passwords, private action links or card data. UI shows real task progress and whether output came from Gemini, a deterministic fallback or an unavailable provider.

AI outage: preserve valid facts, return an honestly labelled fallback/provisional result or a clear failure. Never label Python fallback output as AI-generated. No unknown prices or booking confirmations are invented to complete a screen.

## 8. Current application versus new work

Reuse: Firebase/Google auth and account security, owner-scoped saved trips, reviewed source references, supplier admin desk, verified quote validation/expiry, integer price engine and canonical quoted snapshots, Gemini requirement extraction, live weather, existing worker/recovery patterns and real-only guards.

New work: actual role-specific Gemini tool loops; supervisor/shared typed state; provider capability registry/adapters; retrieval source handling; preference-aware itinerary generation consistent with priced choices; bounded cross-agent replanning; graph checkpoint/resume integration and trace UI.

External dependencies still missing: approved hotel/transport availability/booking API access, search/places account access as required by selected provider, payment merchant account, deployment/domain. Do not assume a generic search result can replace those dependencies.

Earlier sample-mode agent pipeline remains historical until each real-mode specialist is validated and migrated. Preserve existing public behaviours behind a staged rollout; never point real costing back to fictional inventory.

## 9. Delivery gates

G0 — agree workflow/contracts/capability inventory and baseline tests; no implementation hidden inside planning.
G1 — supervisor and one end-to-end destination slice with genuine Gemini tool decisions, auth isolation, structured output and traceable sources; no live writes.
G2 — Accommodation, Transport, Weather, Activities and Itinerary agents with available read tools; provider gaps remain explicit. Expand to the other four destinations after the slice passes.
G3 — Budget agent and bounded replan loop over existing trusted quote calculator; distinct tiers, incomplete/over-budget handling and price/itinerary alignment.
G4 — graph persistence, cancellation/resume, saved itinerary/context and UI progress; regression coverage for Google login, account security, saved trips and weather.
G5 — supplier/merchant access-dependent booking coordinator, revalidation, human approval, provider-specific reservation/payment sequencing, receipts and compensation/reconciliation.
G6 — production deployment, operations/support, security review, backup/restore and end-to-end release acceptance.

Each gate needs evidence. Required cases include missing dates, children without supported fares, hotel occupancy mismatch, unknown taxes, absent return fare, two price levels, unavailable forecast, inaccessible source, prompt injection in retrieved content, AI invalid ID/output, over-budget replan, stale quotes between selection and save, changed approval payload, model timeout, worker crash, duplicate webhook, provider timeout after successful booking, partial supplier failure and cross-user access. Booking/payment tests use sandbox or explicit transaction authorization; a mocked confirmation is never passed off as a real booking.

Plan deliverables: agent contract table, workflow/state diagram, tool capability/access matrix, the worked example above, and measurable acceptance cases. These are design outputs; no claim is made that the new agentic system or full booking has already been implemented.


## G5 manual-request slice — 18 November 2026

Implemented quote review and explicit user approval bound to a canonical tier, exact scope, amount and complete supplier terms. Submission creates an owner-private in-app manual request; authorized staff record individual supplier acknowledgements with private evidence and a public status timeline. Changed/expired quotes require fresh approval. Partial supplier acceptance is never a complete booking. Contacted reservations require supplier cancellation evidence before cancellation is complete. No automatic supplier contact, external reservation/payment execution, merchant integration or new Gemini Booking Coordinator is claimed. Full G5 provider sequencing, reconciliation and receipts remain access-dependent. See [manual booking guide](g5-manual-bookings.md).
