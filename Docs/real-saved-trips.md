# Real Firebase saved trips — 15 November 2026

Signed-in users can save destination, dates, traveller count and whole-group budget from the planner, view their saved trips and reopen them into the planner. Storage is real Firestore, verified through actual Firebase ID tokens. The Saved trips header link is available throughout the real application.

These are saved trip requirements, not complete priced itineraries or reservations. Supplier quotes remain unavailable and totals remain null. AI extracts requirements into the same editable form; weather can be fetched again after opening a trip. Historical sample results are not imported into real accounts. Expired trip dates remain readable; choose current/future dates before resaving or requesting current services.

API: POST/GET /api/real/saved-trips and GET /api/real/saved-trips/{id}. Authentication is mandatory and anonymous identities are rejected. Collections are scoped to the verified UID (hashed path); callers cannot provide an owner or price. Immutable snapshots and transactionally checked retry keys avoid duplicate saves from retries. Changed payloads with a reused key return 409. Lists use bounded 20-item pages. Missing/foreign-owner IDs return 404. Storage errors fail visibly with 503, not an empty successful list. Browser requests abort on unmount/account change; owner views remount for different users. Initial cloud session hydration does not erase form edits.

Verification: 11 backend boundary/real-mode tests, 32 existing frontend tests and production build passed. Real Firestore browser save, list after reload, reopen with original inputs, edit and resave, retry idempotency/conflict, rejection of browser totals, unauthenticated requests, second-account isolation and 390px layout passed. Temporary acceptance users and only their trip records were removed. The actual Google user's account was retained. Evidence: real-saved-trips-browser.json. Reproduce with node scripts/verify_real_saved_trips.mjs; its finally cleanup uses a restricted private acceptance-user manifest.

Actual Gemini extraction, weather responses and eleven real-mode routes also passed the integration browser check. No native screen capture or real booking/payment was performed. Existing Google login configuration is unchanged.

## Completed actual Google-browser check

The localhost verification panel completed in the user’s Google-authenticated browser. The backend accepted that Google session; actual Gemini and weather calls returned successful live results. Save, saved-list Open trip, edit/resave and reopened edited values passed. Admin readback independently confirmed both snapshots under the same Google account, original budget PKR 125,000 retained and edited budget PKR 135,000 persisted. These are clearly labelled Browser check requirements; they remain in the user account. Evidence: google-session-verification.json. This check does not confirm supplier totals or reservations.
