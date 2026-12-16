# Reviewed supplier evidence

No complete hotel or independently quoted return-bus offer has been verified as of 13 November 2026. There are no live verified quotes in the registry. Do not copy synthetic test amounts here.

For an actual quote, retain a public supplier/provider response or a redacted written quotation as UTF-8 `.txt` or `.json`, with exact dates, traveller eligibility, room type/occupancy/quantity or both dated transport legs, explicit mandatory charges and original all-in group amount in PKR. Remove guest names, phone numbers, payment details, session cookies and API keys. Never infer missing taxes from a provincial percentage, call a third-party indicative fare verified, double an outward fare, or make up validity.

A human reviewer must compare the structured quote with this evidence. Record the file's SHA-256 hash, HTTPS source, reviewer, observation time and supplier expiry (recheck after at most 24 hours). Hashes prove content consistency, not supplier authenticity. The CLI does not perform that review for you.

Prepare `Data/pricing/quotes-candidate.json` using `Docs/api/supplier-quote.schema.json`, beside this evidence directory. All mandatory charge amounts are integer PKR paise for the exact group and full stay/leg. Included charges are already in the display amount; add only explicitly additional mandatory charges. Room and passenger totals must not be scaled to other parties. Both transport legs must be independently evidenced.

Validate and publish only after genuine review:

    .\.venv\Scripts\python.exe -m scripts.import_supplier_quotes Data/pricing/quotes-candidate.json --reviewed

The CLI validates scope, arithmetic, expiry, listing references and evidence hashes before replacing the registry atomically. It preserves the previous registry in `verified-quotes.previous.json`. There is no browser endpoint for changing prices. Existing saved results/receipts remain immutable; the real-price checker displays verified component subtotals without manufacturing a full trip total.
