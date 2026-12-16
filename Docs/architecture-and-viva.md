# Roamify architecture and viva notes

## Runtime architecture

```mermaid
flowchart LR
 U[Browser: eight modules + account pages] --> N[Next.js same-origin proxy]
 N --> A[FastAPI: validation and verified Firebase identity]
 A --> AS[Assistant: brief extraction / approved fact selection]
 AS --> G[Gemini]
 A --> Q[(Firestore job queue)]
 W[Separate Python worker] --> Q
 W --> O[Planning orchestrator]
 O --> C[Immutable catalog snapshot]
 O --> WX[Open-Meteo forecast cache]
 O --> G
 O --> P[Validated immutable plan + server costing]
 P --> F[(Firestore results)]
 A --> F
 A --> S[(Owner-scoped saved pointers)]
 A --> R[(Immutable demo receipts)]
```

## Generation and recovery

```mermaid
sequenceDiagram
 actor User
 participant UI as Next.js UI
 participant API as FastAPI
 participant DB as Firestore
 participant Worker
 participant AI as Gemini / Weather
 User->>UI: Review natural-language brief; Build
 UI->>API: POST job + bearer + retry key
 API->>DB: Atomic job/key + admission gate
 API-->>UI: Owner job ID
 Worker->>DB: Transactional claim + nonce / 20s lease
 Worker->>AI: Bounded candidates + dated forecasts
 loop Every 5 seconds while working
 Worker->>DB: Fenced lease heartbeat
 end
 Worker->>DB: Atomic result + succeeded state (valid nonce)
 UI->>API: Poll existing owner job (reload resumes ID)
 API-->>UI: Result reference
 UI->>API: Read result, save by ID/revision
 Note over Worker,DB: Killed worker: natural lease expiry permits takeover. Old nonce cannot publish.
 Note over API,DB: Cancellation is terminal and fences completion; an already-sent provider call can finish.
```

## Database relationships

```mermaid
erDiagram
 USER ||--o{ SAVED_PLAN : owns
 USER ||--o{ DEMO_RECEIPT : owns
 USER ||--o{ PLAN_JOB : owns
 PLAN_JOB o|--o| PLAN_RESULT : publishes
 SAVED_PLAN }o--|| PLAN_RESULT : references
 DEMO_RECEIPT }o--|| PLAN_RESULT : retains
 CATALOG_REVISION ||--o{ PLAN_RESULT : provenance
```

Collection layout: `plan_results/{id}`, `plan_jobs/{id}`, `users/{sha256(uid)}/saved_plans/{id}`, `users/{sha256(uid)}/demo_receipts/{id}`, `idempotency_keys/{hash}`, `job_admission/{hash}`, and catalog revision records. Private ownership is enforced by Admin-backed API code; Firestore client rules deny direct access. Receipts copy the original plan. Saved pointers and receipt references protect historical results from cleanup.

## Viva questions

- **Why multiple agents?** Focused Python modules separate hotel ranking, transport ranking, activity eligibility, forecast handling, itinerary arrangement and exact costing. They are not independent autonomous LLMs. One orchestrator coordinates them.
- **What does Gemini do?** It arranges bounded approved candidate IDs, extracts reviewed natural-language briefs, and selects relevant approved facts for Q&A. It does not establish prices, availability, bookings or payment success.
- **Why server costing?** Whole-PKR integer arithmetic and catalog capacities prevent client/model price tampering. Room count is rounded up for group capacity. Transport is per-person return fare; activities/meals use dated quantities.
- **How is weather used?** Date-specific forecasts drive explicit demo eligibility policy. Missing/out-of-range forecasts stay uncertain. Forecasts never prove road safety or supplier opening.
- **How do you handle AI failure?** Validated deterministic fallback is visibly labelled. Assistant extraction/Q&A returns safe retry errors instead of inventing answers.
- **How does recovery work?** Durable job state, bounded attempts/deadline, renewable lease nonce and transactional publication. Reconnect reuses a pending owner job ID.
- **How are trips private?** Firebase ID-token verification, owner UID derived from token, anonymous temporary results, signed-in saving, indistinguishable cross-owner 404 responses and client-state clearing on account changes.
- **What is immutable?** Published result snapshots and demo receipts. Refresh/replanning creates a new result; current catalog/forecast changes cannot rewrite a saved trip.
- **Are payments real?** No. Demo acknowledgement produces a stored receipt labelled no money collected/no supplier booking. Real gateways/webhooks/reconciliation are separate scope.
- **What remains limited?** Fictional demo inventory, incomplete reviewed supplier quotes, local Firebase setup, provider availability, process-local assistant admission, and complete supplier/API access. Local browser/mobile/print acceptance has passed. Cloud deployment is not claimed.

## Demo sequence

Start `Start-Roamify.cmd`; open Planner. Describe a complete future trip in Roman Urdu, review dates/group budget and build. Explain ranked choices and forecast caveats. Ask about the original itinerary cost. Sign in to a local test account, save, reopen the same snapshot, then Payments acknowledgement → demo receipt → Invoicing PDF download/print. Demonstrate owner denial and worker recovery using documented test evidence, rather than modifying live user records during viva.
