# Roamify multi-page frontend plan

> **Latest route update:** The user has explicitly requested dedicated pages for each of the eight modules. [Eight-module frontend plan](frontend-module-pages-plan.md) supersedes this document's module route/navigation choices, including standalone `/accommodation`, `/transportation`, `/activities`, `/cost`, `/payments` and `/invoicing`. Other visual/state principles remain applicable.

10 November 2026 · Plan first; no application routes implemented by this document

## 1. Direction and source boundary

Roamify will become a coherent travel website with **14 main page templates**, including dedicated Weather, Payment and Receipt pages. Destination and trip templates serve different IDs; five destinations do not mean five copies of the same code. Every page has a specific purpose, and a shared trip context connects them.

Source finding: the 14-page proposal names functional modules, not an explicit page list. The supplied FYP context explicitly lists Home/Planner, Results and optional mock Checkout/Receipt. The user's latest instruction adds dedicated weather/payment pages and asks for an expanded, attractive multi-page experience. The audit is in [frontend-source-review.md](frontend-source-review.md). A separate report is still awaiting identification, so this plan must not be described as a complete review of that report.

This plan replaces the previous single-page frontend composition and route recommendation. Keep the Open Horizons visual direction: cinematic travel hero, generous spacing, editorial type, forest/cream/lime palette, system/light/dark appearance. Preserve working FastAPI, live Gemini 3.5 Flash Lite and Open-Meteo integration. Backend M1 is implemented; new persistence, catalog-choice, auth and checkout APIs are dependencies, not existing capabilities.

## 2. Sitemap: 14 page templates

| # | Page | Canonical route | Main task | Basis |
|---|---|---|---|---|
| 1 | Home | `/` | Understand Roamify and begin a trip | Existing product, proposal web interface |
| 2 | Explore destinations | `/destinations` | Compare the five supported places | Five-destination scope; recommended browsing page |
| 3 | Destination detail | `/destinations/[slug]` | Discover a place, then plan there | Recommendation supporting destination-aware planning |
| 4 | Trip planner | `/planner` | Enter destination, dates, travellers and group budget | Explicit planner module/context |
| 5 | Trip overview / itinerary | `/trips/[tripId]` | Review the whole dated plan | Explicit itinerary/results requirement |
| 6 | Weather | `/weather` | Check destination/date forecasts independently or for a trip | Weather module + current user request |
| 7 | Stay options | `/trips/[tripId]/stays` | Inspect selected accommodation and eligible alternatives | Accommodation module |
| 8 | Transport options | `/trips/[tripId]/transport` | Inspect return route and supported alternatives | Transportation module |
| 9 | Activities | `/trips/[tripId]/activities` | Review approved experiences and dated suitability | Activity/weather modules |
| 10 | Budget | `/trips/[tripId]/budget` | Understand whole-group costs and exclusions | Cost estimation module |
| 11 | My trips | `/my-trips` | Reopen and manage saved plans | Existing backend plan; recommended usability feature |
| 12 | Payment / checkout | `/checkout/[tripId]` | Review a saved plan and complete demo confirmation | Optional proposal payment + current user request |
| 13 | Receipt | `/receipts/[receiptId]` | View/print a persistent demo receipt | Optional invoicing/context |
| 14 | Sign in | `/sign-in` | Sign in when saving or confirming | Persistence/ownership prerequisite |

No extra standalone About, Contact, Blog or Admin pages in the core implementation. Explain the project/how it works in a focused home section and footer. These can be added later if an actual report requirement calls for them. This keeps the site purposeful rather than increasing page count with filler.

## 3. Navigation and user journey

Main navigation: **Home · Destinations · Weather · My trips**, with a prominent **Plan a trip** action. Sign-in/account and appearance controls sit at the right. On small screens, use a labelled menu with the same links; retain the primary planner action without crowding the header.

Inside a trip, show its destination/dates and a secondary navigation: **Overview · Stays · Transport · Activities · Budget**, plus **View trip weather** linking to the Weather page with that trip's context. Overview always summarizes every major decision; detail routes are optional deeper views. Checkout is a review action after saving, not a top-level navigation item without a trip.

```mermaid
flowchart TD
    Home[Home] --> Explore[Destinations]
    Explore --> Place[Destination detail]
    Home --> Planner[Trip planner]
    Place --> Planner
    Weather[Weather] --> Planner
    Planner --> Overview[Trip overview]
    Overview --> Stays[Stay options]
    Overview --> Transport[Transport options]
    Overview --> Activities[Activities]
    Overview --> Budget[Budget]
    Overview --> Weather
    Overview --> Save[Sign in and save]
    Save --> Trips[My trips]
    Trips --> Overview
    Trips --> Checkout[Payment / demo checkout]
    Checkout --> Receipt[Demo receipt]
```

