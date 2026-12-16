# G5: quote review, approval and manual request tracking

Implemented 18 November 2026. This is the manual-request part of G5, not supplier API booking or merchant payment execution. The seven existing Gemini travel agents remain unchanged; no eighth Booking Coordinator model loop is claimed.

## Use it

1. An administrator records and publishes genuine exact-date/group supplier quotes at `/admin/quotes`. Include all taxes, independent return fares and required meals/transfers/activities. Record **actual booking conditions, payment conditions and cancellation/refund conditions**, then attest that the supplier confirmed those terms for the quoted scope. Changing quote fields clears the terms attestation. A mathematical costing may be complete while booking terms remain incomplete; approval is blocked in that case.
2. A signed-in customer selects an available Economy, Standard or Premium plan in manual comparison or the AI agent result. Choose **Review quote for a manual booking request**. Saved quoted plans also retain their canonical result-set reference and can enter review after reopening.
3. The review displays exact dates, travellers, rooms, departure city, itemized supplier charges, expiry and terms. The customer must explicitly accept scope/amount, supplier conditions and the manual-request notice. **Approve** and **Submit manual booking request** are separate actions. Opening a page, preparing a review or running an agent does neither.
4. `/booking-requests` shows private requests, individual suppliers, references and public history. Refresh/reload reopens the same persisted record. Staff do not automatically receive an email and the site does not contact suppliers. Staff must check the desk.
5. A server-authorized administrator opens `/admin/booking-requests`, makes actual supplier contact outside Roamify and records the response time, supplier reference, HTTPS evidence/source, private evidence text and optional customer-visible note. Mark a final reservation only when the supplier actually acknowledged the **exact approved scope, amount and terms**, and every supplier condition for confirmation is satisfied. Availability or an unpaid conditional promise is insufficient.
6. The customer sees **Some supplier confirmations recorded — trip incomplete** until every required component has a final acknowledgement. Even then the label is **All supplier confirmations recorded (manual)**, with supplier references. These are staff-recorded facts, not live supplier API confirmations. No paid invoice, ticket/voucher, charge or refund is generated.
7. Withdrawal immediately closes only pending, uncontacted components. Contacted/confirmed components keep the request in **Cancellation requested — supplier resolution pending** until actual supplier cancellation/unavailability is recorded. Supplier refund conditions apply; no refund is implied. If terms change, resolve the existing request before submitting a freshly reviewed replacement for the same trip scope. Confirmations never silently move to a differently priced request.

## Safety and storage

- All customer routes require real signed-in ownership; staff routes check the existing Firestore admin role on every request. Browser Firestore reads/writes remain denied by existing rules. No new credential is required for in-app tracking.
- `booking_reviews`: immutable canonical request/selected-tier snapshot, policy notices and SHA-256 review fingerprint, versioned approval and submission pointer. `booking_requests`: owner-private status and per-component supplier facts. `booking_intents`: transactional per-owner/trip-scope gate to prevent parallel requests. Review/request `events` subcollections preserve an append-only audit trail.
- Browser payloads contain IDs, the exact review hash, expected revision and explicit decisions/evidence. They cannot supply payable amounts, owner IDs, arbitrary states or confirmation totals. Three consent flags are mandatory for approval; four staff attestations are mandatory for final reservation records.
- Creating a review, approving and submitting re-read the current supplier quotes within a transaction, verifying publication/revision, evidence and full quote fingerprints, exact scope, integer totals and deadlines. Changed/expired/revoked quotes invalidate approval. No guessed or silently adjusted price is substituted.
- Review creation has an owner-scoped retry key; approval/submission retries are idempotent. Supplier updates use expected revisions and replay detection. Concurrent customer cancellation and staff confirmation conflict/retry transactionally; cancellation prevents new confirmations.
- If a response arrives after quote validity changes, preserve its reference/evidence as **requires review**, without claiming confirmation. Already recorded final reservations survive later quote expiry as historical facts; they still require actual cancellation/reconciliation.
- History uses reverse-revision document IDs and the default ascending name index; no new index deployment is required. Latest 50 events are displayed, older records remain stored. Private evidence and actor UID are excluded from customer event responses. Lists show persisted status; opening a record rechecks quote validity.
- Owner-scoped mounted UI cancels requests on account change and discards late responses. Only a retry nonce is kept in session storage; approval, amounts and booking records are not trusted from browser storage. Customer detail/history poll every 10 seconds. History events newer than the displayed record revision wait for the next refresh to prevent a contradictory partial snapshot.
- No supplier communications, supplier reservation API writes, merchant calls, payment collection, automatic invoicing or fake production quotes were introduced.

## API

Customer prefix `/api/real`:

- `POST /booking-reviews` (`Idempotency-Key`, canonical result-set ID and tier); `GET /booking-reviews/{id}`.
- `POST /booking-reviews/{id}/approve`; `POST /booking-reviews/{id}/submit`.
- `GET /booking-requests` (paginated), `GET /booking-requests/{id}`, `GET /booking-requests/{id}/events`.
- `POST /booking-requests/{id}/withdraw`.

