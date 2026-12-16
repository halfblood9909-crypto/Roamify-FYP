# Frontend plan: eight dedicated module webpages

> Implementation update, 11 November 2026: all eight page routes and shared trip context are now present. See [implemented scope and verification](frontend-eight-pages-implementation.md). Payment confirmation/persistent receipts remain backend-dependent; their pages currently provide review/print/readiness states.

10 November 2026 · Latest user-confirmed page structure · Planning only

This document is the authoritative route/navigation update to `frontend-multipage-plan.md`. The user explicitly wants a dedicated webpage for each of these eight modules: Trip Planner, Accommodation, Transportation, Activities, Weather, Cost, Payments and Invoicing. These are primary module pages, not only sections within an itinerary. Keep the earlier plan's visual system, validation, ownership and backend-readiness requirements where compatible.

## Main pages

| Module / navigation label | Dedicated route | Purpose and content | Main action |
|---|---|---|---|
| Trip Planner | `/planner` | Destination, dates, travellers, whole-group budget, fixed Islamabad origin; preserved draft; truthful generation states | Generate itinerary |
| Accommodation | `/accommodation` | Selected stay and later eligible alternatives; name, area, sourced images/amenities, room capacity, room/night rate, room count, subtotal and availability/source status | View stay; choose approved option when backend supports it |
| Transportation | `/transportation` | Islamabad return route, supported mode, sourced duration if known, per-person fare and group subtotal; later eligible alternatives | Review route; choose supported alternative |
| Activities | `/activities` | Approved attractions/experiences, dated assignments, fees, category and actual weather-substitution reasons when supplied | Review experiences; assign/change after backend support |
| Weather | `/weather` | Supported destination/date selector; daily conditions, min/max temperatures, precipitation chance, missing dates, representative town, source and fetched time | Check forecast; plan for these dates |
| Cost / Budget | `/cost` | Whole-group budget, category ledger, unit × quantity, total, shortfall/remainder, source basis, exclusions and incomplete charges | Review estimate; edit brief or regenerate |
| Payments | `/payments` | Choose/review a saved trip; authoritative summary and total; demo acknowledgement; pending/error/retry states | Confirm demo payment |
| Invoicing | `/invoicing` | Owner's demo receipts, trip/date/amount summaries, empty/error states and links to immutable receipt details | Open or print receipt |

Every route has a meaningful direct-open state. A user should not see a broken page just because they have not generated a trip yet. The actual receipt document has a supporting detail route `/invoicing/[receiptId]`; an invoice list alone is not the receipt itself.

## Supporting pages

- `/`: cinematic Home with destination inspiration and a clear planner CTA.
- `/destinations` and `/destinations/[slug]`: the five supported destinations and individual discovery pages.
- `/trips/[tripId]`: the complete itinerary overview, summarizing all decisions and linking to the eight modules with the same trip selected.
- `/my-trips`: owner-scoped saved trips once auth/persistence is connected.
- `/sign-in`: sign-in when saving, accessing personal receipts or confirming a demo payment.

These supporting routes complement the eight requested module pages. Do not make duplicate accommodation/transport/activity/budget implementations under separate trip routes: reuse module views and pass the selected trip ID. This supersedes the earlier plan's recommendation to make those four modules primarily `/trips/[tripId]/...` subpages. Payments and invoice routes likewise supersede `/checkout/[tripId]` and `/receipts/[receiptId]` as the primary page names.

## Shared navigation and trip context

The application frame exposes all eight modules with a clear active-page indicator. On desktop use a restrained navigation rail for the module workspace; on mobile use a labelled drawer with the same eight links. The discovery homepage retains its compact marketing header. Keep the brand, appearance control and return-to-home link consistent across both frames.

At the top of the workspace show a **Current trip** selector/summary: destination, dates and travellers, plus Open itinerary and Edit brief actions. Navigation may use `?tripId=<server-issued-id>` to preserve context. Never put auth tokens, personal identity or authoritative prices in URL parameters. Clicking between module pages must not issue another Gemini generation request.

Page-to-page behaviour:

1. Plan a trip on `/planner`; a validated result opens the itinerary overview.
2. Accommodation, Transportation, Activities, Weather and Cost open with that trip selected.
3. Review the overall plan, then sign in/save when persistence is available.
4. Payments opens the saved server-owned result and expected revision; server confirmation returns a receipt ID.
5. Invoicing lists the resulting demo receipt and opens its immutable detail document.

The overview remains sufficient to review the whole trip without forcing users through all eight pages.

## Direct-open and readiness states