Planning remains guest-friendly. Sign-in is requested when a user saves or confirms a plan, with their brief/result retained and a safe return path. Do not force users to visit every trip subpage or sign in merely to inspect weather.

## 4. Page designs and behaviour

### 1 — Home: travel inspiration

Retain a strong panoramic hero, oversized editorial heading and clear Plan a trip CTA. Add a compact destination/date entry point that opens the dedicated planner with those draft values. The homepage is no longer a long container for form, results, forecast and ledger.

Below the hero: a curated destination composition, three-step explanation and a final planning CTA. Use open image/text sections with alternating rhythm, not a grid of identical bordered cards. Any destination image must be accurately sourced or identified as generated visual concept. No fake reviews, booking counts or invented provider logos.

### 2 — Destinations: editorial discovery

Display five visually distinct destination entries with large imagery, region, a short descriptive summary and Explore/Plan actions. A simple mountain/city filter may group approved destination metadata; avoid search widgets that imply nationwide coverage. Keep the supported scope visible.

Use one featured image composition plus a responsive two-column gallery. No fabricated popularity scores, hotel counts or cheapest-price headlines. Future price summaries require an actual reviewed catalog query and observation date.

### 3 — Destination detail: one place, one story

Use a place-specific hero, concise introduction, sourced highlights, representative-location information and a persistent Plan [destination] CTA. Sections can preview the accommodation/activities available in the catalog, plus a link to that destination's weather.

Show factual travel/season guidance only when sourced. Do not infer road access, opening hours or a best travel month from an image or forecast. Only display prices from current API data. A route slug maps to one of the five supported IDs; unknown slugs render a useful 404 with a destination link.

### 4 — Planner: focused input

Use a calm form layout with a supporting destination image/sidebar rather than another full-screen hero. Keep the existing fields and limits: destination, departure, return, people and total PKR group budget. Show Islamabad as the current fixed origin.

Start with one well-grouped form, not a multi-step wizard for five fields. Optional preferences can follow only when the backend supports them. Show a concise brief summary, date/night count and integer input hints. Preserve linked errors, retry, slow-state message, cancellation and late-response protection from the current implementation.

Generate opens the itinerary route only after a validated response. An actual job stage display can replace the generic pending state after backend M5. No timer-driven agent progress or invented percentages.

### 5 — Trip overview: the complete plan

Top: destination, dates, travellers, generation method, sample/curated provenance and whole-group estimate. Main column: the dated timeline. Supporting column: selected stay/return route, compact weather, budget status and assumptions.

Use an open timeline with large day numbers, readable notes and subtle separators. Deeper-view links open the relevant stay/transport/activity/budget/weather page. Editing the brief marks the current result stale until regeneration. Save and demo checkout remain visibly state-dependent. Printing produces a complete itinerary including source/fetch information and exclusions.

Do not label the trip booked. The AI-assisted label describes arrangement only; it never changes sample inventory into live availability.

### 6 — Weather: a real standalone page

Place a destination/date selector above an atmospheric, readable forecast layout. For a trip link, prefill and lock the initial query to that snapshot's destination/dates until the user explicitly changes it. Distinguish **weather saved with the itinerary** from a newly fetched forecast; updating weather does not silently regenerate the trip or change its costs.

Content: representative town label, date range, daily condition, min/max °C, precipitation chance, provider, fetched-at time in Pakistan and dates without forecasts. Use a horizontal day strip on larger screens and stacked daily rows on mobile. A min/max chart is optional and must use only actual forecast points, with a text alternative and gaps for missing dates. Do not fill missing values or show an hourly view without hourly data.

Handle available, partial, unavailable and beyond-forecast-range states. An empty page prompts for a supported destination/dates; it does not fabricate default weather. Open-Meteo attribution remains visible. Weather cannot certify road safety or attraction availability. A Plan this destination action carries the selected destination/dates into the planner.

### 7 — Stays: decision-focused accommodation

Start with the selected stay: name, area if sourced, room capacity, party-to-room calculation, nights, per-room/night estimate, subtotal, source date and availability status. Later show eligible alternatives in open comparison rows with image/amenity details where supplied.

Current backend has one sample stay per destination. Display that selected record honestly in the first implementation; do not create fake alternatives, ratings or room photographs. Once M2/M3 support alternatives, changing a stay sends its approved ID to the server for a new validated revision and recalculation. Keep the old selection visible if updating fails.

