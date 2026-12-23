# Source-matched listing photography

The manifest in `Frontend/lib/verified-listing-images.json` tracks each original file, its pixel dimensions, SHA-256 digest, review date and source. The photo builder preserves reviewed originals and checks their hashes before rebuilding. All 66 listings have images. The catalogue contains 25 stays, 16 transport options and 25 activities. The 21 additions on 17 December 2026 use 17 distinct files. The same two JinWheels fleet photographs cover three routes.

## Matching evidence and limits

- [JinWheels fleet](https://jinwheels.com/car-rental/fleet/) shows a Suzuki Alto 660cc and a Corolla Altis. The [northern route descriptions](https://jinwheels.com/northern-areas-tours-by-car/) identify the economy hatchback and sedan categories. [RentKA one-way drops](https://www.rentka.co/one-way-drop) use Corolla examples from its [Islamabad gallery](https://www.rentka.co/cars/toyota-corolla/islamabad/with-driver). Vehicles are unassigned.
- [PC Legacy Lahore Airport](https://www.pchotels.com/hotel-and-resort/pc-legacy-lahore-airport) labels the hotel coming soon. Its image is an official preview.
- [Snowland Resorts](https://outerview.world/spot/b3ce5773-29a6-4d38-a576-5e4bc53b774f) and [Snowland Guest House](https://triptap.com/places/pk/gilgit-baltistanpok/skardu/snowland-guest-house-t04f68d6) share a Radio Chowk address and phone number. The [photo listing](https://mytriv.com/en/hotel/skardu-snowland-guest-house-skardu) and resort map pins differ by about nine metres. The [tourism registry](https://e-tourism.visitgilgitbaltistan.gov.pk/plan-trip/hotels-and-resorts?page=3) uses a different phone number. Keep the visible unconfirmed label pending supplier confirmation.
- The [TDCP brochure, page 2](https://webapi.tdcp.gop.pk/uploads/1769507081355-805516427.pdf#page=2) contains the original train and archives images. The [Pakistan Observer article](https://pakobserver.net/murree-sightseeing-bus-ticket-price-update-for-tourists-july-2024/) shows the TDCP sightseeing bus in 2024.
- Source images range from 734 to 2800 pixels wide for these additions. The smaller archives and bus images retain their original dimensions.

The planner cycles between three credited landscapes. [Attabad Lake by Nazimullahbaig](https://commons.wikimedia.org/wiki/File:Atabadlakehunza.jpg) uses [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). [Satpara Lake by Thealimir](https://commons.wikimedia.org/wiki/File:Satpara_Lake,_Skardu,_Gilgit_Baltistan.jpg) uses [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). The Passu Glacier photograph comes from GB Tourism. Original files are unchanged. Page previews use responsive sizing, CSS cropping and subtle contrast and saturation adjustments. The full photo dialog uses the original file.

Listing photos stay tied to their own ID across filters and reloads. Hotel and fleet photographs do not establish room allocation, vehicle assignment, price, availability or supplier affiliation. Confirm rights to publish supplier-owned imagery before public launch.

Run `node scripts/verify_matched_photos.mjs` against the local app to check thumbnails, original dimensions, source links, keyboard dismissal, gallery navigation, mobile width and reload behavior. See `Docs/matched-listing-photos.json` for the complete inventory.
