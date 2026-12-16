> Update 15 November 2026: real Firebase login is connected and trip requirements can be saved/reopened. See [real saved trips](real-saved-trips.md). Unavailable production-auth/save statements below describe the initial conversion before this increment. Priced itineraries, bookings and payments remain unavailable.

# Real-only conversion — 15 November 2026

The default ROAMIFY_PRODUCT_MODE is real. This is an honest service-availability release, not a completed commercial booking platform. No production identity project, supplier access or merchant account was supplied.

## Available

- Actual Gemini extraction of destination, dates, travellers and budget from natural-language requests. Output does not confirm price, itinerary or availability.
- Actual dated weather and source timestamps through the existing weather integration.
- Reviewed hotel, transport and activity references for five destinations, with original source links. Reference inclusion does not confirm availability or current price.
- All eight module routes, plus login and saved-trip availability pages; responsive real-only interface.

## Unavailable until genuine services are connected

- Economy, Standard and Premium totals require complete matching dated quotes, hotel taxes/fees/room allocation, both transport legs and relevant extras. The response has no total and no invented plans.
- Emulated login, saved test plans, generated test PDFs, simulated payments and test receipts are blocked from public real-mode flows. Production authentication and genuine itinerary persistence remain unfinished.
- No real reservation, charge, refund or invoice has been made. Payment details are not collected.

The backend gates legacy sample endpoints and direct planner entry points. The frontend checks runtime capabilities before mounting the application; it does not fall back to sample mode on failure or load legacy cached itineraries. Sample mode requires explicit operator configuration and has no public switch. The launcher starts only frontend and backend in real mode. Local emulator data was exported through the normal stop workflow and retained; historical code and records were not deleted.

## Verification

- Six backend real-mode tests passed: endpoint/direct-call guards, unknown totals, genuine reference-only catalog, AI contract and emulator authentication rejection.
- Existing 32 frontend tests passed; production build passed.
- Headless browser checks passed on all eleven routes, including 390px layouts, actual Gemini extraction, actual weather, disabled account/payment controls and blocked receipt endpoint. See real-product-browser.json and design/real-product screenshots. No Windows screen-capture API was used.
- An archived sample-mode integration run reported one receipt-concurrency failure (201/503 instead of two 201 responses) and one skip. This was not resolved or counted as a successful full regression. That simulated receipt workflow is blocked in real mode.

## Next external dependencies

A production identity project with configured Google/Apple providers; dated hotel and transport supplier quote access; a supported merchant account and signed payment webhooks; hosting/domain/TLS and operational configuration. These require account setup and provider authorization. Credentials alone must not be treated as proof that bookings, quotes or payments work. Each integration needs its own real acceptance checks before enabling it.

Earlier milestone documents describe the preserved local test implementation and are not claims of current real service availability.
