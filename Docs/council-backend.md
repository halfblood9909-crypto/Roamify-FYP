# Council review: backend contract and trustworthy travel data

Roles represented: backend/API architect, AI/data integrity reviewer, and security reviewer. This is a proposed implementation contract, not a claim that the proposed services exist.

## Evidence and scope

Read the complete 14-page `Roamify_Solvexa_Proposal.pdf` and `context.md` from the user's Downloads folder, plus the current `Backend/main.py` and `Data/destinations.json`. Proposal sections 02–05 require coordinated transport, accommodation, activity, weather, cost and itinerary outputs. Optional payment/invoicing stays optional. Commercial prices, signatures and the 21-day delivery language are proposal content, not instructions to accept a contract or make payments.

Current code is a local, synchronous sample planner. It has only `GET /api/health`, `GET /api/destinations`, and `POST /api/plan`. There are no implemented AI agents, Firestore, authentication, save/retrieve, live weather, maps or checkout. The design must not present those features as working. Keep a visible sample-data notice in the mockup and feature-gate unfinished actions in production.

## Decisions for the frontend team

1. Keep browser traffic on relative `/api/...` URLs through the Next.js server rewrite. FastAPI owns validation, credentials, data fetching and all monetary calculations. Do not call Gemini or Firestore Admin from the browser.
2. Use the existing synchronous endpoint for the sample iteration. Once actual LLM orchestration is wired, add durable plan jobs with polling rather than pretending progress with timers. Do not implement an in-memory background job as a production queue: a restart must not silently lose a job.
3. Preserve the existing form request during migration. Destination names are currently the wire value; add stable destination IDs in a versioned contract later, rather than changing the select values without changing FastAPI.
4. Show results only after server validation of catalog IDs and cost arithmetic. An LLM writes arrangement/explanation; it cannot create inventory, change prices, calculate authoritative totals or promise bookings.
5. Plan generation can remain a guest feature. Require sign-in only for persistent saved plans. A saved itinerary is a plan, never a supplier reservation.

## Current contract that can be wired now

```ts
type DestinationName = 'Hunza' | 'Skardu' | 'Murree' | 'Swat' | 'Lahore';
type TripRequest = {
  destination: DestinationName;
  start_date: string; // YYYY-MM-DD, today or future
  end_date: string;   // 1–14 nights after start_date
  budget: number;     // integer PKR, 1..10,000,000 total for the group
  people: number;     // integer 1..20
};
type Activity = { name: string; price: number }; // per-person estimate
type SamplePlan = {
  trip: TripRequest; nights: number; rooms: number;
  hotel: { name: string; nightly_price: number }; // per room per night
  transport: { name: string; return_price: number }; // per person, Islamabad return
  days: { day: number; date: string; activity: Activity; note: string }[];
  costs: { accommodation: number; transport: number; activities: number; meals: number };
  total: number; remaining: number; within_budget: boolean;
  mode: 'sample'; weather: string; notice: string;
};
```

`GET /api/destinations` returns a bare array of `{name, region, tagline, hotel, transport, activities}` matching the sample catalog. `POST /api/plan` returns `SamplePlan` with HTTP 200 or FastAPI's validation `detail` array with HTTP 422. No stable plan ID is currently returned. Do not route users to `/plans/{id}` until persistence exists. An adapter should translate the current weather string into an unavailable-weather panel; it must not invent weather icons or temperatures.

## Target endpoints and ownership

| Endpoint | Status | Frontend behavior |
|---|---|---|
| `GET /api/destinations` | Implemented, sample | Populate the destination select; show retry when unavailable. |
| `POST /api/plan` | Implemented, sample/synchronous | Submit current form; pending means generic busy state, not completed-agent claims. |
| `POST /api/plan-jobs` | Proposed | Submit validated trip/preferences and return HTTP 202 with `job_id`, `status_url`, `retry_after_seconds`. |
| `GET /api/plan-jobs/{job_id}` | Proposed | Poll server status; stop on terminal state. |
| `DELETE /api/plan-jobs/{job_id}` | Proposed | Request cancellation; do not claim cancellation until server confirms it. |
| `POST /api/plans/save` | Proposed in context | Authenticated save of a server-owned result ID/revision, not an arbitrary browser-supplied plan body. Return persistent `plan_id`. |
| `GET /api/plans/{plan_id}` | Proposed in context | Owner-only read of saved snapshot; 404 for absent or unauthorized plan. |
| `GET /api/plans` | Proposed extension | Owner-only saved-plan list for a future My Trips page. |
| `POST /api/checkout` | Optional proposal/context | Authenticated mock confirmation using plan ID, revision and idempotency key; no money or real reservations. |
| `GET /api/receipts/{receipt_id}` | Optional extension | Owner-only digital receipt marked DEMO / NO PAYMENT COLLECTED. |

