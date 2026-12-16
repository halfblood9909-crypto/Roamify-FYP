# Roamify frontend plan and design decision

> **Latest frontend structure:** [Eight dedicated module webpages](frontend-module-pages-plan.md), explicitly requested by the user on 10 November 2026, is the current route/navigation plan.

> **10 November 2026 update:** [Multi-page frontend plan](frontend-multipage-plan.md) now supersedes this document's single-page composition/route recommendation. See [source review](frontend-source-review.md) for the distinction between proposal modules, the context's explicit page list and the separate report still awaiting identification. Keep the current Open Horizons visual direction and working integrations.

> **Latest visual revision:** The user rejected the initial Field Notes appearance. [Open Horizons redesign notes](design/redesign-notes.md) supersede the visual recommendation below: cinematic hero, overlapping planning bar, open destination navigation, softer geometry and revised light/dark tokens. The API/component/state plan below remains the implementation contract. The standalone HTML at the same path has been replaced with the new direction.

25 October 2026 · Council recommendation · Implementation handoff

## Deliverables and boundary

This increment delivers a frontend plan, a multi-role council review and an offline, self-contained light/dark design. The existing Next.js/FastAPI prototype is the starting point. The HTML design is a review artifact, not an API-connected replacement. No commercial agreement in the source proposal has been accepted. No booking, payment, deployment or external message is authorized by the proposal text.

Open `D:\roamify\Docs\design\roamify-planner.html` to judge the design. It uses no external fonts, assets, requests or build step. Switch Appearance between System, Light and Dark; edit the brief; build a sample plan; save locally; review a mock confirmation. Preview controls expose network error, no options and over-budget examples. Sample data is bracketed, and loading is explicitly simulated.

## Council and synthesis

Four LLM agents collaborated: the coordinating frontend/design integrator, product/UX reviewer, backend/data reviewer and art direction/accessibility/QA reviewer. Each reviewer represented related specialist roles rather than claiming an independent human expert per role.

| Responsibility | Evidence / contribution |
|---|---|
| Product lead + travel UX | `council-product-ux.md`: source scope, traveller journeys, information architecture, state matrix |
| Backend architect + AI/data integrity + security | `council-backend.md`: actual API vs proposed API, contracts, ownership, provenance, jobs and failure boundaries |
| Art director + accessibility + QA | `council-design-qa.md`: theme tokens/contrast, interaction and responsive gates, source audit |
| Frontend integrator / council chair | This synthesis, standalone design, interaction verification and requirement audit |

Source basis: all 14 pages of the supplied Solvexa proposal reviewed by the backend council; product/design reviewers focused on modules, features, architecture, stack and deliverables. The supplied context adapts the proposal for an FYP. Current source files, not proposal promises, establish working capabilities.

The council converged on an **itinerary-first workbench**. A chat-first interface would hide inputs that the current API needs explicitly. A marketing hero would push the actual planning task below the fold. A short editorial opening, visible brief, dated notes and a cost ledger give this product a recognisable point of view without generic sparkle badges, glowing gradients or invented testimonials.

Resolved tradeoffs:

- Keep the sample API synchronous now. Introduce durable jobs and real progress stages only when LLM/provider latency makes them necessary.
- Design saved trips and optional mock confirmation now, but keep them explicitly local in the artifact. Production save requires persistence and ownership checks.
- Keep real weather as a separate capability. Missing forecasts are shown as unavailable; no weather adaptation is claimed until the service supplies evidence.
- Use system fonts and typographic structure in the mockup so it opens reliably offline. Photography can follow only when the project has licensed, verified assets.
- Default to OS theme, allow explicit Light/Dark and retain the choice if browser storage is available. Both themes preserve the same content and actions.

## Proposal-to-interface traceability

| Proposal need | Interface and data | Readiness |
|---|---|---|
| Five destinations | Supported destination select + quick choices | Current API/catalog |
| Trip planning / orchestrator | Structured brief, generating state, result identity | Sample endpoint now; real agents later |
| Accommodation agent | Stay summary, room count, nightly unit price, selection explanation | Sample stay now; verified ranked options later |
| Transportation agent | Visible Islamabad origin and return bus estimate | Sample route now; provider schedules/choice later |
| Activity agent | Date-ordered days, activity cost, expandable planning notes | Sample catalog now; filtering later |
| Weather agent | Date-specific availability/provenance and substitution reason | Unavailable in mockup/current API; live later |
| Cost agent | Whole-group total, remaining/shortfall, four categories, assumptions/exclusions | Current backend arithmetic; server remains authority |
| Itinerary LLM | Structured days + narrative from approved catalog records | Deterministic preview now; JSON validation/allowlist later |
| Payment/invoice agent | Optional review, explicit mock confirmation, printable digital summary | Local demonstration only; backend receipt later |
| Data collection + database | Source/freshness disclosure beside estimates | JSON samples now; curated/collected Firestore catalog later |
| Responsive frontend | Brief → compact total → days → detailed costs on mobile | Design CSS; browser layout gate before production |
| Review and confirmation | Edit/regenerate, save/reopen, optional mock receipt | Simulated artifact actions; future real service contracts |

