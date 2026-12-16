> Latest completed check: Firebase now confirms a successful sign-in after the test account’s latest password reset. New-password login is verified without reading the password. The enabled Google account and its two saved trips remain intact; live saved-trip regression and Gemini/weather checks pass. Earlier pending-login notes below are historical.

> Current follow-up: the real Gmail verification email was received and applied, and the fresh reset email was received and used. Firebase confirms the password changed; the original test password was rejected. The previously observed send restriction did not recur on these controlled requests. New-password interactive login has not been observed; the user keeps that password private. See firebase-inbox-check.json.

# Email verification and password recovery — 15 November 2026

## Implemented

The cloud account page displays Firebase emailVerified status. Unverified members can explicitly send a verification email and refresh verification after opening the link. Refresh reloads the actual Firebase user and forces a fresh ID token; clicking a button does not set verification locally. Google users retain their actual provider-verified state. Email verification is informational for the existing saved-requirements feature: no new restriction silently blocks existing accounts.

The signed-out login page has Forgot password?, email input, generic account-independent success wording, readable error states and a 60-second resend cooldown. Firebase sends the reset email; the browser never stores a password or privileged credential. Unregistered-account errors are normalized without claiming an account exists. A successful request only says an email was requested, not delivered.

/account-action implements secure verification/reset code handling. It checks codes with the configured Firebase project, requires explicit verification confirmation, validates matching reset passwords with minimum eight characters, respects Firebase password policy, rejects invalid/expired/used codes, and signs out the current local session after password reset. Action codes are removed from the address bar after parsing and kept only in component memory. The page is noindex/no-referrer and never accepts an external continue URL or project key from the URL.

## Normal email links versus custom page

By default, SDK emails use Firebase's hosted action handler and return to the app's /login continuation. This works without changing Firebase templates. The Roamify /account-action handler is ready for a custom template action URL: Firebase Console → Authentication → Templates → edit the action URL for verification/password reset. Use the deployed HTTPS domain followed by /account-action for public launch; do not put localhost in public production emails. See https://firebase.google.com/docs/auth/custom-email-handler and https://firebase.google.com/docs/auth/web/manage-users.

## Verification and remaining external limit

35 frontend tests and production build passed. Actual Firebase Admin-generated verification/reset action codes were applied in the browser to a disposable example.test account. Verified-status refresh, successful new-password login, rejection of the previous password and used/invalid reset links passed. The disposable account, passwords and private action links were removed. Evidence: account-security-browser.json. This confirms real provider action-code processing, not inbox receipt.

The live SDK verification-email request returned HTTP 400 TOO_MANY_ATTEMPTS_TRY_LATER. An additional diagnostic attempt returned the same code; further email-send retries were stopped. Reset-email sending was not live-confirmed. The code indicates Firebase rate/abuse protection; this does not establish that a daily billing quota was reached or that an upgrade is required. The exact limit/reset time was not determined. Firebase guidance: https://firebase.google.com/docs/reference/rest/auth/ and https://firebase.google.com/docs/auth/limits. Delivery to a real inbox remains unverified. After the provider restriction clears, one controlled mailbox test is still required for both verification and reset emails. No email was sent to the user's personal inbox by these tests.

Existing live saved-trip save/reload/reopen/edit/resave, cross-tab cloud identity persistence, second-account isolation and mobile checks passed. Actual Gemini extraction, live weather, Google-provider availability and all prior real-mode pages passed. The user's Google account and saved trips were retained.

Reproduction: python -m scripts.account_security_check prepare, then node scripts/verify_account_security.mjs --codes-only. The script deletes its disposable account and private fixtures in finally. Omit --codes-only only for an intentional email-send acceptance check; it makes real Firebase email requests to a reserved test address and does not prove inbox delivery.

## Controlled real-inbox follow-up

A single verification email request to a user-authorized Gmail plus-alias was accepted by Firebase with HTTP 200. The previous TOO_MANY_ATTEMPTS response was not reproduced for that request. Sender configuration was read-only checked: default Firebase sender, both templates present, email/password enabled and localhost authorized. No billing, quotas, provider configuration or existing Google credentials were changed. Inbox receipt/link completion and the subsequent reset email are pending user interaction. See firebase-email-config-check.json and firebase-inbox-check.json for current evidence.

## Completed inbox reset and preservation checks

The user confirmed receipt/application of the verification email and the fresh password reset email after reporting an earlier expired/error link. Firebase independently reports emailVerified=true and passwordUpdatedAt later than the reset baseline. One negative login using the original disposable password returned an invalid-credentials error. The newly chosen password was never requested, read or stored. Its interactive sign-in remains a user-side check. The original generated password was removed from the private test manifest. The isolated alias account remains available for the user to test login.

The existing Google account remains enabled, Google cloud provider configuration is active and both original saved trip records remain present, matching the pre-test baseline. Unsigned saved-trip access returns 401. Local servers were found stopped and restarted; localhost is running. No fresh interactive Google OAuth session was performed in this follow-up.