### 8 — Transport: clear route and fare basis

Show a route line from Islamabad to the destination, return basis, party count, per-person estimate and group subtotal. Clearly distinguish catalog information from confirmed seats/schedules. Compare bus/train/flight only when the backend actually returns eligible records for those modes.

Current version supports the sample return bus route. No airline logos, flight times, departures or train tabs pretending to work. Future route changes produce server-recalculated plan revisions, not local price edits.

### 9 — Activities: experiences with dated context

Use experience imagery where valid, category tags, per-person fee and dated assignment. Group selected activities by day; expose the approved alternative list once supported. Show weather substitution reasons only when returned by backend policy, not inferred by frontend conditions.

Unknown operating hours and transport durations stay unknown. If a future v2 plan contains unscheduled free time, label it clearly and do not present it as a sourced attraction. Add/remove/swap actions wait for backend mutation support and exact cost recalculation.

### 10 — Budget: transparent whole-group costs

Lead with total, budget remaining/shortfall and party/room/night quantities. Show accommodation, return transport, activities and meals as readable ledger rows. Each expanded line includes unit price × quantity, provenance or pricing-policy basis and exclusions.

A proportional category graphic can aid scanning, but the text ledger remains authoritative and accessible. Totals come from the server. Clearly identify sample estimates, unknown mandatory charges, local-transfer exclusions and optional travel buffer. A low budget offers Edit brief or server-validated alternatives; no guaranteed savings button.

### 11 — My trips: a personal travel notebook

For signed-in users, show saved destination/date summaries, whole-group cost, saved time, data/generation status and Open plan action. Cursor pagination follows the backend. Empty state leads to the planner; failures offer retry without deleting known plans.

Before auth/persistence is connected, render a clear sign-in/unavailable state. Browser-local sample storage must not be described as a cloud-saved itinerary. Anonymous/expired ownership and inaccessible IDs need explicit recovery. Delete requires a clear confirmation and follows backend retention semantics.

### 12 — Payment: polished FYP demo checkout

This is a required page in the revised frontend scope because the user explicitly requested it, even though payments were optional in the original proposal. The first functional version uses the existing agreed **mock payment** direction. Real gateways remain a separate integration.

Layout: ordered review steps **Review → Demo payment → Receipt**; trip and traveller-count summary; itemized server price; exclusions and budget status; an explicit demo acknowledgement; and a primary **Confirm demo payment** action. Show the normal visual hierarchy of a checkout, with a compact sticky summary on wide screens and inline summary on mobile. Always display **No money will be charged; no supplier booking will be made** near the action.

Use a single honest Demo payment method initially. JazzCash/Easypaisa/card options can appear only as clearly unavailable future methods if necessary for a specification comparison; do not collect real card, wallet, OTP or banking details. Do not copy agency-development fees from proposal pages 8–10 into traveller prices.

Server prerequisites: authenticated owner, saved result ID/revision, complete estimate, permitted budget state and idempotency key. The frontend cannot post its own total as authority. Protect against duplicate click/retry; interrupted confirmation must retrieve the same receipt. No success screen before the server returns a durable receipt ID.

The route may have a designed unavailable state before the receipt backend is implemented, but that state is not a completed payment feature. Include backend M7 in the coordinated delivery when implementing functional demo checkout.

### 13 — Receipt: a persistent confirmation document

Use a clean, print-friendly document design: DEMO status, receipt ID, generation/confirmation time, destination/dates, party, selected catalog records, whole-PKR lines and total. Display **NO PAYMENT COLLECTED / NO SUPPLIER BOOKING** prominently.

Data comes from the immutable owner-scoped server receipt. Reopening/reloading the URL must retrieve it. Print/download follows the actual artifact supported by the backend: initially browser print; PDF download only when a PDF exists. Returning to a plan or My trips never alters the receipt snapshot.

### 14 — Sign in: minimal interruption

Provide only the Firebase sign-in methods actually configured, retain the destination route and explain why sign-in is needed for saved plans/demo receipts. Guest planning remains available. On successful sign-in, return to the intended safe local route with the brief/result preserved according to ownership rules.

Do not simulate a successful account or store passwords in application state beyond the normal supported auth flow. Reuse the same themes, form validation and keyboard patterns as the planner.

## 5. Visual system: shared brand, different page compositions

Keep a consistent wordmark, spacing scale, button vocabulary and semantic tokens. Use the existing forest/cream/lime palette and light/dark/system themes. Large editorial headings belong on discovery pages; dense form/checkout text needs readable sans-serif body sizes and restrained heading levels. Existing system fonts can remain until actual font assets are chosen.