## Routes and component plan

| Route | Components | API / prerequisite |
|---|---|---|
| `/` | `AppHeader`, `AppearanceSelect`, `TripBriefForm`, `DestinationChoices` | `GET /api/destinations` |
| `/planner` (or same page initially) | Brief + `GenerationStatus`, field errors, preserved draft | `POST /api/plan` now |
| Result on planner until ID exists | `TripSummary`, `CompactBudget`, `DayList`, `DayNotes`, `StaySummary`, `TransportSummary`, `CostLedger`, `WeatherPanel`, `DataNotice` | Current `SamplePlan` response |
| `/plans/[id]` | Same result components + stale-data notice | Auth + save/retrieve endpoints; feature-gated until ready |
| `/trips` | `SavedTripList`, empty/error/pending states | Auth + owner-only `GET /api/plans` |
| `/checkout/[planId]` (optional) | `MockReview`, explicit demo acknowledgement | Verified saved result/revision; mock checkout endpoint |
| `/receipts/[id]` (optional) | `MockReceipt`, print summary | Owner-only immutable server receipt |

Suggested eventual frontend files (plan, not files already created):

```text
Frontend/app/
  layout.js                 # Theme bootstrap and shared frame
  page.js                   # Planner composition
  plans/[id]/page.js        # Only after persistence exists
  trips/page.js             # Only after auth/list endpoint exists
Frontend/components/
  appearance-select.js, trip-brief-form.js, generation-status.js
  trip-summary.js, day-list.js, cost-ledger.js, weather-panel.js
  stay-summary.js, transport-summary.js, data-notice.js
Frontend/lib/
  api.js                    # Relative API calls, safe error normalization
  plan-adapter.js            # Current sample response -> view model
  theme.js                  # System preference + guarded local storage
```

Keep small components around independent behavior, not a separate component for every label. No chat framework or client-side agent orchestration is needed.

## Wiring and state ownership

```mermaid
sequenceDiagram
    participant U as Traveller
    participant UI as Next.js UI
    participant API as FastAPI
    participant C as Catalog / later Firestore
    participant A as Later server agents
    U->>UI: Destination, dates, total group budget, people
    UI->>API: GET /api/destinations (same-origin rewrite)
    API-->>UI: Supported sample catalog
    UI->>API: POST /api/plan (validated draft)
    API->>C: Read approved records
    C-->>API: Inventory and prices
    Note over API,A: Current planner is deterministic; future agents stay server-side
    API-->>UI: Validated itinerary, costs, sample/weather notices
    UI-->>U: Render server totals, assumptions and daily notes
```

Use the actual request schema in `council-backend.md`: destination name, ISO date strings, integer budget in whole PKR and integer people. Limits: 1–14 nights, 1–20 people, PKR 1–10,000,000. Current transport origin is fixed, so the UI must not send an unsupported editable city field.

`api.js` should return a discriminated result, normalize FastAPI 422 field paths, and distinguish server error from empty inventory. Use `AbortController` and a monotonically increasing request key; a stale response cannot replace a newer plan. Keep the submitted snapshot separate from the editable draft. Editing marks the shown result stale and disables save/confirmation until regeneration. Do not recalculate server totals in production React.

State belongs to:

- **Browser:** draft inputs, theme preference, expanded day notes, current request key. Never Gemini keys or Firebase Admin credentials.
- **FastAPI:** validation, catalog snapshot, generation, deterministic totals, authorized save/retrieve and mock receipt.
- **Future Firebase Auth:** identity for personal saved trips; verify token and ownership on the server. Guest planning remains available.
- **Future job service:** durable job status and result reference. Once introduced, use HTTP 202 + status polling, not timer-based fake agent progress. Detailed lifecycle and versioned result schema are in the backend council document.

View model adapter: expose `sourceMode`, trip dates/people/rooms/nights, daily items, money/units, weather availability, exclusions and warnings. For today's `weather` string, render unavailable. Later migrate through `schema_version` and explicit integer minor units; never reinterpret today's rupees as paisa.

## Interaction and failure rules