Keep proposed routes documented separately from generated current OpenAPI. If only the three current endpoints are available, hide saved trips and checkout actions or label them as unavailable prototype previews.

## Job lifecycle, accurate loading and resume

```ts
type Stage = 'queued' | 'catalog' | 'weather' | 'options' | 'itinerary' | 'costs';
type JobStatus = 'queued' | 'running' | 'succeeded' | 'failed' | 'cancelled';
type PlanJob = {
  job_id: string; status: JobStatus; stage: Stage;
  created_at: string; updated_at: string;
  completed_stages: Stage[];
  result_id?: string; // only after validated success
  error?: { code: string; message: string; retryable: boolean };
};
```

Store job metadata durably, execute bounded agent work in a worker, and expose only safe stage names. Poll at the server-advised interval (initial proposal: two seconds), pause when the document is hidden, and stop on success/failure/cancellation. Reconnect by job ID after reload. Client request timeout means “connection interrupted,” not “the job failed.” A retry of a network-interrupted creation request reuses an idempotency key; an intentional new plan gets a new one. Do not log prompts or personal itinerary data to the user-visible progress feed. Percent completion is absent unless the server can calculate it meaningfully.

For the initial local sample, use one request and a loading message. The full job lifecycle is justified only when LLM/external calls create real latency and retry needs; implementing a queue just for the current arithmetic would add unnecessary complexity.

## Target result schema: preserve provenance and units

```ts
type Money = { amount_minor: number; currency: 'PKR' }; // integer paisa
type Provenance = {
  source_type: 'sample' | 'curated' | 'provider';
  source_url?: string; observed_at: string; valid_until?: string;
};
type PlanResult = {
  id: string; revision: number; schema_version: 1;
  mode: 'sample' | 'assisted'; created_at: string;
  request: TripRequest;
  origin: { id: string; name: string }; // Islamabad until other routes exist
  rooms: number; nights: number;
  stay: { catalog_id: string; name: string; unit: 'room_night'; price: Money; provenance: Provenance };
  transport: { catalog_id: string; name: string; unit: 'person_return'; price: Money; provenance: Provenance };
  days: { date: string; items: { catalog_id: string; title: string; start_time?: string; duration_minutes?: number; price: Money; provenance: Provenance }[] }[];
  weather: {
    status: 'available' | 'partial' | 'unavailable' | 'outside_forecast_range';
    source?: string; fetched_at?: string;
    days: { date: string; code: number; low_c: number; high_c: number; precipitation_probability?: number }[];
  };
  costs: { category: string; quantity: number; unit: string; unit_price: Money; subtotal: Money; estimated: boolean }[];
  total: Money; budget: Money; remaining: Money; within_budget: boolean;
  exclusions: string[];
  warnings: { code: string; message: string }[];
};
```

This is a future schema, not today's response. Use a versioned frontend adapter when adopting it. Current prototype amounts are integer rupees; never silently reinterpret them as paisa. Item timing is optional because the current catalog has no route durations or opening hours. Do not draw a precise timetable from guessed times.

Room occupancy must come from catalog capacity in the real system. Current two-person room assumption remains explicitly visible until then. Nights equal end minus start; itinerary includes both arrival and departure dates. Meals have an explicit per-person/per-day allowance. Distinguish estimates, exclusions, taxes and fees; any unknown required component should appear as an exclusion/unknown, not zero. An over-budget result stays visible with an explanation; the UI offers editing inputs or validated lower-cost alternatives, not an unsupported “guaranteed within budget” promise.

## Agent and provider boundaries

| Component | Server responsibility | Data exposed to UI |
|---|---|---|
| Orchestrator | Validate input, snapshot catalog, manage bounded retries and stages | Job status and validated result only |
| Accommodation/transport | Filter database inventory by destination, capacity, budget and available dates | Real catalog IDs, units, source freshness; availability unknown when unverified |
| Weather | Query provider for supported dates; distinguish provider outage from future dates beyond its range | Daily forecast only where available, source and timestamp |
| Activities | Use weather signals when present; avoid claims of weather adaptation when unavailable | Catalog activities plus reason for substitutions, if any |
| Itinerary LLM | Receive allowlisted records, output JSON; parse and validate schema and every referenced ID | Sanitized text and approved IDs, never raw model HTML |
| Cost estimation | Recalculate from server catalog snapshot and explicit quantities after itinerary validation | Deterministic breakdown, totals and exclusions |
| Payment/invoice | Optional mock confirmation; create immutable receipt snapshot | Demo receipt and no-payment statement |

