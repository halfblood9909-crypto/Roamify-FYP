# M4 login and saved trips

11 November 2026 · Implemented and verified with local Firebase Auth + Firestore

## User flow

The existing eight travel modules remain available. Two supporting pages were added: `/login` and `/saved-trips`, linked from the shared account navigation. A guest can generate a trip, create an account linked to that anonymous identity, save the server snapshot, sign out, sign in again and reopen the same trip. Opening a saved trip does not call Gemini, refetch weather, read current catalog prices or change the saved total.

The running workstation uses **explicit local demo accounts** on Auth port 9099 and Firestore port 8080. UI labels distinguish this from live-cloud login. A real Firebase cloud project, credentials and enabled sign-in providers were not fabricated or deployed. The same code supports cloud configuration when supplied.

## Backend contracts

| Endpoint | Access | Behaviour |
|---|---|---|
| `GET /api/v2/auth/config` | Public | Enabled/mode and public Firebase web settings only; never provider/Admin secrets |
| `GET /api/v2/auth/me` | Verified token | Current UID and anonymous flag |
| `POST /api/v2/results` | Verified guest or signed-in | Validate a trip, generate with existing M3 pipeline and publish an immutable owner-scoped result; requires retry key |
| `GET /api/v2/results/{id}` | Result owner | Read unexpired original snapshot; absent/expired/other owner → identical 404 |
| `POST /api/v2/saved-plans` | Signed-in, non-anonymous | Accept server result ID/revision and optional plain title; never a browser itinerary, price or owner |
| `GET /api/v2/saved-plans` | Signed-in owner | Cursor-paginated list, default 10/max 20 |
| `GET /api/v2/saved-plans/{id}` | Signed-in owner | Original saved snapshot, suitable for reopening even after trip dates pass |
| `DELETE /api/v2/saved-plans/{id}` | Signed-in owner | Remove saved pointer; retain eligible snapshot for seven days, preserve receipt references |

Private routes and account configuration return `Cache-Control: no-store`. Bearer Authorization and retry-key headers pass through the existing same-origin Next.js proxy. Public `/api/plan`, destinations, catalog and standalone-weather contracts remain operational without login.

`Backend/security/identity.py` uses Firebase Admin token verification with revocation checks. UID comes only from the verified token. Explicit expiry/issued-at/project/issuer/subject checks apply in local and cloud modes; malformed, expired, disabled or revoked identity is rejected. This also closes the Auth emulator's looser token-expiry behaviour discovered by the integration test. Emulator mode is restricted to paired loopback emulators and a `demo-` project, never mixed with cloud identity/storage. Whitespace-altered emulator endpoints fail configuration validation instead of producing SDK/config disagreement.