| Situation | Required behaviour |
|---|---|
| No trip on Accommodation / Transportation / Activities | Show supported destination selection and an invitation to generate/select a trip. Browse actual catalog options only after the relevant public catalog API is available; no invented alternatives. |
| No trip on Cost | Show a useful explanation and Select/Create trip action. No fake cost chart or default total. |
| Weather opened independently | Ask for supported destination/dates and call the forecast-only endpoint once implemented; no Gemini call. |
| Payments opened without a saved plan | Show Choose a saved trip; if signed out, explain sign-in. Do not present an actionable arbitrary amount/payment form. |
| Invoicing before sign-in | Sign-in state with safe return navigation. After sign-in, show only that owner's server receipts. |
| No receipts | Intentional empty state leading to saved-trip review/demo payment. No sample receipt pretending to be a real record. |
| Missing backend capability | Designed unavailable state with the relevant next action; never fake success. |
| Changed/stale trip | Mark the old snapshot stale. Recalculate on the server before confirmation. |
| Expired/unowned ID | Useful not-found/recovery state without leaking another user's data. |

Existing v1 plans have no durable ID. During initial route extraction use a clearly labelled same-session preview context; direct reload without context leads to the planner. It cannot be saved/paid by posting browser-owned totals. Canonical server trip context arrives with backend M4.

## Page-specific art direction

- **Trip Planner:** focused form on a calm background, supporting destination imagery and a compact brief summary.
- **Accommodation:** spacious travel-editorial layout, one selected stay highlighted; real eligible options in comparison rows when available.
- **Transportation:** route-line composition and clear fare/duration hierarchy, avoiding unsupported flight/train tabs.
- **Activities:** image-led experiences with readable day assignments, category tags and provenance.
- **Weather:** atmospheric header, large date/condition typography and a forecast strip; real missing-data states remain visible.
- **Cost:** strong amount typography and a transparent ledger; category graphics support the text instead of replacing it.
- **Payments:** quiet checkout composition with review steps, explicit demo method and authoritative sticky summary on wide screens.
- **Invoicing:** clean document/list design, restrained status labels and print-friendly receipt detail.

Keep Open Horizons forest/cream/lime tokens and system/light/dark themes. Home keeps its hero; functional pages use purposeful headers instead of repeating a full-screen hero. Use whitespace, imagery and typography rather than giving every item an identical box. Ensure keyboard focus, responsive navigation, 200% zoom, reduced motion and readable print output.

## Payment and invoice scope

Payments is included in the frontend plan as requested. Functional checkout starts with a **demo payment**: no real money, no card/wallet/OTP collection and no supplier reservation. Near the action display “No money will be charged; no supplier booking will be made.” A dedicated page is not permission to integrate or transact through a real gateway.

Invoicing lists server-owned demo receipts; details show receipt ID, trip dates, party, selected records, whole-PKR cost lines, timestamp and explicit **DEMO / NO PAYMENT COLLECTED / NO SUPPLIER BOOKING** labels. Do not use the proposal's software-development fees as traveller checkout amounts. Receipt printing works from the immutable snapshot; PDF download appears only once an actual PDF service exists.

## Implementation order

1. **Navigation and route foundation:** shared workspace frame and eight route shells with useful no-trip states; retain the working homepage and planner.
2. **Planner and trip context:** move the existing form/result lifecycle into reusable views; add itinerary overview; retain validation, cancellation and stale-response protection.
3. **Recommendation and Cost pages:** render selected records and server totals. Add alternative selection only with M2/M3 server support.
4. **Weather page:** add the direct forecast endpoint, date/destination validation and provider states. Reuse actual weather components and attribution.
5. **Sign-in and My trips:** connect M4 identity and owner-scoped snapshots; replace temporary preview context with server IDs.
6. **Payments and Invoicing:** connect backend M7 demo confirmation, idempotency and immutable receipt retrieval. Both pages must have real backend-backed success states before being called complete.
7. **Integrated verification:** all module links, back/forward, reload/deep links, five destinations, real Gemini/weather, exact totals, ownership, duplicate confirmation, mobile/themes/print and error states.

No new implementation is authorized by this document itself; the user's current request is to finalize the frontend plan first. The separate report has not been identified. The eight-page requirement is now explicit from the user and does not rely on assuming what that unseen report contains.

Simple explanation: har module ki apni webpage hogi. Selected trip sab pages par same rahega. Hotel, transport, activities aur cost review karke user demo payment karega; uski receipt Invoicing page par milegi. Sab pages ek connected website ka hissa honge.
