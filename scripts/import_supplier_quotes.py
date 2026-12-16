"""Validate manually reviewed supplier evidence before atomically replacing registry.

Run from workspace: python -m scripts.import_supplier_quotes PATH --reviewed
No supplier network calls, approval claims, evidence copying or price inference.
The candidate must sit beside its evidence/ directory. Review is an operator duty;
schema validation and content hashes alone do not establish supplier truth.
"""
import argparse
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from Backend.supplier_quotes import FILE, load_registry
from Backend.schemas.supplier_quote import timestamp
from Backend.api.pricing import records, hotel_snapshots


def validate_candidate(path):
    registry = load_registry(path)
    now = datetime.now(timezone.utc)
    for quote in registry.quotes:
        hostname = urlsplit(quote.source_url).hostname
        if hostname.endswith(('.test', '.invalid', '.localhost')) or hostname in {'localhost','example.com','example.org','example.net'}:
            raise ValueError('Synthetic/example quotes cannot enter the supplier registry.')
        if not timestamp(quote.observed_at) <= now < timestamp(quote.valid_until):
            raise ValueError('Cannot import expired or future-observed quotes.')
        eligible = records(quote.destination) | hotel_snapshots(quote.destination)
        row = eligible.get(quote.listing_id)
        if not row or row['kind'] != quote.kind:
            raise ValueError('Quote must reference an existing matching real listing.')
    return registry


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('--reviewed', action='store_true', help='Confirm actual source evidence was manually reviewed, not model-inferred.')
    args = parser.parse_args()
    if not args.reviewed:
        parser.error('Manual supplier evidence review is required; use --reviewed only after that review.')
    # Evidence is never copied from an arbitrary location into the trusted registry.
    if args.candidate.resolve().parent != FILE.parent.resolve():
        parser.error('Place candidate beside Data/pricing/verified-quotes.json and evidence/.')
    registry = validate_candidate(args.candidate)
    encoded = json.dumps(registry.model_dump(), indent=2, ensure_ascii=False) + '\n'
    # Preserve the old reviewed registry before replacement; no public import API.
    backup = FILE.with_name('verified-quotes.previous.json')
    if FILE.exists():
        backup.write_bytes(FILE.read_bytes())
    fd, temp = tempfile.mkstemp(prefix='quotes-', suffix='.tmp', dir=FILE.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, FILE)
    finally:
        Path(temp).unlink(missing_ok=True)
    print(f'Imported {len(registry.quotes)} manually reviewed quotes; prior registry preserved.')


if __name__ == '__main__':
    main()
