# Supplier API setup — 13 November 2026

## What is ready

An optional server-only Booking.com Demand API 3.2 adapter can make one read-only availability request for an official sandbox test hotel (or a mapped real hotel in explicitly selected production), exact dates and explicit adults-per-room allocation. It asks for charge details, uses fixed official HTTPS hosts, bounded timeouts/response size, refuses redirects and returns only a sanitized diagnostic summary. It does not reserve, pay, create orders, store provider responses, import availability amounts as complete quotes or change generated/saved plan totals.

An authenticated GET `/api/v2/pricing/suppliers` reports setup status without revealing credential values or making provider calls. Configured credentials are reported as `configured_untested`, not connected or verified. Missing/malformed supplier configuration does not break the existing planner, Gemini, weather, accounts or worker. Launcher filtering prevents the hotel token and affiliate ID being inherited by the frontend process.

The bus adapter is intentionally not implemented: no approved supplier contract or API documentation is currently available. No internal website endpoint, authentication scheme or fee calculation has been invented.

## Aapko kya access lena hai

### Hotel

Booking.com **Managed Affiliate Partner** approval and Partner Centre access are required; an ordinary traveller account or an unrelated affiliate link is not sufficient proof of API entitlement. The connected Booking.com tool in this chat does not provide API credentials to the Roamify backend.

Ask your Booking.com account manager for:

1. Demand API sandbox access compatible with v3.2 and permission to query accommodation availability with detailed charges.
2. An **API key token** and the matching **X-Affiliate-Id**.
3. Permission and documentation for final-price `/orders/preview` (or their supported equivalent) before complete charges can be accepted as a final quote. This step is not yet implemented; the current adapter is a connection/availability probe.
4. Production approval for the token/affiliate pair when sandbox validation and applicable partner requirements are complete. Booking.com documents that sandbox uses the regular token and affiliate ID; a separate sandbox key is not required. Confirm coverage for Pakistan properties and any display, retention, certification or commercial conditions with the provider. Approval, coverage and cost are not guaranteed by this setup.