| Page family | Composition | Visual emphasis |
|---|---|---|
| Home / destinations / place detail | Broad imagery, asymmetry and open editorial sections | Travel feeling and discovery |
| Planner / sign in | Focused content width, grouped fields, short supporting copy | Clear input and error recovery |
| Overview / stays / transport / activities | Shared trip navigation, timeline or comparison rows, contextual summary | Connected decisions |
| Weather | Large condition/date typography, daily forecast strip, subtle atmospheric background | Actual forecast data and uncertainty |
| Budget / payment / receipt | Typographic ledger, strong amount hierarchy, restrained surfaces | Trust, quantities and confirmation |
| My trips | Spacious notebook/list composition and practical empty state | Saved history and return visits |

Avoid identical box grids and a giant hero on every route. Use surfaces when grouping is meaningful: planner form, selected option or checkout summary. Use borders, whitespace and typography for the remaining structure. Motion is limited to gentle transitions/loading, respects reduced-motion preferences and never delays basic actions. Do not add decorative charts or 3D that make the planner harder to use.

Use normal responsive document flow, not fixed desktop widths. At small widths: one column, horizontal trip navigation with visible active tab, no hidden essential prices, and sticky actions that do not cover content. At 200% zoom, forms, tables and checkout must remain usable. Support keyboard navigation, visible focus, labelled controls, heading focus after navigation and meaningful status announcements. Theme and print need verification on every route family.

## 6. Shared state, URLs and data ownership

- URL parameters hold safe navigation context such as destination/date defaults or a server plan ID; do not put keys, auth tokens or user identity in URLs.
- Planner draft persists across internal navigation through a shared client context with guarded session storage. It is a convenience, never the authority for saved results or receipts.
- Once a plan has a server ID, all trip subpages read one server-owned snapshot/revision. Use a shared trip layout/query layer; do not regenerate through Gemini when a user clicks Weather or Budget.
- Keep navigation status and edits explicit: current, stale, updating, failed. Returning from a subpage must not reset the brief, trigger duplicate AI calls or overwrite newer output with a late response.
- Existing guest v1 results have no persistent ID. Initial route extraction can use the static `/trips/preview` route with same-session validated result state. A direct open without state explains that the preview is unavailable and links to the planner. Do not invent a permanent trip ID or promise cross-device access.
- `/trips/preview` uses the same trip page templates during migration. It is a temporary route alias, not a fifteenth product page. Once M4 result IDs exist, canonical server routes replace the preview alias.
- Saving or demo confirmation is disabled for an untrusted local preview until a server-owned snapshot/identity exists. Do not send a browser-edited result body to save/checkout.
- On reload, retrieve real server records where available. Missing/expired/unowned records render useful not-found/recovery content; do not fall back to another user's plan or a random demo.

## 7. API readiness and backend coordination

| Page need | Working now | Additional backend contract before full feature |
|---|---|---|
| Planner and overview | `GET /api/destinations`, `POST /api/plan` with typed v1 output | M4 server result IDs for canonical deep links |
| Destination browser/detail | Names, regions, taglines and sample catalog records | Reviewed public descriptive/asset fields; safe destination-detail query if needed |
| Standalone Weather | Forecast service and `forecast` inside a generated plan | Add read-only `GET /api/weather?destination=...&start_date=...&end_date=...`, using the existing provider with strict validation and cache; proposed, not currently implemented |
| Selected stay/transport/activity pages | Selected records from current plan | M2/M3 eligible alternatives; a v2 server mutation/regeneration contract before enabling swaps |
| Budget | Existing server costs, room counts and totals | v2 typed cost lines/completeness when available |
| My trips / sign in | Not connected | M4 Firebase identity and owner-scoped save/list/read/delete |
| Generation resume | Generic synchronous pending/cancel exists | M5 durable job stages and polling |
| Payment / receipt | Not connected | M7 owner/revision/idempotency-based mock checkout and immutable receipt retrieval |

The standalone weather endpoint should call the weather provider directly, not Gemini or full trip generation. It must use only approved destination coordinates, bounded dates and safe provider states. The current API remains functional while that endpoint and route layers are added. Coordinate v2 migration with `backend-plan.md`; never silently switch existing rupee values to paisa or rename existing request fields.

Alternative-selection API details are a backend design task before implementation: approved IDs, expected revision and server recomputation are mandatory, while exact endpoint names should be finalized with the backend schema. No frontend-only mutation can pretend to have updated an authoritative plan.

## 8. Suggested Next.js structure

