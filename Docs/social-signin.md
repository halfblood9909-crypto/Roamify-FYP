> Historical local test milestone. Current default is real-only; see [current availability](real-only-conversion.md). Simulated workflows described below are not active in real mode.

# Google and Apple sign-in — 15 November 2026

## Implemented

The login/Create account page now has Google and Apple buttons with separate sign-in/sign-up labels, provider icons, loading/disabled behavior and an email separator. Existing email/password registration and login remain available. Localhost uses Firebase Authentication Emulator popup flows and visibly labels them simulated; it never calls these real Google/Apple accounts.

The installed Firebase SDK uses `GoogleAuthProvider` and `OAuthProvider('apple.com')`. Registration links an existing anonymous guest with `linkWithPopup` when possible, retaining the UID and its current private trip references. Sign-in uses `signInWithPopup`. Existing-account or different-credential collisions do not silently merge identities: the user must explicitly use the correct sign-in method. Google account selection is requested; Apple requests email only and keeps the provider-returned email, including a private relay address.

Backend authorization still accepts only verified Firebase ID tokens. OAuth access tokens, provider secrets and Apple private keys are not sent to the planning API. Popup cancellation/blocked popup, unauthorized domain, provider-disabled and account-collision errors have readable messages; no false success is shown. Successful social registration forces an ID-token refresh before finishing.

## Local versus real provider access

GET `/api/v2/auth/config` returns safe `social_providers` flags. Local mode enables both simulated providers and sets `demo: true`. Cloud defaults to disabled unless the operator explicitly enables the flags below after provider configuration. Flags alone do not configure or verify Google/Apple; the SDK still enforces actual Firebase/provider authorization.

For real login, use a real Firebase project (not the demo emulators) and enable Google/Apple under Firebase Authentication → Sign-in method. Authorize the app's real domain and localhost only if needed for development. Google requires the provider/support-email configuration. Apple requires the Sign in with Apple developer configuration, appropriate Services ID/domain/return URL and credentials entered into Firebase's Apple provider configuration. Obtain the exact return URL from Firebase. Keep Apple keys/secrets in the provider console, never frontend or chat.

After provider configuration, set these server-side deployment flags:

    FIREBASE_GOOGLE_ENABLED=true
    FIREBASE_APPLE_ENABLED=true

They are documented in `Backend/.env.example`; local emulator behavior does not need real credentials or these flags. Real Firebase credentials/configuration and cloud deployment remain outside the verified local flow. No real Google/Apple credentials were entered or tested in this session.

Official documentation: [Google web sign-in](https://firebase.google.com/docs/auth/web/google-signin), [Apple web sign-in](https://firebase.google.com/docs/auth/web/apple), [local third-party emulation](https://firebase.google.com/docs/emulator-suite/connect_auth).

## Verification

- Actual headless browser tested both local providers: signup popup, cancellation without member success, guest UID preservation, backend `/auth/me` acceptance as non-anonymous, reload and existing-account provider sign-in after logout.
- Mobile signup has no horizontal overflow. Desktop/mobile screenshots visually inspected in `Docs/design/social-signin/`.
- Evidence: `Docs/social-signin-browser.json`. Reproduce with `node scripts/verify_social_signin.mjs`; this uses synthetic `@example.test` accounts and no OS screen capture.
- Frontend: all 32 tests passed, including signup buttons/cancellation and prior three-plan/PDF/account tests. Production build passed.
- Backend provider flags/identity-boundary tests passed; full backend regression: 134 cases, 133 passed and one existing gated catalog integration skipped. All eight module routes and live standalone weather also passed.

No real payment, booking, provider messaging or automatic cloud-console changes were performed.