| State | Required UI | Recovery |
|---|---|---|
| Catalog pending/failure/empty | Form shell; generation disabled until supported choices arrive | Retry catalog; keep draft |
| Invalid brief / 422 | Linked field errors, preserved values, first invalid field focused | Correct field, clear old custom validity |
| Generating | Single active request; `aria-busy`; generic server-truthful status | No duplicate submission; retain submitted snapshot |
| Slow / disconnected | Plain delay/connection message, no invented percentage | Abort current sync request or reconnect to durable job later |
| Error after earlier success | Keep old result explicitly marked stale; error separate from result | Retry same brief; don't label old costs as current |
| Missing required stay/transport | Incomplete result, no full-plan confirmation | Adjust requirements; never fill with invented inventory |
| Weather unavailable / partial / out of range | Date-specific absence/uncertainty, existing useful itinerary remains | No sunshine icon or adaptation claim without data |
| Over budget | Exact positive shortfall, breakdown and edit controls | No silent removal of required cost categories |
| Unsaved/saving/save failed | Explicit status, no success before persistent ID returns | Retry with idempotency; keep result |
| Saved but stale | Snapshot timestamp, explicit refresh action | Regenerate deliberately; do not mutate receipt snapshot |
| Optional mock confirmation | No card fields, no supplier booking claims, no money collected | Server-owned plan revision + idempotency before enabling |

The offline artifact demonstrates representative ready/loading/error/empty/over-budget/local-save/mock-confirmation states. It does not simulate every future HTTP/auth/job failure. Those are implementation gates, not current features.

## Visual specification

**Field Notes:** Georgia headings and system sans body, a plain wordmark, modest 3px control corners, ruled dividers, destination index numbers and tabular money figures. No external assets. The eye moves from the brief to the dated plan and then the ledger; mobile adds a compact total before the days.

| Token | Light | Dark |
|---|---|---|
| Ground | `#F4F0E6` | `#181E1B` |
| Surface | `#FCFAF4` | `#202923` |
| Ink | `#202B27` | `#EAE6DB` |
| Secondary ink | `#5E665F` | `#ADB7AD` |
| Primary / on primary | `#355C47` / `#FFFFFF` | `#A6C5A0` / `#18231C` |
| Warm semantic accent | `#8C442D` | `#E7B88E` |
| Control outline | `#7C837A` | `#7D8B7F` |
| Decorative line | `#C5C8BC` | `#657066` |

Decorative dividers need not carry control contrast; essential input boundaries use the stronger control token. Use explicit text for budget status. Theme changes native date/select controls through `color-scheme`. Print uses neutral light tokens regardless of active theme. Supporting copy stays readable; all actions target at least 44px height.

At wide widths: 284–300px brief + flexible result area, with a 252–282px ledger inside results. Below 1150px: ledger follows days. At 720px and below: one column with 20px side gutters, form pairs where they fit, compact total above itinerary, full ledger later. Verify date-input min-content behavior in real Windows/mobile browsers before production.

Two unbuilt alternatives:

- **Alpine technical:** `#243B45` + `#F2F5F3`, system sans at two weights; lead with route/transport before the days.
- **City journal:** `#7B3F2B` + `#F5EBDD`, Georgia + system sans; broad single-column itinerary with a compact ledger at the top.

## Implementation order and definition of done

1. **Foundation:** port semantic theme tokens and shared frame to Next.js. Verify system/explicit theme, persistence fallback, keyboard and print.
2. **Current API integration:** extract brief/result/ledger components; use existing API through the rewrite, never embedded catalog arithmetic. Pass all five destinations, date and budget validation, pending/retry, stale response and exact cost display checks.
3. **Grounded data + weather + LLM:** add catalog IDs/provenance and server allowlist validation first; then live forecast states and Gemini orchestration. A rejected invented hotel/price and a provider outage must be tested. Only then show assisted/live labels.
4. **Latency handling:** add durable jobs when actual agents require them. Verify request idempotency, disconnect/resume, cancellation race and worker restart before real progress UI.
5. **Personal notebook:** add Firebase Auth plus server-owned save/list/read; test cross-user access denial and stale snapshot refresh. Enable routes only once integration passes.
6. **Optional confirmation:** add backend mock checkout and immutable digital receipt, duplicate-submit/revision checks, explicit no-payment/no-booking labels. No real gateway is necessary for the FYP scope.

For each milestone, run meaningful API/component tests and then manual keyboard/360px/720px/1440px/light/dark/200%-zoom checks. DOM emulation proves logic and markup only; it cannot prove visual layout. Keep production visual validation as a release gate.

## Simple explanation

Form user ki requirements leta hai. Backend approved data se plan banata hai aur budget calculate karta hai. Frontend woh result saaf tareeqe se dikhata hai. Light/dark sirf rang nahi: inputs, notices aur print bhi readable hone chahiye. Is HTML file mein interactions local demo hain; actual Next.js implementation isi design ko real API response ke saath use karegi.

Suggested commit: `docs: add council-reviewed frontend plan and light-dark design`.