Staff prefix `/api/admin`:

- `GET /booking-requests`, `GET /booking-requests/{id}`, `GET /booking-requests/{id}/events`.
- `POST /booking-requests/{id}/supplier-update`.

All records use the existing server Firestore client and existing authentication. `/api/real/capabilities` separately exposes `manual_booking_requests: true`, while automatic `bookings`, `supplier_api_reservations` and `payments` remain false. Private routes retain no-store response headers. Server errors do not return raw storage exceptions or secrets.

## Verification

- 47 current-mode backend tests cover G5 schema/consent/state rules, canonical costing, quote administration, private saved trips, G4 recovery and native tool-agent behavior. An additional 26 historical auth/assistant/weather/pricing tests pass in their required **sample test process only**; 11 emulator integration tests intentionally skip. The running website stays in real mode.
- 45 frontend tests pass, including explicit three-checkbox approval, amount-free decision payloads, separate submission, incomplete-term blocking, partial supplier status and cancellation wording.
- `python -m scripts.verify_g5_transactions`: actual Firestore transaction tests in uniquely prefixed QA collections. Genuine supplier contact is **not** performed. Explicit synthetic offers exercise approval/submit idempotency, active-trip gate, cross-owner denial, required reservation conditions, partial/final status, private audit, admin authorization, changed/expired quotes, preserved old reservations, stale acknowledgements and supplier cancellation. Only those QA collections are removed afterward. Evidence: [transaction checks](g5-transactions.json).
- `node scripts/verify_g5_browser.mjs`: headless Edge, actual disposable verified Firebase identities/roles, actual empty production quote response, actual private save/reopen/edit/resave. Positive approval/tracking/desk interactions use explicitly synthetic browser contracts from the isolated transaction run; no production booking is created. Checks reload, regular-user admin denial, mobile width and print visibility. No Windows capture/yellow border. Evidence: [browser checks](g5-browser.json), screenshots under `Docs/design/g5/`.
- Existing real-mode browser checks passed again: live Gemini brief extraction, available/partial Open-Meteo, real authentication configuration including Google provider, real-only pages and blocked simulated payment. The existing customer's Google link remains verified and the original two saved trips remain present; the customer's credentials/account/trips were not modified. This is a metadata check, not a new interactive Google OAuth login. [Account check](g5-google-regression.json).
- Production build passes after acknowledging the build tool reminder. Package audit reported 4 high and 1 moderate dependency advisories (Firebase/Firestore/grpc chain and Next.js). No dependency downgrade or unrelated authentication migration was attempted. Review and remediate these before public deployment; passing this feature's tests is not production security sign-off.

## Still required for full G5

Actual fresh supplier quotes with complete terms, operational staff who handle manual requests, provider-specific availability/hold/reservation adapters and access, merchant onboarding and signed webhook verification, approved transaction sequencing, external timeout/partial-failure reconciliation and refunds, official receipts/vouchers, and deployment/operations acceptance. A source catalog or Gemini response cannot replace a supplier's reservation acknowledgement.


## Real-API localhost browser follow-up — 18 November 2026

The later `python -u -m scripts.run_g5_live_check` run strengthens the earlier synthetic-response UI checks: actual browser requests are transparently forwarded to a separate localhost API on port 8002, which uses the same G5 route/repository code and real Firebase verification/Firestore transactions. No API responses are fabricated. Supplier offers remain explicitly **synthetic**, in uniquely prefixed QA collections; there is no actual supplier contact, reservation or payment. The normal customer site remains on port 3001, and production offers/customer trips are untouched.

The test verifies three real canonical tier totals, exact review, explicit acknowledgement/approval without implicit submission, separate pending request creation, reload persistence, regular-user admin denial, cross-owner denial, manual contact remaining pending, one supplier acknowledgement remaining partial, cancellation staying pending for an acknowledged supplier, late confirmation rejected after cancellation (409), supplier cancellation evidence closing the request, cancellation surviving reload, private evidence excluded from customer history, mobile/print output and reopening an actual saved quoted plan with its review link. The runner owns and stops only its temporary QA server, removes only its prefixed collections, then removes its disposable test accounts/roles. A private cleanup manifest allows recovery after interruption.

Browser verification found a refresh gap that briefly hid the review/request. The UI now retains the same record while revalidating, disables decisions until revalidation completes, immediately displays the mutation's authoritative response, prevents overlapping polls and drops the record on route/account changes. A delayed-refresh/signout frontend test covers the fix.

Evidence: [real-API browser checks](g5-live-browser.json), [local screenshot walkthrough](design/g5-live/walkthrough.html), [cancellation print PDF](design/g5-live/g5-cancellation-print.pdf). These are verification artifacts, not customer booking vouchers. Live Gemini brief, Open-Meteo, cloud authentication configuration and the original customer's Google link/two saved trips were checked separately; this does not claim a fresh interactive Google OAuth login.