The Auth emulator deliberately uses development tokens and is not a production security boundary. Cloud mode relies on Firebase signature verification and server-side credentials; its live deployment has not been verified here. Official guidance: [token verification](https://firebase.google.com/docs/auth/admin/verify-id-tokens), [Auth emulator](https://firebase.google.com/docs/emulator-suite/connect_auth), [anonymous account linking](https://firebase.google.com/docs/auth/web/anonymous-auth).

## Storage and retry safety

`plan_results/{random-id}` stores owner UID, original validated plan JSON, its SHA-256 content revision, creation/expiry times, saved state and receipt-reference count. No browser-submitted plan is imported. The result must match the server request before publication. Personal saved pointers live at `users/{uid-hash}/saved_plans/{deterministic-id}`; API list/read paths derive the owner from identity, not URL/body claims. Browser Firestore rules continue denying all direct access. Server SDKs bypass those rules, so API ownership checks and restricted cloud IAM remain necessary.

Generation reserves an owner/operation-scoped idempotency key transactionally. Identical retries return the original result without another provider call. Different bodies conflict. Concurrent pending retries receive 409; a 90-second reservation lease and attempt fence prevent stale publication after a retry takes over. Publication of the result and completed key is atomic. This is synchronous retry safety, not a durable M5 job/worker.

Save transactions validate ownership, expiry and expected revision, create one deterministic pointer, remove transient expiry and record the retry key. Duplicate saves return the same saved ID. A delayed old save retry does not resurrect a pointer removed afterward; Undo uses a fresh key. Saved titles are bounded plain text. Cursor scope includes the verified owner and a valid saved document anchor.

Anonymous unsaved results expire after 24 hours; signed-in unsaved results after seven days. Saving removes expiry atomically. Removing a saved pointer restores a seven-day expiry unless receipt references require retention. Idempotency records logically expire after 48 hours. `python -m Backend.cleanup_results` is a bounded dry-run by default; `--apply` is an explicit operator action. Cleanup rechecks expiry, saved state, actual saved pointer and receipt references in a transaction before deleting. No automatic cleanup schedule or production TTL policy was deployed.

Reading stored results checks ownership, expiry and content revision, then returns the original server snapshot. It intentionally does not apply today's departure-date validation or current pricing policy to historical saved plans. New generation uses current validation/data. Snapshot payload fields are excluded from Firestore indexing; saved lists query an owner-specific subcollection ordered by save time, so no cross-user query or composite owner index is required.

## Frontend and privacy

The official Firebase browser SDK provides anonymous sessions, email/password sign-in, anonymous-account linking, token refresh and sign-out. Session persistence lasts for the browser tab session; after it ends the user signs in again to retrieve server-saved trips. Passwords are sent directly to Firebase Auth (the local emulator in local mode), not stored in trip/session JSON or sent to the planning API. Local UI recommends test-only credentials.

When accounts are ready, trip generation uses the protected result endpoint and retains its server ID/revision. Network retries reuse the current request key; editing the brief or changing user creates a new scope. Saving sends only ID/revision. A legacy guest preview needs deliberate regeneration before it can be saved; client totals cannot be promoted into an authoritative snapshot.

Private preview/session hydration checks the current UID. Account change/sign-out cancels active work, ignores late responses and clears the former private plan/draft. Saved list responses are likewise owner-scoped and stale responses are ignored. The Firebase token is not copied into the trip preview session record. Opening a saved record restores the shared trip provider so all eight modules display the same original trip.

Saved pages offer remove/Undo; current preview save state updates after either action. Saved-snapshot notices retain original price/forecast dates and ask for a new generation to refresh. Payments remain disabled pending M7 confirmation/receipt services; their readiness copy now acknowledges working account saving.

## Local launch and persistence

`Start-Roamify.cmd` now starts local Auth+Firestore before the API/frontend when local saving is enabled. The launcher checks readiness and still refuses unknown port occupants. `Stop-Roamify.cmd` exports local account/database data before stopping its owned emulator tree. If export fails it leaves that database running and reports the failure. Next startup imports `.local/firestore-export`.

The export contains private local account hashes and trip data; it is ignored by Git. Keep backups if those local demo records matter. Abrupt OS shutdown/process kill is not an export guarantee. Emulator/Next child environments strip backend provider/Admin credential variables. Live cloud mode does not start local emulators.

Workstation `.env` was updated only with non-secret local account settings; the Gemini key/model and catalog mode were preserved:

```dotenv
SAVED_TRIPS_ENABLED=true
FIRESTORE_PROJECT_ID=demo-roamify
FIRESTORE_EMULATOR_HOST=127.0.0.1:8080
FIREBASE_AUTH_EMULATOR_HOST=127.0.0.1:9099
```

For live cloud later: use a real Firebase project, enable email/password and anonymous authentication, configure the public `FIREBASE_WEB_API_KEY`, provide server Application Default Credentials with restricted permissions, and leave both emulator host variables empty/unset. Deploy the rules/index configuration and verify the cloud flow before claiming it works. No payment provider is part of this setup.

## Verification

- Existing ordinary backend suite plus M4: 75 cases, 63 passing and 12 explicitly emulator-gated cases skipped in ordinary mode. The 11 M4 emulator cases and original catalog emulator case were separately exercised with actual emulators.
- M4 covers verified login, signed/anonymous permissions, owner A/B isolation, immutable/history reads, expired/disabled tokens, stale revisions, idempotent and concurrent generation, safe save conflicts, scoped pagination, remove/Undo, stale-publication fencing, storage-outage failures and cleanup reference protection.
- All 22 frontend tests passed, including protected generation/save payloads, no token in trip JSON, account-switch clearing and rejection of another owner's hydrated preview.
- Production build passed for the homepage, eight modules, login and saved-trips pages.
- Live public Gemini/weather checks passed for all five destinations with assisted generation and available forecasts; hero optimization, authoritative costs, invalid dates and shortfall responses also passed.
- Actual browser: guest trip → account linking → Save trip → saved register → open same PKR 71,000 snapshot → sign out/private clear → sign in → same saved register. No test-user password was printed or included in documentation.

Final verification: the launcher exported and restarted Auth/Firestore, API and frontend successfully. Signing in again restored the original saved PKR 71,000 trip; a subsequent normal page reload retained the signed-in account and saved card. The final saved-trips page showed one card without horizontal overflow. Responsive account/saved-trip checks were exercised, and the temporary viewport override was reset. Screenshot: `Docs/design/m4-saved-trips.png`. All eight existing modules and the independent weather check passed after restart; login and saved-trips routes returned HTTP 200. Synthetic local test accounts were used; no real-user account was created, emailed or modified. Cloud Firebase remains unconfigured and unverified.