Official sources: [prerequisites](https://developers.booking.com/demand/docs/getting-started/prerequisites), [authentication](https://developers.booking.com/demand/docs/development-guide/authentication), [v3.2 availability](https://developers.booking.com/demand/docs/open-api/3.2/demand-api/accommodations/accommodations/availability), [pricing](https://developers.booking.com/demand/docs/accommodations/prices-accommodations), [production requirements](https://developers.booking.com/demand/docs/development-guide/production-readiness).

### Transport

Request partner/developer API access from a bus aggregator/operator that can supply the required routes. [Bookme contact](https://bookme.pk/contact-us), [NATCO](https://natco.gov.pk/) and [Daewoo](https://daewoo.com.pk/) are official starting points. No public self-service bus API entitlement was established in this review. A consumer website login is not a partner API key. No supplier has been contacted on your behalf.

Ask for the approved API documentation/OpenAPI or Postman collection, sandbox base URL, authentication method and test credentials; partner/client identifier if required; test terminals/routes and service classes; outward and return dated fare lookup; exact passenger eligibility and group-seat availability; every compulsory tax, insurance, terminal/booking/payment surcharge; final fare revalidation endpoint and quote expiry; rate limits/IP allowlisting; production approval and commercial terms. The supplier decides whether it uses an API token, key+secret or OAuth: do not put guessed bus credential fields into `.env` until its documented scheme is known.

## Credentials kahan save karni hain

Open **D:\roamify\Backend\.env** locally. Blank placeholders are already present; existing provider settings were preserved.

    BOOKING_DEMAND_ENABLED=false
    BOOKING_DEMAND_ENVIRONMENT=sandbox
    BOOKING_DEMAND_API_TOKEN=
    BOOKING_DEMAND_AFFILIATE_ID=

Paste the actual issued token and matching affiliate ID after `=` in that file only. Then set enabled to `true` for an explicit probe. Keep environment `sandbox` until approved for production. Never paste credentials into chat, frontend files, `NEXT_PUBLIC_` variables, screenshots or committed documents. The `.env` is ignored by Git. Do not replace the whole file: preserve Gemini, weather and local Firebase settings. A backend restart is needed after editing `.env`. Existing process environment variables take precedence over the file.

## Check the setup

From `D:\roamify`:

    .\.venv\Scripts\python.exe -m scripts.check_supplier_access

This command is offline and prints only status and missing variable names. With no credentials the observed status is disabled, credentials absent, and complete live costing disabled.

After credentials are issued and enabled, use an explicit read-only probe (replace the dates with real future dates):

    .\.venv\Scripts\python.exe -m scripts.check_supplier_access --probe-hotel booking-sandbox-orion --checkin 2026-11-16 --checkout 2026-11-18 --adults-per-room 2 --booker-country pk --platform desktop

The sandbox listing `booking-sandbox-orion` maps to official test property 10507360; `booking-sandbox-multiroom` maps to 4462291. Test IDs are rejected in production and real Pakistan property IDs are rejected in sandbox. They never enter real inventory. See the [official sandbox guide](https://developers.booking.com/demand/docs/getting-started/sandbox). Only after production approval, set environment to `production` and use a mapped real listing such as `lahore-provider-hotel-17038580`.

Each integer after `--adults-per-room` specifies the adults allocated to one room; `2 1` means two rooms containing two and one adults. This adult-only probe does not guess ages or room allocation. Booker country is the actual booker location used for tax/rate display, not inferred nationality. No card details or guest identity documents are required by this probe.

Successful diagnostics still report `complete_quote: false` and `total_minor: null`. Availability is preliminary; individual product prices are not automatically the complete requested group price. Unknown/conditional/incalculable charges and missing final preview cannot become zero or a final total. Sandbox fixtures never enter the reviewed quote registry.

Failure codes distinguish disabled/missing configuration, rejected credentials (401), insufficient endpoint permission (403), rate limit, timeout, invalid/oversized response and unavailable provider. Provider response bodies and secrets are not printed. The supported API path is fixed; the adapter cannot be redirected to arbitrary hosts or create a booking.

## Remaining after access is obtained

Run the genuine sandbox probe and compare actual provider responses with the current documented schema; implement final hotel charge/room-allocation normalization and preview. Build the bus adapter against the issued contract and verify independently priced legs and complete extras. Add expiry/revalidation and gated real costing only after complete exact-group quotes are confirmed. Credentials alone do not complete those steps. Existing reviewed references and demo costing stay labelled in the meantime.

## Verification record

Initial targeted run: 23 supplier-access/quote/pricing tests passed. Mock HTTP tests cover fixed hosts and auth headers, explicit room allocation, disabled/no-key no-network behavior, redacted failures, 401/403/429/timeout, redirects, malformed/oversized results, unknown hotels, and authenticated no-store status. No live supplier call was made: approved credentials are missing. Integration regression and post-restart checks are recorded below when complete.


### Completed verification

- Full backend regression: 120 tests, 119 passed and one catalog integration test skipped. Final supplier-access cases include sandbox/production isolation; no live supplier credentials were supplied.
- Restarted local backend/frontend while retaining the database and worker. All eight module pages and standalone live weather passed.
- Headless browser login, saved-trip reopen, dated fare references, unchanged saved results and 390px layout checks passed. No Windows screen capture was used.
- Actual authenticated supplier-status request returned HTTP 200 with no-store and hotel state disabled/credentials absent.
- Separate live Hunza generation returned Gemini assisted (`gemini-3.5-flash-lite`) and weather available after restart.
- Evidence: `Docs/supplier-access-status.json`, `Docs/supplier-setup-verification.json`, `Docs/real-pricing-browser.json` and updated `Docs/api/openapi-v1.json`. Credentials and raw supplier responses are absent from these artifacts.

Status: **setup ready; actual supplier authentication/availability not tested until approved access is supplied. Full supplier quoting and full real-trip totals remain disabled.**