```text
Frontend/app/
  layout.js                         # Shared theme, frame and state providers
  (discovery)/page.js                # Home
  (discovery)/destinations/page.js
  (discovery)/destinations/[slug]/page.js
  planner/page.js
  weather/page.js
  trips/[tripId]/layout.js           # Shared trip context and subnavigation
  trips/[tripId]/page.js
  trips/[tripId]/stays/page.js
  trips/[tripId]/transport/page.js
  trips/[tripId]/activities/page.js
  trips/[tripId]/budget/page.js
  trips/preview/...                 # Temporary v1 alias; reuse templates
  my-trips/page.js
  checkout/[tripId]/page.js
  receipts/[receiptId]/page.js
  sign-in/page.js
  loading.js / not-found.js / error.js
Frontend/components/
  shared/                           # Header, footer, appearance, notices
  discovery/                        # Hero, destination compositions
  planner/                          # Existing form and request lifecycle
  trip/                             # Timeline, navigation, selected records
  weather/                          # Query form, day strip, missing states
  budget/                           # Whole-group ledger
  checkout/                         # Review, demo acknowledgement, receipt
Frontend/lib/
  api.mjs / plan-adapter.mjs         # Preserve and extend validated adapters
  trip.mjs / theme.mjs
  draft-context / trip-query        # Implement with state ownership above
```

Route groups do not appear in URLs. Loading, not-found and error files are framework states, not extra product pages. Use shared views to avoid maintaining a separate implementation of the itinerary for overview, preview, print and receipts. Receipts display an immutable receipt view model, not the latest mutable trip state.

## 9. Delivery sequence

| Phase | Work | Exit gate |
|---|---|---|
| F1 — route and design foundation | Shared header/footer/themes; Home, Destinations, Destination detail, dedicated Planner; reuse existing visuals and data | Navigation/back/forward works; form defaults/draft retained; no broken current generation |
| F2 — trip pages | Overview, Stays, Transport, Activities and Budget over one validated v1 preview; clear unavailable-alternative states | All five destinations, no duplicate AI calls, stale/error/print behaviour and direct-link recovery |
| F3 — standalone weather | Weather route plus direct backend weather endpoint/cache | Full/partial/out-of-range/unavailable data and source time verified; no Gemini call for forecast-only action |
| F4 — real identity and saved routes | Sign in, My trips, server trip IDs after backend M4 | User ownership tested; reload/deep links work; no fake saved success |
| F5 — functional demo payment | Dedicated Payment and Receipt pages with backend M7; coordinated after M4/M5 | Real server demo receipt, idempotency, revision/expiry/owner checks and clear no-payment labels |
| F6 — integration and polish | Accessibility, responsive/theme/print passes, route loading/404/error handling, report screenshots | Complete explorer → planner → overview → weather → save → demo payment → receipt journey |

Design the Payment/Receipt and Sign-in/My-trips screens during F1 so the full site has a coherent visual specification. Connect their successful actions only at the readiness phases above. Page shells/unavailable states alone do not count as completion of those features. Do not claim the whole multi-page site is finished after route scaffolding.

## 10. Acceptance checklist

- Every proposed main page has a distinct route, clear purpose, active navigation and an intentional layout.
- Home has a strong hero; functional pages have task-appropriate layouts, not duplicated landing sections.
- Weather and Payment are genuine dedicated pages, with correctly handled readiness and data states.
- A trip is reviewable from Overview without visiting every detail route.
- Drafts and selected trip identity survive internal navigation; deep links/reloads behave honestly.
- All five destination flows retain correct dates, group/room counts, units and server totals.
- Forecast-only actions do not trigger AI generation; missing weather is never rendered as zero/sunshine.
- Sample versus curated data, AI versus deterministic arrangement, and availability status stay distinct.
- Save/demo confirmation is successful only after the server returns persistent owner-scoped IDs.
- A receipt is explicitly a demo, immutable and retrievable; no real payment details are collected.
- Keyboard, 360/768/1440px layouts, 200% zoom, light/dark/system and print are checked across page families.
- Existing automated frontend/backend tests remain green; add route/state/ownership/checkout tests when the relevant behaviour is implemented.
- Reconcile this plan with the separate report once it is located; record any additions explicitly.

Simple explanation: homepage travel ki feel degi; planner sirf requirements lega; itinerary poora plan dikhayegi; weather, stay, transport, activities aur budget ki apni detail pages hongi. My trips saved history dikhayega. Payment page demo confirmation karegi aur receipt alag page par milegi. Har page ek hi trip data se connected rahega.
