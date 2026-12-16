# Direct PDF downloads — 13 November 2026

## User-visible behavior

Trip Planner results now offer **Download itinerary PDF** beside Print itinerary. Invoicing offers **Download receipt PDF** on each stored demo receipt. Downloads are real PDF files; users do not need a print-to-PDF dialog. The itinerary includes destination/dates, group/room quantities, original hotel and return-transport choices, exact group cost breakdown, daily activities, dated weather and observation/status caveats. The receipt includes its immutable original estimate and issued/reference details. Both clearly say demo estimate, no payment and no supplier booking.

PDF generation uses the server-owned snapshot and performs no Gemini, weather or supplier request. It does not alter a trip, quote, saved plan or receipt. Historical weather is labelled as the original observation, not refreshed. Unknown weather/rain values are never made zero. Real-price evidence checks do not get mixed into the demo export.

## Privacy and failure behavior

GET `/api/v2/results/{id}/pdf` uses the existing owner/expiry/integrity checks. GET `/api/v2/demo-receipts/{id}/pdf` requires a signed-in receipt owner. Other owners receive 404; missing tokens receive 401; anonymous receipt access is denied. Downloads are no-store attachments with a fixed safe filename and nosniff. There are no public PDF links or tokens in query strings.

The frontend disables stale/mismatched results, aborts on account changes and has a bounded download wait with a readable retry error. HTML/non-PDF/error responses cannot become a misleading PDF download. The backend generates bytes in memory using ReportLab, without persistent user files, external fonts/images or remote asset fetching. Text is escaped before layout. Current exported plan content is English; this is not a claim of fully shaped native Urdu or PDF/UA accessibility support.

## Dependencies and reproduction

Install runtime dependencies from `Backend/requirements.txt` (includes `reportlab>=4.4,<5`). Test dependencies are in `Backend/requirements-dev.txt` (adds pypdf). Build frontend and restart the owned backend/frontend through the local launcher after source changes.

Run `node scripts/verify_pdf_downloads.mjs` with the local app/emulators available. It creates a synthetic account, signs in, opens a saved trip, downloads the itinerary through the actual button, confirms the demo flow in Payments, downloads the receipt from Invoicing and checks original totals/snapshot/mobile width. It uses installed headless Edge and never Windows screen capture.

## Verified evidence

- Full backend regression: 125 cases, 124 passed, one existing gated catalog integration skipped; local account/job gates enabled.
- Frontend: 28 tests passed; production build passed. Includes authenticated binary response checks and cancelling an export before an old account token can start it.
- Actual browser downloads passed; immutable original snapshot/receipt totals remained equal; 390px layout had no horizontal overflow.
- That browser generation used live Gemini assisted status and available weather. No supplier access or complete real-price claim was involved.
- Actual PDF files: `output/pdf/roamify-itinerary.pdf` (2 A4 pages), `output/pdf/roamify-demo-receipt.pdf` (1 A4 page). These are synthetic-account demonstration artifacts, not real bookings.
- Both downloaded PDFs were rasterized with Poppler and all three pages visually inspected: readable text, no clipping, correct footers, no trailing blank receipt page. Render proofs: `Docs/design/pdf/itinerary-1.png`, `itinerary-2.png`, `receipt-1.png`; mobile actions proof: `mobile-download-actions.png`.
- Rendering tests also cover a 14-night/15-day itinerary, page numbering, unknown forecasts and escaped untrusted paragraph markup. Owner-denial and exact saved totals are tested with actual local Firebase emulators.
- Machine-readable browser evidence: `Docs/pdf-download-browser.json`. API documentation: `Docs/api/openapi-v1.json`.
