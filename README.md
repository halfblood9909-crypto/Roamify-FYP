# Roamify

## December 2026 update

The repository includes the latest local frontend refresh, destination-specific demo data, weather scenes, account-flow improvements and the separate Hunza presentation/demo route at `/demo`. See [Hunza demo guide](Docs/Hunza-Gemini-Demo.md). The demo uses illustrative rates and does not confirm supplier availability or process payments.

Public-source release: environment files, build caches, private presentation/report exports and supplier-owned photos without confirmed redistribution rights are intentionally not committed. Photo source and attribution metadata remain available in [the photo inventory guide](Docs/source-matched-photos.md); some listing images require separately authorized local assets. The offline presentation export is also local-only.

## Current status: real-only mode (16 November 2026)

The default application now blocks fictional planning totals, emulated accounts, simulated payments and test receipt downloads. Live Gemini requirement extraction, live weather and reviewed supplier source listings remain available. Real Firebase email signup/signin is connected; Google OAuth opens the real provider and awaits user account completion. See [cloud authentication verification](Docs/cloud-auth-setup.md). Supplier booking APIs and merchant payments remain disconnected. Complete production priced plans require actual published supplier quotes; unknown costs remain unknown. Users can [save and reopen trip requirements in real Firestore](Docs/real-saved-trips.md); these carry no confirmed supplier total. Start with `Start-Roamify.cmd`, then open http://localhost:3001/.

See [real-only conversion and verification](Docs/real-only-conversion.md). The implementation/release notes below describe earlier local test milestones, not current production service availability. Existing test data is preserved.

Current local release: 14 November 2026. Economy/Standard/Premium comparison is implemented: [three-plan release](Docs/three-plan-implementation.md). [Group demo walkthrough](Docs/demo-walkthrough.md) · [Direct itinerary/receipt PDF downloads](Docs/pdf-export.md). Login/saved trips, durable jobs, assistant, live weather and demo receipts work locally. Complete live supplier pricing and public deployment remain unverified.

Email verification/status refresh, forgot password and secure reset handling are implemented: [account security and live-test limitation](Docs/account-security.md). Real action-code tests passed. Subsequent controlled Gmail inbox tests confirmed verification and password reset delivery/application; the previous rate/abuse error did not recur. Firebase confirms the reset password changed and the old password is rejected; Firebase metadata now also confirms successful sign-in after the latest reset, without exposing the privately chosen new password.

Supplier quote administration is implemented at `/admin/quotes`: [entry, review, access and verification guide](Docs/admin-supplier-quotes.md). [Real Economy/Standard/Premium costing](Docs/real-costing-plans.md) now consumes complete matching published quotes and supports private quoted-plan snapshots. Production totals require actual supplier data; missing costs remain unknown.

Tool-using AI planning now supports **Hunza, Skardu, Murree, Swat and Lahore**: [destination implementation and verification](Docs/travel-agent-destinations.md). Seven Gemini/LangGraph roles retrieve destination-specific source references, exact published quotes and live weather, propose a provisional itinerary and call validated canonical costing. AI itineraries support private Firebase save/reopen. Unknown prices remain null; no fine-tuning or booking is claimed.

G5 manual booking requests: [quote review, explicit approval, supplier desk and evidence](Docs/g5-manual-bookings.md). Manual requests make no automatic reservation/payment; full G5 supplier/merchant automation remains outstanding.

G4 background agent execution: [checkpoints, automatic worker recovery, browser reload resume, cancellation and live progress](Docs/g4-agent-recovery.md). The real agent API now returns 202 and continues in the launcher-managed worker; existing auth and saved snapshots remain connected.

## Implemented application

Latest account increment: [M4 login and saved trips](Docs/m4-implementation.md). Open `/login` to create/sign into a local demo account, generate and save a trip, then reopen it at `/saved-trips`. The launcher manages and exports local Auth/Firestore data. Live-cloud account deployment remains unconfigured.

Latest planning increment: [M3 ranked/weather-aware agents](Docs/m3-implementation.md). Full-group stay/transport rankings, dated activity eligibility, shared forecast cache, constrained Gemini output, cheaper baseline selection and UI explanations are implemented. The original API paths and existing module pages remain connected.

Latest catalog update: [reviewed references and multiple travel options](Docs/m2-reviewed-options.md). Accommodation/Transportation now show source evidence and separate quote-only supplier references from priced demo choices. Demo hotel/route preferences can be used in a new server-costed plan; Gemini/weather integration remains connected.

Local startup: double-click `Start-Roamify.cmd`; stop with `Stop-Roamify.cmd`. [Startup/database instructions](Docs/local-development.md). The launcher starts the API on 8000 and website on 3001, verifies readiness and preserves unrelated processes.

Backend foundation: [M0 launcher and M2 catalog foundation](Docs/m2-implementation.md). JSON/Firestore repositories, immutable imports, catalog browsing APIs and local emulator checks are implemented. The latest catalog adds reviewed quote-only references alongside demo planning choices; the everyday app uses this explicit JSON catalog by default.

Latest backend roadmap: [eight-page backend implementation plan](Docs/backend-eight-pages-plan.md), including page/API mapping, database, agents, saved trips, durable jobs and demo Payments/Invoicing. M4's local login/save/reopen flow is implemented; larger reviewed data, deferred M3 work and later jobs/receipts retain their documented scope.

Latest module frontend: [eight connected module webpages](Docs/frontend-eight-pages-implementation.md), now supplemented by login and saved trips. Start at `http://localhost:3001/planner`; the homepage links all eight modules. Standalone weather is live; Payments/Invoicing provide review/estimate/readiness pages with stored demo receipt confirmation and direct PDF downloads implemented.