Reject unknown IDs, cross-destination activities, missing days and fabricated price fields from the model. Allow a bounded repair attempt, then fail with a clear retry option or use an explicitly identified deterministic fallback. A fallback must not be described as an AI-generated result. Provider failure can produce a result with warnings if essential catalog data remains usable; do not silently fabricate weather or fill missing inventory.

## Firestore, authentication and secrets

- Firestore catalog collections: `destinations`, `hotels`, `transport`, `activities`; immutable `plan_results` snapshots and owner-scoped `saved_plans`, `plan_jobs`, optional `receipts`.
- Firebase Admin credentials and Gemini key live only on the backend. They never use a `NEXT_PUBLIC_` variable and never enter HTML, browser logs or committed files.
- Use Firebase Authentication ID tokens for save/list/read/mock checkout. FastAPI verifies token and ownership on every request. Browser-supplied user IDs are not authoritative. Backend Admin access bypasses client rules, so server authorization is mandatory.
- Keep catalog reads public only if intentionally designed; deny direct browser writes. Do not ship Firestore test-mode rules. Auth is a planned prerequisite for persistent personal trips, not a currently implemented feature.
- For guest job resume, either use a secure anonymous session identity with owner checks or an unguessable job capability that is never exposed through analytics/referrer logs. A predictable job ID is not authorization.
- Same-origin proxy is the default. If the deployment instead calls FastAPI cross-origin with bearer tokens, explicitly allow the deployed frontend origin and `Authorization` header. Today's CORS settings allow port 3000 and `Content-Type` only; do not copy them unchanged for a new deployment.
- Define a configurable server business timezone for “today” and date-only validation; current `date.today()` depends on the host timezone. Frontend hints cannot be the final authority.

## Frontend failure contract

Proposed standard envelope: `{error: {code, message, fields?: Record<string,string>, retryable, request_id}}`. Adapt existing FastAPI 422 `detail` arrays until the server changes.

| Outcome | UI response |
|---|---|
| 422 | Preserve all input; show field errors linked with `aria-describedby`; focus error summary. |
| 401 | Preserve plan draft; sign-in prompt for save; retry after successful authentication. |
| 404 | “Plan not found or no longer available”; link back to planner without exposing ownership. |
| 409 | Saved/checkout revision changed; reload current version and require review. |
| 429 | Respect `Retry-After`; keep inputs; never create a retry storm. |
| 502/503 or network loss | State temporary unavailability; provide safe retry; retain draft/job ID. |
| Job failed | Show stage-independent useful message and explicit regenerate action; do not expose stack traces. |
| No viable inventory | Explain which requirement cannot be met; propose changing dates/destination/budget, not fabricated choices. |
| Weather missing | Show “Forecast unavailable for these dates”; retain travel result and practical caveat. |
| Over budget | Show exact positive shortfall in text as well as color; retain breakdown. |

Never trust a client-submitted total at save or mock checkout. Repeated confirmation with the same idempotency key returns the same receipt. A receipt states that no supplier booking or payment occurred; no real card/payment details are collected.

## Implementation handoff and verification gates

1. Build reusable UI against the current contract plus fixtures for proposed states. Make fixtures visibly labeled, separate from API-backed results.
2. Add versioned result schemas and catalog IDs before Gemini. Validate model JSON and inventory allowlists server-side; test hallucinated IDs and edited prices.
3. Add live weather with provenance and unavailable/partial/out-of-range coverage. Test that missing weather never renders invented temperatures.
4. Add durable jobs only with orchestration; test disconnect/resume, idempotent create, cancellation races and worker restart.
5. Add authentication and save/retrieve with ownership tests before enabling saved-trip navigation. Optional mock checkout follows with duplicate-submit/revision tests.
6. Integration coverage: five destinations, valid and invalid dates, group/room cost arithmetic, zero-cost activities, low budget, unavailable inventory, API errors and frontend draft preservation. Verify result sum equals line items and every result ID comes from the catalog snapshot.

Simple explanation: frontend sirf user ka input aur result dikhayega. Backend data check karega, agents ko chalayega aur final budget calculate karega. AI apni taraf se hotel ya price nahi bana sakti. Save aur mock receipt tab enable honge jab backend aur login ready hon.
