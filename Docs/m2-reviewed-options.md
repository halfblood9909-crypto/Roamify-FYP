# M2 reviewed references and multiple planning options

11 November 2026 · Local implementation and verification

## Delivered scope

All five destinations now expose two priced demo stays and two priced demo return-bus options. The original option IDs/prices remain intact; five family-lodge and five executive-bus sample records were added. These additions are explicitly fictional, not supplier prices.

The catalog also contains ten reviewed hotel/room references and ten reviewed transport references, with original public source URLs, review date, price basis, unknown values and limitations. Ten hotel/room references cover nine properties: Lahore's two entries are room categories at the same Nishat property. They do not represent ten independent hotels.

Data: `Data/curated/reviewed-options.json` retains the review batch; the same reviewed records are embedded in the validated active `Data/destinations.json` catalog. All references remain availability-unverified and quote-only. The schema fixes their `planning_eligible` flag to false. Their prices never enter a trip cost as a room-night/per-person-return fare when the underlying basis is unknown or different. No one-way price is doubled or relabelled as a return fare; no USD amount is converted to PKR without an exchange-rate contract.

## Reviewed source register

Sources were read on 11 November 2026. Values describe published references, not current availability or supplier confirmation. This is a small first reviewed batch; the original 10–15 records per destination remains a collection goal, not a completed inventory claim.

| Destination | Hotel/room evidence | Transport evidence |
|---|---|---|
| Hunza | [Eagle's Nest](https://eaglesnesthotels.com/rooms/): Standard Garden room starts at PKR 14,000, two guests. [Horizon](https://horizonhunza.com/rooms-suites/): Twin room advertises PKR 21,500/night; conflicting occupancy labels mean capacity stays unknown. | [JinWheels](https://jinwheels.com/northern-areas-tours-by-car/): economy/sedan one-way vehicle references PKR 25,520/38,790; return quotes missing. |
| Skardu | [Hotel FiveStar](https://hotel5starandrestaurant.com/rooms/): Twin 306 PKR 6,000/night, occupancy unconfirmed. [Qayam](https://qayamhospitality.com/qayam-skardu/): two-person Deluxe seasonal quote PKR 16,000 for Jan–Apr/Oct–Dec; billing period requires confirmation. | [JinWheels](https://jinwheels.com/northern-areas-tours-by-car/): economy/sedan one-way vehicle references PKR 28,420/43,120. |
| Murree | [Shangrila](https://shangrila.pk/murre/): Deluxe from PKR 14,000/night, two adults. [Queenstown](https://queenstown.pk/rooms): indexed rooms page shows PKR 10,000/day; rendered-page/occupancy confirmation remains needed. | [Rent a Car Islamabad](https://rentacarisb.pk/cars/): sedan one-way reference PKR 12,000. [RentKA](https://www.rentka.co/one-way-drop): destination/service reference, quote required. |
| Swat | [Ramada Inn Kalam](https://ramadainnswat.com/rooms-2/): Deluxe PKR 8,000/day, occupancy unknown; template inconsistency explicitly noted. [Swat Hotel](https://www.swathotels.com/room): Deluxe category, no accepted public price. | [JinWheels](https://jinwheels.com/northern-areas-tours-by-car/): Mingora economy/sedan one-way references PKR 12,570/19,360; not a Kalam transfer quote. |
| Lahore | [Nishat Johar Town](https://nishathotels.com/room-listing/johar-town/): two-guest Deluxe Twin/Executive King, USD listings; PKR amounts remain null. | [Rent a Car Islamabad](https://rentacarisb.pk/cars/): sedan one-way reference PKR 13,000. [RentKA](https://www.rentka.co/one-way-drop): destination/service reference, quote required. |

Taxes, required extras, specific trip dates and availability remain unconfirmed. A public page review does not establish a booking relationship or independently verify the supplier's claims. Generated travel images remain destination concepts, not hotel photographs.

## Backend behaviour

- Additive destination fields: `stay_options`, `transport_options`, `reviewed_stays`, `reviewed_transport`. Original `hotel`/`transport` fields and existing v1 paths remain available.
- Catalog APIs include all options and accept a source-type filter. Pagination cursors bind source filter, destination, record type and catalog revision.
- Optional `stay_id` / `transport_id` in the trip request allow the user to choose a priced demo option. Unknown, cross-destination and quote-only IDs return field-specific 422 before Gemini/weather calls. Browser prices are never accepted.
- Gemini receives only approved planning records and matching ID enums. Review-only references are excluded from prompts. Validation now uses the provided pinned destination snapshot instead of re-reading active catalog data during the model response check.
- Explicit preferences restrict the model's allowed choices. Server resolution and final result validation reject a response that ignores them. Fallback respects the same requested choices; room capacity and all group subtotals are recalculated on the server.
- Historical revision hashes remain compatible: optional new schema defaults are not inserted into old stored bundles during normalization. The original catalog hash remains `313e65a7f27d36b3` when its historical content is read.
- Activity category/suitability fields are supported but remain explicitly unreviewed. Weather adaptation/ranking are M3 work, not silently inferred from this source review.

## Frontend behaviour

Accommodation and Transportation show multiple options, source-type filters, original units, evidence links and quote limitations. Only priced demo options offer a planning action. Choosing one opens the planner with its preference selected. Preferences survive same-tab reload, clear when destination changes, participate in stale-result detection and are included in the request.

Planner preference dropdowns allow clearing/changing selections. Room-capacity explanations use the selected record rather than a hard-coded two-person assumption. Response validation rejects an itinerary that ignores requested preferences. Existing Gemini/weather UI, cancellation, field errors, session preview and all eight routes remain connected.

## Verification

- Combined backend suite: 48 cases, 47 passed and the explicit emulator case skipped in ordinary mode. The emulator integration case passed separately with the expanded bundle.
- All 19 frontend tests passed, including reviewed-card source/quote status, preference requests/session reload/destination reset, unsafe source-link rejection and unpriced-option rejection.
- Production build passed for homepage and all eight module routes. All eight HTTP routes and independent live weather checks passed through the existing frontend proxy.
- Actual browser selection of the family lodge and executive return bus produced one three-person room and a server total of PKR 78,500 for a two-night Hunza example. Browser weather was available; provider timeout was truthfully labelled as fallback.
- A separate bounded live Gemini diagnostic returned assisted generation in 5.9 seconds. Optional provider latency still varies; no automatic model change or invented success state was introduced.
- Browser source-card screenshot: `design/m2-reviewed-hotels.png`. Further live/browser verification is recorded below as it completes.

Final verification after the capacity/response-guard fixes: all 19 frontend tests and the production build passed. A fresh actual browser submission returned **AI-assisted arrangement**, available weather, the requested family lodge/executive bus, one three-person room and PKR 78,500 total. The selected-capacity explanation now reads three people. All eight route/standalone-weather checks passed after the final restart. Mobile Accommodation and Transportation checks at a 390px viewport had no document overflow or broken loaded images. Transport proof: `design/m2-reviewed-transport.png`. Both app servers were left running at ports 3001/8000.

No Firebase cloud credentials were added. Everyday startup remains explicitly JSON sample-plus-reviewed-reference mode; Firestore emulator publication and immutable revision reads are verified. Real supplier-priced planning, larger reviewed inventory, full weather-policy tagging and live-cloud deployment still require further source/credential work.
