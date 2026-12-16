# Local website and database

Account update: [M4 setup and verification](m4-implementation.md). In the current explicit local-account configuration, the ordinary launcher starts Auth (9099) and Firestore (8080) before the API/frontend, exports both before stopping and restores them on restart. `/login` and `/saved-trips` are working. The catalog-only instructions below remain useful when saving is disabled.

## Everyday startup

Double-click `D:\roamify\Start-Roamify.cmd`. It starts the API on loopback port 8000 and the production frontend on 3001, waits for readiness, then opens the website. Double-click `Stop-Roamify.cmd` to stop only recorded, identity-verified server trees. Existing healthy servers are reused; unknown/broken port occupants are never killed. Logs and process identity records live in ignored `.local/`.

The launcher uses the existing Python environment and Node; it does not change PowerShell execution policy, Windows startup settings or firewall rules. On this machine, PowerShell 5 blocked unsigned scripts, so the final double-click launcher uses Python directly instead.

For a missing-dependency/build message, prepare once from the project root:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r Backend/requirements.lock.txt
cd Frontend
npm ci
npm run build
cd ..
```

Terminal-only start (does not open a browser):

```powershell
.\.venv\Scripts\python.exe scripts/local_app.py start --no-browser
.\.venv\Scripts\python.exe scripts/local_app.py stop
```

`/api/health/live` is a cheap process check. `/api/health/ready` validates the configured catalog and returns its mode/revision; neither calls Gemini/weather. `/api/health` remains compatible. A catalog outage makes readiness/catalog/planning unavailable; it never silently changes to sample JSON. A Gemini outage still uses the existing labelled deterministic arrangement.

## Catalog modes

Default: `CATALOG_BACKEND=json`, reading the validated `Data/destinations.json` fixture. This keeps everyday startup independent of a running database. Catalog browsing and planning use the same repository. It is explicitly sample inventory.

Local Firestore: install `Tools` dependencies with `npm ci` and have Java 21 available. A portable Java 21 runtime was placed under `.local/tools/java21` for this workstation; it is ignored and is not part of the repository. The emulator script uses installed Java or that local runtime and does not alter system PATH.

In a PowerShell 7 terminal:

```powershell
.\scripts\Start-CatalogEmulator.ps1
```

It runs only Firestore, loopback `127.0.0.1:8080`, using `demo-roamify`. It exports to `.local/firestore-export` on graceful Ctrl+C and imports that export on the next start. An abrupt kill is not a durability guarantee; the catalog can be re-seeded. Firebase CLI uses its normal local emulator cache. The first start may download the emulator.

In a second terminal, configure only this terminal session before import/start:

```powershell
$env:CATALOG_BACKEND='firestore'
$env:FIRESTORE_PROJECT_ID='demo-roamify'
$env:FIRESTORE_EMULATOR_HOST='127.0.0.1:8080'
.\.venv\Scripts\python.exe -m Backend.import_catalog Data/destinations.json --publish
.\.venv\Scripts\python.exe scripts/local_app.py start --no-browser
```

Stop existing launcher-owned servers before changing catalog mode. A healthy existing server is reused; launching with changed environment does not reconfigure it. After startup, inspect `/api/health/ready` to confirm the actual mode. For permanent local selection, set these non-secret values in `Backend/.env`; environment values take precedence. Do not overwrite the Gemini key.

Publishing is an explicit operator CLI action; there is no public import endpoint. First publication requires an empty catalog pointer. Subsequent changed imports require `--expected-revision <active-revision>`. An exact retry returns the same revision. Validate without writes by omitting `--publish`. Do not edit the seed JSON while the API reads it; validate a candidate file first and replace it atomically when using JSON mode.

Live Firestore: configure `CATALOG_BACKEND=firestore`, the actual project ID and server-only Application Default Credentials; leave `FIRESTORE_EMULATOR_HOST` unset. No live Firebase project was configured in this increment. Do not paste service-account files or API keys into chat, frontend variables or logs. Emulator configuration requires a loopback host and `demo-` project to avoid accidentally targeting a real project in local testing.

## Storage layout and access

`catalog_revisions/{content-hash}` contains a validated, immutable catalog bundle with schema version and creation timestamp. `catalog_state/active` points to the published revision. A transaction creates the revision and changes the pointer with expected-revision checking. Reads revalidate the content hash. Selected trip records/revision are pinned once before provider calls.

This small-FYP adapter caps normalized bundles at 700 KB, below Firestore's document limit; partitioned revisions are required before exceeding that size. The `records` field is excluded from indexing. No composite index is needed: APIs filter/sort the bounded snapshot in memory. The original plan's separately normalized collections are deferred until multiple-option catalog support requires them. JSON mode keeps only its current revision; Firestore can read historical revisions.

`firestore.rules` denies all browser reads/writes. Server libraries bypass these rules; server ownership enforcement is implemented in M4 and live deployment requires restricted IAM. The original catalog increment did not persist trips; M4 now adds protected personal result snapshots and saved pointers.

Reference: [official emulator setup](https://firebase.google.com/docs/emulator-suite/install_and_configure), [Firestore client](https://docs.cloud.google.com/python/docs/reference/firestore/latest/google.cloud.firestore_v1.client.Client), [server SDK and security rules](https://firebase.google.com/docs/firestore/security/test-rules-emulator).

## Verification

```powershell
.\.venv\Scripts\python.exe -m unittest Backend.test_api Backend.test_catalog Backend.test_providers Backend.test_foundation Backend.test_weather_api Backend.test_repositories -q
```

Emulator integration test, in a fresh isolated demo project (do not reuse application data):

```powershell
$env:FIRESTORE_EMULATOR_HOST='127.0.0.1:8080'
$env:FIRESTORE_PROJECT_ID='demo-roamify-test-' + [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
$env:RUN_FIRESTORE_INTEGRATION='1'
.\.venv\Scripts\python.exe -m unittest Backend.test_repositories.FirestoreIntegrationTests -v
```

Run frontend tests from `Frontend` with `npm test`. With both servers running, `node scripts/check-modules.mjs http://localhost:3001` checks all eight routes and standalone live weather. The broader `check-api.mjs` also makes actual Gemini calls; use deliberately rather than on every startup.
