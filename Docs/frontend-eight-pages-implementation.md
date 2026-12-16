# Eight-module frontend implementation

11 November 2026 · Open Horizons workspace

## Delivered

The homepage now leads into eight separate Next.js module routes, each with its own heading, composition and active navigation. Desktop uses a forest-green sidebar; mobile uses an expandable module menu. Existing light/dark/system appearance is shared across routes.

| Route | Implemented behaviour |
|---|---|
| `/planner` | Focused trip form, destination postcard, existing real Gemini planning lifecycle, linked validation, retry/cancel, itinerary and stale-result protection |
| `/accommodation` | Selected stay/room details and actual sample API catalog records, destination filtering and planner links |
| `/transportation` | Return-route board, actual sample route fares, group subtotal from the plan, destination filtering |
| `/activities` | Dated selected experiences plus approved sample activity browsing/filtering; no fabricated opening hours or substitutions |
| `/weather` | Independent date/destination lookup, actual daily forecasts, explicit missing/out-of-range states, source/fetch time and itinerary-snapshot distinction |
| `/cost` | Server whole-group total, remaining/shortfall, category proportions, quantity ledger and exclusions |
| `/payments` | Checkout-style trip review, server estimate, explicit demo method and honest unavailable-confirmation state |
| `/invoicing` | Empty receipt register plus printable current-trip estimate, explicitly distinguished from an issued invoice/receipt |

The home retains the cinematic hero and adds API-backed destination entry points and links to all eight modules. No duplicated standalone planner calculation/catalog is embedded in the frontend.

## Shared state

`components/trip-provider.js` owns the existing draft, catalog, request sequence, cancellation, plan and stale state. It is mounted in the root layout, so Next.js links keep one active trip across routes. Merely opening stay/transport/activity/budget/payment pages does not generate another AI request.

The draft/result can be restored from guarded same-tab session storage on reload. This is a browser-session preview, not authenticated cloud saving. `lib/trip-session.mjs` validates stored results and discards malformed state. Blocked storage does not stop planning. The original `travel-planner.js` remains a small compatibility composition over the same provider for existing behavioural tests.

## Standalone weather API

Added `GET /api/weather` with destination, start_date and end_date query parameters. It accepts supported destinations and a strict 1–15-day date range starting today or later. It uses existing approved coordinates and Open-Meteo normalization; it never calls Gemini or generates a full itinerary.

`Backend/services/weather_lookup.py` provides a bounded process-local cache: up to 64 entries, 15-minute freshness for successful/partial forecasts; provider outages are not cached. Existing `/api/plan` is unchanged and retains its weather/generation behaviour. This cache is not persistent storage or a job queue.

Weather UI aborts superseded lookups and ignores late responses. It identifies a previously fetched forecast after form changes and labels itinerary-snapshot data separately from independent lookups. Updating the forecast does not silently change the itinerary or its costs.

## Explicit feature boundary

Payments/Invoicing pages are implemented as useful review/print/readiness interfaces. **Functional payment confirmation, persistent receipts, Firebase login/saved trips, alternative-selection mutations and reviewed supplier availability are not implemented.** Demo confirmation stays disabled until the owner-scoped saved-result and receipt APIs from backend M4/M7 exist. No card/wallet/OTP data is collected and no payment/booking success is simulated. Invoicing can print the actual current estimate but cannot issue an official receipt.

The catalog still contains fictional sample stays/routes and estimated attraction fees. Sample inventory does not become live availability when Gemini succeeds. Activities do not yet have reviewed suitability tags, so the UI does not claim automatic weather substitution.

## Verification

- Production Next.js build passed: home plus all eight module routes.
- All 16 frontend tests passed, including the original planner cases plus module-state continuity/session restoration, forecast-only requests, weather cancellation race and corrupt/blocked session storage.
- All 33 backend tests passed, including 4 new forecast endpoint/cache/validation tests.
- `node scripts/check-modules.mjs http://localhost:3001` passed for all eight HTTP routes and independent live weather.
- Live `/api/plan` through the new frontend proxy returned Gemini 3.5 Flash Lite assisted generation and available weather. Provider failures can still produce the existing truthful fallback; a browser request demonstrated that recovery state.
- Browser checks: actual planner submission; selected Hunza details surviving navigation; independent forecast lookup; desktop sidebar at 1440px; mobile navigation at 360px; light/dark appearance; session restoration after full navigation. Mobile invoice view had no horizontal document overflow.

Screenshots: `design/multipage-accommodation.png`, `design/multipage-weather-dark.png`, `design/multipage-payments.png`, `design/multipage-mobile.png`. A full cross-browser, assistive-technology, 200%-zoom and print pagination matrix remains a release gate.

Run from `Frontend`:

```powershell
npm test
npm run build
node scripts/check-modules.mjs http://localhost:3001
node scripts/check-api.mjs http://localhost:3001
```

The last script makes actual AI calls when configured. Backend tests:

```powershell
.\.venv\Scripts\python.exe -m unittest Backend.test_api Backend.test_catalog Backend.test_providers Backend.test_foundation Backend.test_weather_api -q
```

Preview: `http://localhost:3001/planner`. Backend runs on port 8000. No new dependency or credential was needed for this increment.

Simple explanation: ek provider trip ka state sambhalta hai; har page usi trip ka apna hissa dikhata hai. Weather ki apni API hai, isliye weather check karne par Gemini dobara nahi chalti. Payment aur receipt ki real demo-confirmation functionality saved-plan backend connect hone par enable hogi.

Suggested commit: `feat: add eight connected travel module pages and standalone forecasts`.
