> Costing connection implemented: see [real price tiers and saved quoted plans](real-costing-plans.md). Meal/local-transfer services and explicit whole-trip package coverage are now supported. Earlier next-step notes below describe the initial admin-panel increment.

# Protected supplier quote desk — 15 November 2026

Open http://localhost:3001/admin/quotes after signing in with the original verified Google account. That account was granted an explicit server-side role. Other signed-in accounts, including the separate password-reset test account, are not administrators. A Supplier admin link appears for an authorized account. Browser role flags/emails are not accepted as authorization: every admin API request verifies the Firebase ID token and reads the server-controlled admin_roles document for that UID. Role revocation takes effect on the next request. Firestore client rules must continue denying direct browser writes; only the backend Admin credential accesses these records.

## Enter a real quote

1. Choose hotel, independently priced outward/return transport, or activity/admission; select an existing reviewed reference and destination.
2. Enter exact travel/visit dates, adult group quantity, visitor category, and hotel room quantity/type or departure city. Current scope is adult-only, whole-group PKR amounts; do not repurpose quotes for children, different dates, occupancy or currencies.
3. Record actual availability. Unknown/on-request/unavailable records may be retained as drafts, but cannot be published as available prices.
4. Enter the supplier display amount and each compulsory tax/fee. Mark a charge included or additional. Included charges are not added twice. Enter outward and return fares independently; one fare is never doubled. Leave unknown amounts blank. Zero is an explicit supplier-confirmed amount, not the default.
5. Record the supplier reference, source HTTPS URL, actual evidence text/confirmation, inclusions, exclusions and relevant cancellation/payment terms. Do not paste customer personal/payment information. Evidence is private to administrators and hashed upon review. This is human supplier review, not an automatic availability guarantee.
6. Record observed-at and actual supplier expiry with local timestamps. The original supplier expiry is preserved. Effective eligibility ends at the earlier of that expiry and 24 hours after observation; the desk shows the recheck deadline separately.
7. Save draft, then attest actual review and publish. The server recalculates and validates all charges, scope, evidence, availability and deadlines. Draft edits invalidate publication and require review again. Changing scope in the form clears pricing/availability/evidence instead of reusing an old quote.
8. Revoke stale/withdrawn supplier confirmation with a meaningful reason. Expired or revoked quotes are excluded from the matching endpoint, without deleting audit history. Refresh registry to see current effective status.

## Storage and API

Real Firestore supplier_quotes holds current revisions. An immutable events subcollection stores each create/edit/publish/revoke snapshot and actor UID. Revision checks prevent lost concurrent edits; idempotency keys prevent duplicate create retries. Lists and history are bounded/paged. Storage failures return errors instead of falling back to assumed prices. All admin responses are no-store.

GET /api/admin/me, /references, /quotes; POST /api/admin/quotes; POST /api/admin/quotes/{id}/edit and /review; GET /api/admin/quotes/{id}/history. There is deliberately no public role-grant or permanent audit-delete endpoint.

Operator role setup uses the server credential only: python -m scripts.admin_access --email YOUR_ACCOUNT --action grant (or revoke). Grants require an enabled, verified Firebase account. Service-account credentials must remain private and out of the frontend/repository.

POST /api/real/supplier-quotes/match is an authenticated exact-scope component lookup. It excludes draft/unavailable/expired/revoked entries, requires explicit adult-only confirmation and matches listing, destination, category, dates, people, visitor category and rooms/type or origin. It returns supplier component breakdowns without private evidence. It always leaves full trip total and within-budget unknown. Matching does not reserve inventory.

## Verification

31 backend tests (admin, existing supplier quote rules and real-mode/saved-trip boundaries), 37 frontend tests and production build passed. Actual Firestore transaction checks used an isolated QA collection for create/edit/publish/match/revoke, included taxes, retries, revision conflicts, unpublication on edit and six audit revisions. Those synthetic priced records were never production quotes and were removed.

A real Firebase browser test used temporary admin and regular accounts: unknown-price draft save/reload/reopen, publication rejection, visible audit, group-scope change clearing prior price before save, regular-user 403, signed-out 401 and 390px layout passed. Only a draft with unknown amounts was written in the production collection during that check; it and its temporary roles/users were removed. Screenshots: design/admin-quotes; evidence: admin-quotes-browser.json and admin-quote-transactions.json. No native Windows screen capture was used.

Live Gemini/weather, Google provider availability and saved-trip save/reopen/edit-resave/cross-tab/owner-isolation checks passed. Actual Google account data remains intact. No invented live supplier quote, booking or payment was created.

## Remaining business work

Enter genuine supplier confirmations before publishing any prices. Complete three-plan generation and the full costing UI still need to consume these components, add verified activities/meals/local transfers and preserve quote revisions/expiry in itinerary snapshots. The current planner continues reporting incomplete total; this panel does not silently enable booking, payment or a complete trip total. The existing static pricing evidence files remain unchanged.
