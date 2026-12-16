# Real Firebase authentication — 15 November 2026

Project roamify-df49c is configured through the ignored Backend/.env. The Admin credential stays outside the repository; it is not returned to the browser or logged. Registered web app configuration was fetched from the Firebase Management API using the supplied credential. No emulator is used. Google is enabled, Apple remains disabled.

Cloud visitors remain signed out until explicit signup/signin; opening a page no longer creates anonymous Firebase users. Email registration/signin, session reload and signout were tested in a headless browser against actual Firebase. The backend accepted the real ID token and rejected an invalid token. The temporary @example.test acceptance account was deleted after verification. No verification email was sent, and email ownership verification/password reset were deferred at that milestone and are now implemented; see account-security.md for action-code checks and the unresolved email-send rate limit.

The Google button reached accounts.google.com through the real OAuth flow; closing it produced the correct cancellation message. The user subsequently completed Google login; a read-only Firebase check confirmed an enabled google.com account, verified email and recent sign-in. The current browser token itself was not inspected. See cloud-auth-browser.json. No Google password or OAuth token is stored in evidence.

A live authenticated Firestore read passed without creating documents. Empty emulator environment entries are removed before SDK initialization because otherwise Firestore interprets an empty host as dns:///. Account availability does not enable supplier quotes, priced itinerary saving, bookings or payments.

Targeted isolated backend regression: 21 passed (foundation, social configuration and real-product guards). Frontend tests: 32 passed. Production build passed. Existing source listings and live integration settings are retained. Historical emulator walkthroughs do not describe this active cloud configuration.

Subsequent verification confirmed an enabled google.com account with verified email and a recent successful sign-in. Real saved requirements are now available; see real-saved-trips.md.

Cloud login persistence now uses browser-local Firebase persistence, so sign-in is shared across tabs in the same browser until explicit sign-out. Emulator tests retain session persistence. Different browser applications still have separate sessions. The explicit localhost verification panel offers a direct Google button and runs after authentication; no completed Google-session verification is claimed until its report is recorded.
