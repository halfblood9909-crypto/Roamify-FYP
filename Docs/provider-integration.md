# Weather and Gemini integration — 26 October 2026

## Local setup

Install backend requirements, copy `Backend/.env.example` to `Backend/.env`, enter a Gemini API key in that file and restart FastAPI. Existing process environment variables take precedence. Do not paste the key in chat, commit it or expose it through frontend environment variables. The default is `gemini-3.5-flash-lite`, verified with live structured-output requests in this project. Override `GEMINI_MODEL` if your project uses another compatible model.

Weather works without a key. `WEATHER_ENABLED=false` disables the external forecast call. Missing Gemini credentials keep guest planning usable with a visible deterministic status. The backend reads its local `.env` at startup; changing that file requires a restart.

## Server flow

`POST /api/plan` validates the brief, loads a catalog snapshot, fetches weather, asks Gemini to arrange catalog IDs when configured, resolves those IDs and calculates all quantities and totals from catalog prices. The request and existing whole-PKR response fields remain compatible. Additive fields are `schema_version: 1`, `forecast`, `generation`, `catalog_revision`, `currency` and `amount_unit`. Sample inventory remains `mode: sample` even when the arrangement is AI-assisted.

Open-Meteo daily fields: WMO code, minimum/maximum °C and precipitation probability. Only actual returned dates are shown. Null temperatures are omitted, not converted to zero. Missing probability stays unknown. Trips beyond today + 15 days return `outside_forecast_range` without calling the provider. Partially covered trips retain available forecasts and list missing dates. Failure/malformed data yields `unavailable`, never invented conditions. Every successful forecast includes its fetch time, location and provider attribution.

Representative coordinates were checked against Open-Meteo's geocoding API on 26 October 2026: Karimabad for Hunza, Skardu town, Murree town, Mingora for Swat and Lahore city. They do not describe all elevations or establish road safety.

Gemini receives the brief, approved destination records and date-specific weather. Structured JSON output contains only `stay_id`, `transport_id` and one `activity_id` per trip day. IDs are allowlisted in the response schema and validated again by the server. Unknown IDs, another destination's records, missing days and extra price fields are rejected. One repair attempt is allowed for invalid output; HTTP/provider failures are not retried. Failures use a clearly labelled deterministic result. The model cannot modify authoritative prices, fees or totals. Generated prose is not rendered; the model's role in this increment is arrangement, with deterministic daily notes.

The implementation uses synchronous bounded HTTP calls (weather 5-second read timeout; Gemini 7-second read timeout per attempt, at most two attempts). These are per-operation network timeouts, not a durable job queue. Real progress/resume remains a later milestone once live Gemini latency is measured. Browser cancellation stops waiting; it does not promise cancellation of a provider request already running on the server.

## Verification

- Backend: `.\.venv\Scripts\python.exe -m unittest Backend.test_api Backend.test_catalog Backend.test_providers -v` (16 tests).
- Frontend: `npm test` in `Frontend` (12 tests), including real result components showing partial weather, attribution, assisted/fallback labels and invalid response rejection.
- Production build: `npm run build` in `Frontend`.
- Local integration: `node scripts/check-api.mjs http://localhost:3001` from `Frontend`. This calls actual providers if enabled; a configured Gemini key may consume its quota.
- Live weather was checked for all five destinations: each returned three dated forecasts. Gemini HTTP behaviour, repair, failure, ID rejection and server arithmetic are tested with mocked responses. A real Gemini success still requires a locally configured key.

Provider contracts: [Open-Meteo forecast documentation](https://open-meteo.com/en/docs), [Gemini structured output documentation](https://ai.google.dev/gemini-api/docs/generate-content/structured-output).

## Live Gemini check — 27 October 2026

The local key loaded successfully after restarting FastAPI. Google's model discovery returned HTTP 200 and listed the configured `gemini-3.8-flash`. The end-to-end Hunza request returned HTTP 200 with live weather and valid catalog costs, but explicitly used deterministic fallback. A diagnostic generation request identified provider HTTP 503 `UNAVAILABLE`. A temporary compatibility check with `gemini-2.5-flash` returned 404 `NOT_FOUND`; `gemini-3.7-flash` did not complete within a 20-second network timeout. Temporary model overrides were limited to diagnostic subprocesses; the saved configured model remains unchanged. No successful live AI generation is claimed. The backend remains running and fallback keeps trip planning usable. No secrets were printed or saved in this record.

## Resolved: working live model — 27 October 2026

Switched the local configuration and default/example model to `gemini-3.5-flash-lite` after that model returned a validated real generation in 1.4 seconds. Restarted FastAPI and verified two complete requests through `http://localhost:3001/api/plan`:

- Hunza, 3 travellers, 2 nights, budget PKR 80,000: HTTP 200, `generation.method: gemini`, `status: assisted`, live weather available, total PKR 80,000; 2.8 seconds.
- Skardu, same party/duration, budget PKR 1: HTTP 200, assisted generation, live weather available, total PKR 87,100 and correctly marked over budget; 2.5 seconds.

Both results passed catalog-ID ownership, three-day coverage, room quantity, server line-item arithmetic and remaining-budget assertions. All 16 backend regression tests passed. No frontend changes were needed. The earlier 3.8 availability failure is retained above as historical evidence; the currently saved/running model is 3.5 Flash Lite. Catalog inventory and prices remain sample estimates.
