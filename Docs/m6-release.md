# M6 release acceptance

12 November 2026. Local FYP acceptance completed; cloud deployment remains outside this verified local release.

## Runbook

Start/stop via the workspace launchers. Services: Next.js 3001, FastAPI 8000, Auth 9099, Firestore 8080, and an owned background worker. Readiness: `/api/health/ready`. Logs: `.local/{backend,frontend,worker,emulators}.{out,err}.log`. The launcher reuses healthy services and refuses unknown port conflicts. Source/config changes require the appropriate owned service restart; frontend changes require a successful production build first.

Server secrets remain in ignored `Backend/.env`; never put a Gemini key in frontend/public environment or commit emulator exports. Back up `.local/firestore-export` only after a successful launcher stop/export. It includes private accounts and trips. Restore by stopping owned services, preserving the current export separately, placing the chosen complete export at that same location, and restarting. Do not overwrite a live database or treat an abrupt emulator kill as durable storage. Previous normal export/import account persistence and M5 worker-only recovery are documented; an isolated actual export/stop/import drill was completed on separate ports/project (see acceptance evidence below).

For cloud deployment: real Firebase project, provider enablement and public web config, restricted server credentials, private Firestore rules/index deployment, HTTPS/CORS, separately supervised worker and backup/recovery validation remain required. Do not copy local emulator host settings into production.

## Evidence and remaining gates

- Existing M4 login/save/reopen, M5 live worker-kill/reload recovery and M7 browser demo receipt evidence are in their implementation documents.
- AI Assistant: real headless Edge verified Roman Urdu extraction, reviewed trip generation, itinerary cost Q&A, save, sign-out/sign-in, identical saved snapshot reopening and Q&A after reopen. No Windows capture API or helper was used. Earlier native-UI interruption was superseded by headless acceptance.
- Architecture, sequence/database diagrams and per-agent viva answers: `architecture-and-viva.md`.
- Five-destination comparison: `evaluation-latest.json`, produced by `python scripts/evaluate_planner.py --live`. Each baseline/live pair uses one catalog revision and forecast snapshot. One sample is evidence of that run, not a statistical benchmark or proof AI is better. Latency excludes forecast retrieval and queue/browser overhead.
- Requested local M6 gates are now complete: assistant browser journey, 390px mobile/image checks, rendered A4 print acceptance and independent backup/restore. Real-cloud deployment and expanded supplier-reviewed inventory remain separate follow-ups; no cloud/payment/booking success is claimed.

Browser print exists for itinerary/receipts. Direct PDF export was delivered on 13 November; see `pdf-export.md`. Real gateway payments remain outside the verified demo flow.

Final backend regression: 91 cases, 90 passed and one explicitly gated catalog-emulator case skipped. Account and job emulator gates were enabled. Five live comparison cases all reported assisted Gemini generation with available weather. Generated plans passed the existing schema/cost/dated eligibility validation. No comparative AI-quality advantage is claimed.

Frontend regression after contrast correction: all 23 tests passed. Test-DOM image layout warnings do not constitute a visual browser pass.


## Final headless acceptance — 12 November 2026

- Browser evidence: `m6-browser-evidence.json`. Initial successful journey completed the assistant, signed-in saving/reopening and post-reload Q&A. A later test-only theme-label locator failed; corrected layout tests ran separately. One repeat live extraction failed provider verification; this is recorded as safe provider failure, not a successful AI response. The recorded first successful itinerary question answered original accommodation PKR 17,000 and transport PKR 30,000.
- Layout evidence: `m6-layout-evidence.json`. All eight modules plus login/saved trips at 390×844 had no horizontal overflow or broken images. Text contrast: light 13.98:1, dark 14.82:1; placeholders light 5.90:1, dark 9.07:1. Desktop viewport was 1440×1000. Browser screenshots are in `design/m6/`.
- Print: actual headless browser PDFs were rasterized and inspected. Fixed 12mm A4 margins, dark-theme black margins and a trailing blank receipt page. Receipt is one A4 page; itinerary is three pages including dated weather. Final outputs: `design/m6/demo-receipt-print.pdf`, `design/m6/itinerary-print.pdf`; rendered proofs `receipt-final-1.png` and `itinerary-final-1.png` through `-3.png`.
- Restore evidence: `backup-restore-evidence.json`. `scripts/verify_backup_restore.py` started isolated Auth 19099 / Firestore 18080, seeded a synthetic account, real result/saved pointer, immutable receipt and queued job, exported, stopped those owned processes, restarted with import and verified same-UID password sign-in, identical saved plan/receipt, retained receipt reference and queued job. Main 9099/8080 services were not stopped or modified by the drill. Isolated processes were stopped afterward.
- Final regressions: 91 backend cases (90 pass, one explicitly gated catalog integration skip); all 23 frontend tests pass; production build passes; all eight routes and standalone weather pass. AI arrangement may use the labelled fallback; the assistant itself performed live extraction/Q&A successfully in the accepted browser journey.
- Re-run: `node scripts/verify_browser.mjs`, `node scripts/verify_layout.mjs`, and `.venv/Scripts/python.exe scripts/verify_backup_restore.py`. Browser tests use installed headless Edge and the Tools Playwright dev dependency (`npm ci` in Tools). They create local synthetic `@example.test` accounts only; do not enable traces or export credentials. No OS screen capture means these tests do not trigger the Windows capture border.
