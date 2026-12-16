# M1 implementation: typed backend foundation

Completed 27 October 2026. Existing Next.js page, API paths and working Gemini 3.5 Flash Lite/Open-Meteo integrations are preserved. No frontend source changes or new dependencies were required.

## Changes

- `Backend/schemas/trip.py`: strict party/budget integers, explicit ISO date parsing, Pakistan departure-date check and field-linked duration errors. Booleans, fractions, numeric strings, timestamps and unknown request fields are rejected.
- `Backend/schemas/catalog.py`: typed stay, return transport, activity, destination and provenance records. Prices, capacity, pricing units and destination-owned IDs are validated before the catalog becomes usable.
- `Backend/schemas/providers.py`: typed weather/generation states, valid temperature/probability ranges, date uniqueness, fetch timestamps and method/status consistency.
- `Backend/schemas/costs.py` and `schemas/plan.py`: typed costs and response. Results must match trip dates, forecast coverage, selected destination, room quantities and authoritative arithmetic. The `to_v1` adapter retains current whole-PKR names and ISO date strings. Unknown precipitation/fetch values remain explicit nulls.
- `Backend/services/costing.py`: one pure calculation function for room-nights, per-person return travel, activity visits, meals and remaining budget. It performs no provider calls.
- `Backend/services/planning.py`: catalog/provider coordination, ID resolution, typed result assembly. It has no FastAPI dependency and is not yet the full multi-agent M3 pipeline.
- `Backend/main.py`: thin routes, typed OpenAPI response models, existing v1 serialization and sanitized failures. Existing direct imports of `TripRequest`, `today_in_pakistan` and `create_plan` remain usable.
- `Backend/provider_errors.py`: stable safe Gemini/weather diagnostic codes without forwarding external error bodies or credentials. Provider outages still return truthful deterministic/unavailable states.
- `Backend/settings.py`: startup validation of model format and explicit true/false weather setting. Optional missing Gemini credentials still permit deterministic planning. Secret values are masked in settings representations.
- `Backend/clock.py`: shared Pakistan business-date helper.

Every API request gets a server-generated `X-Request-ID`. Existing 422 `detail` errors are preserved for the frontend, with input values/exception contexts omitted. Invalid service or final response data returns a safe 503 with a request ID rather than publishing an inconsistent itinerary. HTTP response shape is compatible; provider diagnostic codes are additive metadata.

## Verification

Commands from the project root:

```powershell
.\.venv\Scripts\python.exe -m unittest Backend.test_api Backend.test_catalog Backend.test_providers Backend.test_foundation -v
```

From `Frontend`:

```powershell
npm test
node scripts/check-api.mjs http://localhost:3001
```

Results: all 29 backend tests and 12 frontend tests passed. The original 16 backend cases remain, with complete provider fixtures moved to the extracted service boundary. Thirteen M1 cases additionally cover strict inputs, field errors, Pakistan date boundaries, catalog unit/capacity integrity, pure group costing, tampered output, missing/duplicated forecast coverage, request IDs, startup configuration, safe final-response failure and provider error codes.

Live Next.js-proxy checks passed for Hunza, Skardu, Murree, Swat and Lahore: each returned `generation: assisted` and `weather: available`. The existing script also checked server totals, over-budget output, invalid dates and optimized image delivery. Additional live calls verified end-date errors at `detail.loc: [body, end_date]`, boolean party-size rejection and forwarded request IDs. No provider key was printed.

The frontend build was not repeated because frontend source/dependencies did not change; the existing production build served the live proxy checks. DOM tests can emit Next Image warnings because the emulator has no CSS layout; those warnings do not establish a browser layout defect.

Typed OpenAPI snapshot: [api/openapi-v1.json](api/openapi-v1.json). Runtime docs remain `http://127.0.0.1:8000/docs`. The snapshot describes only implemented v1 routes; no planned v2/job/save routes have been added to current OpenAPI.

## Current limits and next milestone

Data is still fictional sample inventory, even with assisted generation. Requests remain synchronous with existing provider operation timeouts; whole-run deadlines, caching, durable workers, Firestore and authentication belong to later milestones. No queue, save flow or optional checkout was implemented as part of M1.

Next: M2 repository interface, explicit JSON/Firestore adapters, validated imports, immutable catalog revisions and reviewed Hunza data. Configure/test Firebase locally before enabling any storage-dependent feature.

Simple explanation: `main.py` ab request receive karta hai; planning service providers aur approved records ko coordinate karti hai; costing function final paisay calculate karta hai; schemas har input aur final result ko check karti hain. Is separation se aglay agents aur database add karna asaan hota hai, aur existing website working rehti hai.

Suggested commit: `refactor: implement M1 typed backend foundation with v1 compatibility`.