Complete backend implementation handoff: [backend plan](Docs/backend-plan.md) and [milestone checklist](Docs/backend-checklist.md). These distinguish the working weather/Gemini baseline from proposed agents, Firestore, authentication, durable jobs and optional receipts.

M1 is implemented: [typed backend foundation and verification](Docs/m1-implementation.md), with [current OpenAPI](Docs/api/openapi-v1.json). Existing frontend and live Gemini/weather integration remain compatible.

The Next.js app now implements the revised Open Horizons design with the real FastAPI sample planner. See [implementation progress](Docs/implementation-progress.md) for scope and verification. The standalone design linked below remains a separate review artifact.

Frontend checks: run `npm test` and `npm run build` from `Frontend`. With both servers running, `node scripts/check-api.mjs http://localhost:3000` checks the complete local API path.

## Frontend design handoff

- [Image-led visual refresh](Docs/image-led-refresh.md): original travel artwork, destination gallery, image banners and activity cards; saved assets and generation prompts included.

- [Current eight-module frontend page plan](Docs/frontend-module-pages-plan.md): dedicated Trip Planner, Accommodation, Transportation, Activities, Weather, Cost, Payments and Invoicing webpages.

- [Latest multi-page frontend plan](Docs/frontend-multipage-plan.md): 14 page templates including dedicated Weather, Payment and Receipt pages; [source evidence review](Docs/frontend-source-review.md).

- [Council-reviewed frontend plan](Docs/frontend-plan.md)
- [Standalone light/dark Open Horizons mockup](Docs/design/roamify-planner.html): opens from disk without a build or API. It is a design preview, with local sample data and local-only saved plans, not the production frontend. [Redesign notes](Docs/design/redesign-notes.md) explain the hero, hierarchy and UX changes.
- [Product/UX review](Docs/council-product-ux.md), [backend/data/security contract](Docs/council-backend.md), [design/accessibility review](Docs/council-design-qa.md)
- [Design verification record](Docs/design/verification.md): DOM/source checks, with visual browser/assistive-technology gates documented separately.

To rerun the isolated design interaction checks: `npm ci --prefix Docs/design/checks`, then `node Docs/design/checks/verify.mjs`. These dependencies do not belong to the production frontend.

First frontend + backend prototype: Next.js/React/Tailwind and Python/FastAPI.

## Run locally (PowerShell)

From `D:\roamify`, create the environment and install the backend:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r Backend/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn Backend.main:app --reload
```

In a second terminal:

```powershell
cd D:\roamify\Frontend
npm install
npm run dev
```

Open http://localhost:3000. API documentation: http://127.0.0.1:8000/docs.

Choose a destination, future dates (1–14 nights), people and total PKR budget. Submit to see daily activities, stay, transport and costs. Try a small budget to see the over-budget warning. If the API is stopped, the page shows a connection error and Retry button.

## What is real in this version?

The frontend calls the backend; input validation and cost calculation work. The catalog contains **fictional demo hotels and estimated prices**, not scraped listings. Rooms accommodate two people; transport is a return bus trip from Islamabad; meals are estimated at PKR 1,500/person/day. Activities repeat for longer trips. Local transfers are excluded. No bookings are made.

Live Open-Meteo weather is connected, with available, partial, unavailable and outside-forecast-range states. Forecasts represent a town centre, not every elevation or road. Gemini integration arranges approved sample activity IDs when a backend key is configured; the backend validates every selection and calculates prices. Missing keys, provider failures or invalid output use explicitly labelled sample planning rules. Local Firebase login/saved trips, demo confirmation/receipts and PDF exports are implemented; live-cloud deployment, maps and real payments/bookings remain separate work.

For Gemini, copy `Backend/.env.example` to `Backend/.env`, set `GEMINI_API_KEY` locally and restart FastAPI. `GEMINI_MODEL` is configurable. No Gemini key is needed for weather or deterministic planning. Keep secrets in ignored `.env` files and never use a `NEXT_PUBLIC_` variable for provider keys. See [provider integration](Docs/provider-integration.md) for setup, contracts and verification.

## Simple explanation / viva

- `Frontend/app/page.js`: form se input leta hai, API ko bhejta hai aur result dikhata hai.
- `Backend/main.py`: input check karta hai, catalog se options leta hai aur total calculate karta hai.
- `Data/destinations.json`: five destinations ka sample catalog hai.
- `Frontend/next.config.mjs`: `/api` requests Python backend tak forward karta hai.

Suggested commit: `feat: add connected Roamify frontend and backend prototype`.

AI Travel Assistant: open the Trip Planner for natural-language brief extraction and owner-scoped itinerary questions. [Implementation and verification](Docs/ai-travel-assistant.md).

FYP handoff: [release runbook](Docs/m6-release.md), [architecture/database diagrams and viva](Docs/architecture-and-viva.md), [recorded five-destination evaluation](Docs/evaluation-latest.json).

Reviewed real travel references: [coverage, sources and pricing limitations](Docs/reviewed-dataset-expansion.md). All five destinations have hotel, transport and activity references; supplier quotes remain separate from fictional demo trip prices.

Real-price evidence checker: [implemented scope, sources, checks and remaining complete-quote work](Docs/real-pricing-integration.md). Hotel display references and published activity fees do not replace the demo planner with a verified full trip total.

Supplier API access: [hotel setup, exact credentials and bus partner requirements](Docs/supplier-api-setup.md). Supplier calls default to disabled; no complete price is inferred from missing credentials or sandbox data.

Google/Apple signup and login options: [local verification and real-provider setup](Docs/social-signin.md). Emulator popups are labelled simulated; real provider access remains unverified.
