# Reviewed travel dataset — five-destination coverage

Source review batch: 12 November 2026. Integration verification: 13 November 2026.

## Delivered dataset

The active catalog now has 66 real public-source references: 25 hotel/room listings (24 distinct properties; the two Nishat records are room categories), 16 transport service/vehicle/terminal enquiries and 25 attractions/activities. The batch adds 15 hotel properties, six transport references and 25 activity references to the earlier 20 records. It is complete as a five-destination reference coverage batch, not as bookable/date-priced supplier inventory.

| Destination | Hotel/room references | Transport references | Activities |
|---|---:|---:|---:|
| Hunza | 5 | 3 | 5 |
| Skardu | 5 | 3 | 5 |
| Murree | 5 | 3 | 5 |
| Swat | 5 | 3 | 5 |
| Lahore | 5 | 4 | 5 |

## Price and safety boundaries

Unknown prices/occupancy remain null; unknown entry fees are not zero. Published original room-night, room-day, seasonal quote and one-way vehicle units are retained. Malam Jabba chairlift shop lists PKR 1,500–2,900 variants: the lowest variant is explicitly labelled as a starting reference, with ticket/entry inclusions unresolved. It is not silently added to total cost. All 66 references remain planning_eligible=false. Existing sample hotel/transport/activity records and their price IDs were preserved; the planner still produces explicitly labelled fictional demo estimates.

Full supplier-priced planning is still outstanding: trip dates, occupancy/room quantities, PKR prices including mandatory charges, both transport legs/ticket class and activity admission/inclusions must be confirmed. Terminal presence is not direct-route evidence. The NATCO operator site restriction on foreign travellers is recorded. No supplier was contacted or booking placed. `Data/curated/quote-readiness.csv` lists each outstanding quote boundary.

Activity indoor/outdoor/mixed tags are editorial interpretations of the cited physical setting; they are not supplier-certified opening or weather-safety claims. They are reference metadata only and do not silently alter the working M3 demo eligibility policy.

## Sources reviewed

- [Pearl-Continental official hotel directory](https://www.pchotels.com/)
- [Hunza Serena official hotel page](https://www.serenahotels.com/hunza)
- [GB Tourism hotels and resorts register](https://e-tourism.visitgilgitbaltistan.gov.pk/plan-trip/hotels-and-resorts?page=3)
- [KPCTA Shelton Rezidor Swat listing](https://kptourism.com/book-stay/8/?slug=shelton-rezidor-swat-fge2h)
- [NATCO official services and terminal contacts](https://natco.gov.pk/)
- [Daewoo official terminal directory](https://daewoo.com.pk/Home/Terminals)
- [Faisal Movers official journey booking](https://faisalmovers.com/)
- [APP report on TDCP Murree and Patriata facilities](https://www.app.com.pk/punjab/bangladeshi-delegation-reviews-tourism-facilities-in-murree-and-patriata/)
- [GB Tourism Hunza destination guide](https://www.visitgilgitbaltistan.gov.pk/public/district/id/8)
- [GB Tourism Skardu destination guide](https://www.visitgilgitbaltistan.gov.pk/public/index.php/district/id/3)
- [TDCP official destination overview](https://tdcp.gop.pk/)
- [TDCP tourism magazine: softwheel train and Murree Archives](https://webapi.tdcp.gop.pk/uploads/1769507081355-805516427.pdf)
- [KP Archaeology Swat Museum](https://kparchaeology.gkp.pk/swat-museum/)
- [Department of Archaeology Butkara-I](https://doam.gov.pk/public/sites/3304)
- [KP Archaeology Amlukdara Stupa](https://kparchaeology.gkp.pk/amlukdara-stupa/)
- [Department of Archaeology Shingardar Stupa](https://doam.gov.pk/public/sites/3323)
- [Malam Jabba Ski Resort official activity shop](https://malamjabbaskiresort.com/shop/)
- [Punjab Walled Cities and Heritage Areas Authority monuments](https://walledcitylahore.gop.pk/monuments/)

The original ten hotel/room and ten vehicle references retain their own 11 November provenance URLs/dates in the combined JSON. New room rates were not inferred from unrelated corporate contracts or aggregator prices. Swat Serena was not added: its old official URL redirected to the chain directory and external closure reports conflict with stale third-party listings. Nearby Shigar/Khaplu properties were not relabelled as Skardu city inventory.

## Integration and verification

- Active file: `Data/destinations.json`; reviewed-only dated register: `Data/curated/reviewed-options-v2.json`. Earlier v1 reference batch is preserved. Reproducible merge tool: `scripts/merge_reviewed_dataset.py`. Catalog revision: `1321697487104e06`. Import validator passed.
- Strict schema now supports non-planning reviewed activities, setting basis and area. Public `/api/v2/catalog/activities?source_type=curated` supports filtering/pagination. Global and destination-owned IDs remain validated.
- Activities now displays real reviewed places and source links; stay/transport cards show reviewed areas. Unknown fees and excluded-from-totals labels remain visible. The Gemini arranger strips all three reviewed-reference collections from its candidate payload, retaining only approved priced demo candidates.
- Historical catalog-hash fixture still passes after stripping the added optional collection. Saved results/receipts retain original embedded snapshots; no Firestore saved-trip documents were migrated, repriced or rewritten.
- Backend: 95 cases, 94 pass and one explicitly gated catalog-emulator case skipped. Auth, saved-trip, queue and receipt integration tests enabled. Four new dataset tests cover coverage, non-free unknown fees, invalid eligibility/units, curated pagination and snapshot immutability.
- Frontend: all 24 tests passed; production build passed. Real headless Edge checked all 15 destination/kind pairs against UI and APIs, plus 390px overflow; evidence in `reviewed-dataset-browser.json`. No Windows screen capture was used.
- Live generation smoke: weather available in all five destinations; Skardu assisted, four other calls used labelled Gemini fallback. Server pricing, invalid-date and insufficient-budget contracts passed. Do not describe those fallback calls as AI success.

## What this increment does not claim

This does not complete a 10–15-hotels-per-destination inventory target, date-specific supplier quotations, live availability, verified timetables, guaranteed road access, direct booking or payment. It completes the dated real-reference collection and browsing integration above. Next conversion into costable real inventory needs the quote boundaries in the CSV resolved.
