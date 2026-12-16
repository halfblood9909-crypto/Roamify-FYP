# M5 durable generation jobs

11 November 2026.

Implemented Firestore-backed job creation/idempotency, owner-scoped status and cancellation endpoints, a separately launched worker, 20-second transactional leases refreshed every five seconds, three-attempt/four-minute bounds, nonce fencing and atomic immutable-result/terminal-state publication. Expired leases are recoverable after worker termination. Cancellation is terminal immediately and fences provider completion; an already-running provider HTTP call may finish but cannot publish. Per-UID admission is 15 seconds and socket-IP admission two seconds (the same-origin proxy shares loopback IP). Retry-key conflicts return 409. Database errors do not fall back to fake persistence.

Frontend authenticated generation now queues jobs, displays status, polls at 1.5 seconds, retains the owner-scoped pending ID/retry key in session storage, resumes matching pending briefs after reload and sends cancellation on explicit cancel/brief edits. Anonymous sessions still generate temporary results; permanent saving retains M4 signed-in requirements. Existing synchronous public routes remain available.

Launcher starts/stops its owned worker with API, frontend and emulators. Restarted worker scans queued/expired-running jobs. Logs: `.local/worker.out.log` and `.local/worker.err.log`. Emulator export preserves jobs alongside accounts and saved trips. No deployment or system service installed.

Verification: production Next build and all 22 frontend regression tests passed. Nineteen account/job-contract checks passed, including real Auth/Firestore M4 cases. Three isolated Firestore queue tests passed: duplicate keys, owner denial, expired-lease takeover, stale completion rejection, competing claims, deadline rejection, atomic result reads and cancellation. Command: `RUN_JOB_INTEGRATION=1 python -m unittest Backend.test_job_queue`. Initial contention exposed emulator lock timeout; bounded jittered transaction retries fixed it. One actual queued Gemini 3.5 Flash Lite generation succeeded and its owner could read the persisted result. The final weather diagnostic print in that script used the wrong legacy field type; it did not affect generation/result publication.

Limits: cloud Firebase deployment remains unconfigured. Live worker termination and browser reload were subsequently verified; see live acceptance below. No numeric percentage is invented. Cancellation does not interrupt an already-sent provider HTTP request. Terminal-job retention cleanup is an operational follow-up; no automated TTL is enabled.


## Live acceptance — 11 November 2026

A real browser queued a Hunza trip for 15–17 November, two travellers, PKR 80,000 budget while only the launcher-owned worker was paused. Reload restored the dates and queued progress automatically. Server checks confirmed the pending job ID was retained. The first test job expired during approval/startup delay and truthfully displayed timeout; it was not counted as a recovery pass.

On the fresh test, the verified worker process was terminated during running attempt 1. A new worker was launched without touching API, frontend, Auth or Firestore. No lease/deadline timestamps were altered: natural lease expiry allowed attempt 2 to complete the same job. Final state succeeded, one immutable result, Gemini assisted (`gemini-3.5-flash-lite`), dated forecast available. A publication using the terminated worker nonce was rejected. The browser automatically displayed the recovered PKR 46,400 trip without another submit. Reloading the completed page retained that result and total, with no pending status or duplicate newer job.

Post-test verification: 15 login/saved-trip tests passed against real local emulators; all eight page routes and standalone weather passed. Worker restored and localhost left running. No product code changes were required for this acceptance test. Screenshot: `Docs/design/m5-recovered-trip.png`. Runtime job/process evidence is in ignored `.local/m5-live-evidence.json`; no credentials were recorded.
