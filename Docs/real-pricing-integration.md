# Real pricing evidence — 13 November 2026

## Delivered and remaining

Cost now has an authenticated real-price evidence checker. This is a partial pricing increment, not completion of verified full-trip costing. The existing generated itinerary still uses clearly labelled fictional demo inventory. Login, saved plans, Gemini and weather retain their existing contracts.

Added 15 dated Booking.com hotel search snapshots (three hotels in each of Hunza, Skardu, Murree, Swat and Lahore), two official activity tariffs, and server-calculated activity quantities. Hotel snapshots cover 16–18 November 2026, two adults and one room, in PKR, reviewed 13 November. They are research snapshots, not a runtime hotel-search integration, guaranteed availability or reservations.

The provider display amounts do not establish all mandatory charges. Each hotel therefore has an unknown complete price, even when dates, adults and explicitly entered room quantity match. Original amounts are preserved in integer paise; a displayed group total is never divided into a nightly rate, multiplied for another party or rounded into the demo planner. Source links and limitations appear beside each amount.

## Official activity evidence

- [Shahi Hammam](https://walledcitylahore.gop.pk/product/shahi-hammam/): published domestic PKR 50, student PKR 20, foreign visitor PKR 400 per person. Ticket eligibility is explicit; future-date applicability, guide and transfers are not confirmed.
- [Malam Jabba resort entry](https://malamjabbaskiresort.com/product/entry/): published PKR 2,100 per person, valid on purchase day. This is not a chairlift/zipline package or a verified future-date ticket. Category eligibility must be confirmed.

Unknown admission prices remain unknown, not free. The user explicitly chooses a category for all travellers; mixed-category groups require separate confirmation. No identity documents are collected.

## Contracts and boundaries

GET `/api/v2/pricing/references?destination=Lahore` supplies matching reviewed IDs. POST `/api/v2/pricing/estimate` accepts the validated trip, optional rooms and real listing IDs, explicit visitor category and dated visits. Both require a verified Firebase bearer token and return no-store responses. Client prices, totals and ownership fields are rejected.

The response separates `published_activity_subtotal` from `total`. Every current response has `status: incomplete`, `total: null` and `within_budget: null`. Exact-scope reviewed hotel/transport quotes, when genuinely available, appear separately in `verified_component_subtotal_minor`; `hotel_transport_complete` requires both components. This is not a full trip total. Missing hotel charges, both transport legs, admission coverage, meals and local transfers are listed. No demo allowance fills these gaps. Partial checks do not modify results, saved plans, receipts or checkout amounts.

Data: `Data/pricing/published-rates.json` and `provider-hotel-snapshots.json`. `published-rates.json` retains an empty legacy `verified_quotes` field. The new reviewed registry is `Data/pricing/verified-quotes.json`, currently empty. Operator-only validated import is now implemented; no actual complete supplier quote was imported.

## Remaining real-price work

Obtain complete dated hotel offers with mandatory taxes, fees, occupancy and room type; independently confirmed outbound and inbound transport fares with route/class/date/eligibility; and applicable activity admission/inclusions. Published starting prices, ambiguous ride ranges and unverified third-party fares are excluded. Complete planning also needs known meal/local-transfer scope. Validated quote ingestion, expiry and exact scope matching are now implemented as described below. Actual complete evidence is still needed before full real-price ranking, whole-trip totals, budget decisions or saving verified totals can be enabled. The current partial checker must not be represented as that completed system.

## Verification

- Backend: 101 tests, 100 passed, one catalog integration skipped; account, saved-plan, queue, assistant and receipt suites included.
- Frontend: all 25 tests passed; production build passed.
- Headless browser: sign in, reopen saved trip, real hotel/transport/activity selection, explicit visitor category/room quantity, PKR 11,512.80 hotel display reference, PKR 100 published activity subtotal, unknown full total, unchanged saved plan and 390px layout all passed. No Windows screen capture was used.
- All eight module routes and standalone weather passed after restart.
- Browser-generated Lahore plan used labelled fallback with available weather. A separate live Hunza request succeeded with Gemini assisted generation (`gemini-3.5-flash-lite`) and available weather. This distinction is preserved in the evidence files.

Evidence: `real-pricing-browser.json`, `real-pricing-provider-check.json`, `design/real-pricing-check.png`, `design/real-pricing-mobile.png`. Current API schema: `api/openapi-v1.json`. Browser reproduction: `node scripts/verify_real_pricing.mjs` with the local emulators and website running. Its dated fixture is intentionally scoped to the stored snapshot; update research and fixture together after these dates.

## Follow-up: charge reconciliation and independent fare evidence

Implemented `Backend/schemas/supplier_quote.py`, `Backend/supplier_quotes.py` and operator-only `scripts/import_supplier_quotes.py`. A complete hotel quote must specify exact dates, adult-only eligibility, room type/quantity and mandatory charge treatment. A transport quote requires two independently evidenced dated legs with exact route, service class and passenger count. Display amounts already include charges marked included; only additional charges are added. All group amounts stay in integer PKR paise. No quote is multiplied to fit another party.

Quotes need a manually reviewed public source, evidence file/hash, observation timestamp and expiry no later than 24 hours after observation (or earlier supplier expiry). Altered/missing evidence fails closed. A valid checksum establishes content consistency, not factual authenticity: the operator must compare original supplier terms and prices before using `--reviewed`. Synthetic/example sources are rejected by the importer. The previous registry is preserved before atomic replacement. See `Data/pricing/evidence/README.md` and `Docs/api/supplier-quote.schema.json`. There is no public price-import endpoint.

The Cost page now shows actual current complete-quote counts, explicit adult eligibility, transport origin, charge breakdowns and distinct outward/return prices when a complete quote exists. Real research currently has zero complete quotes. Synthetic amounts were used only in isolated automated tests, never added to live inventory.

### Newly observed official fare listings

Public NATCO dated searches returned these independent fare listings (PKR):

| Route | Date | Class displayed | Fare displayed |
|---|---|---|---:|
| Rawalpindi → Hunza | 16 Nov 2026 | Hino Natco | 4,000 |
| Hunza → Rawalpindi | 18 Nov 2026 | Hino Natco | 5,350 |
| Rawalpindi → Skardu | 16 Nov 2026 | Youtong Natco | 5,000 |
| Skardu → Rawalpindi | 18 Nov 2026 | Youtong Natco | 6,500 |

Source: [NATCO public search](https://natco.gov.pk/). Sanitized original text and separate search parameters are retained in `Docs/natco-dated-searches.json` and four `Data/pricing/evidence/natco-*.txt` files. Session cookies, search tokens and guest details are not stored. `transport-fare-snapshots.json` retains the amounts, dates, route and evidence hashes. These replace no unknown group amount: complete charges, precise passenger eligibility and group availability were not supplied. The UI does not multiply the fare or add an Islamabad feeder assumption. The foreign-traveller restriction is displayed. Overnight arrival/check-in feasibility is still unconfirmed.

Booking.com detailed property checks for three Lahore hotels and three Hunza hotels explicitly could not provide the exact room type, mandatory taxes/service charges or all-in dated total. Their search display amounts remain reference-only. Repeated Daewoo public search attempts did not yield a dated fare in this session; indicative third-party fares were excluded. Earlier NATCO browser searches timed out; the subsequent official HTTP form search succeeded and supplied the fare evidence above. No reservation, seat hold, payment or supplier message was made.

### Follow-up verification

- Full regression run before the final importer guard: 109 backend tests, 108 passed, one skipped. Final targeted quote/pricing run including that guard: all 15 passed.
- Frontend: 26 passed; production build passed. Synthetic quote tests cover included/additional tax display, independent return pricing and clearing a stale price check after eligibility changes, and removing expired supplier quotes from the screen.
- Headless browser: authenticated Lahore pricing/saved-trip flow plus saved Hunza trip, Rawalpindi origin, separate 4,000/5,350 fare listings, unknown group total, unchanged saved results and 390px no-overflow checks passed. Screenshots include `design/real-fares-mobile.png`. No Windows capture was used.
- After restart, all eight routes and standalone weather passed. A separate live Hunza generation succeeded with Gemini assisted status and available weather. The browser-generated Lahore result used correctly labelled fallback, not an invented AI success.

**Still incomplete:** no complete hotel or return-transport group quote is currently verified; full real-trip costing cannot honestly be enabled from these sources. Next external prerequisite is supplier/API access that exposes final mandatory charges and both-leg group fares, or redacted complete written supplier quotes. Existing demo planning, accounts, saved trips, jobs and provider integrations continue working.
