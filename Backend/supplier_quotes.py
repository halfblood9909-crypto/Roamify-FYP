"""Trusted local reviewed-quote registry; never accepts client-supplied prices."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from fastapi import HTTPException
from Backend.schemas.supplier_quote import QuoteFile, timestamp

ROOT = Path(__file__).resolve().parents[1] / 'Data/pricing'
FILE = ROOT / 'verified-quotes.json'


def load_registry(path=FILE):
    if path.stat().st_size > 2_000_000:
        raise ValueError('Quote registry too large.')
    registry = QuoteFile.model_validate(json.loads(path.read_text(encoding='utf-8-sig')))
    evidence_root = path.parent / 'evidence'
    for quote in registry.quotes:
        evidence = evidence_root / quote.evidence_file
        if evidence.is_symlink() or evidence.stat().st_size > 1_000_000:
            raise ValueError('Invalid quote evidence.')
        if hashlib.sha256(evidence.read_bytes()).hexdigest() != quote.evidence_sha256:
            raise ValueError('Quote evidence changed after review.')
    return registry


def matching_quote(body, kind, listing_id, now=None):
    now = now or datetime.now(timezone.utc)
    try:
        quotes = load_registry().quotes
    except (ValueError, OSError, KeyError):
        raise HTTPException(503, detail='Reviewed supplier quotes unavailable; no prices substituted.') from None
    candidates = [q for q in quotes if q.kind == kind and q.listing_id == listing_id
                  and q.destination == body.trip.destination
                  and q.start_date == str(body.trip.start_date) and q.end_date == str(body.trip.end_date)
                  and q.people == body.trip.people and q.visitor_category == body.visitor_category
                  and body.adults_only_confirmed
                  and timestamp(q.observed_at) <= now < timestamp(q.valid_until)
                  and (q.rooms == body.rooms if kind == 'stay' else q.origin == body.origin)]
    # Latest review wins deterministically; never pick the cheapest expired/other-scope quote.
    return max(candidates, key=lambda q: (timestamp(q.observed_at), q.id)) if candidates else None


def availability(destination):
    try:
        now = datetime.now(timezone.utc)
        current = [q for q in load_registry().quotes if q.destination == destination
                   and timestamp(q.observed_at) <= now < timestamp(q.valid_until)]
        return {'stay': sum(q.kind == 'stay' for q in current),
                'transport': sum(q.kind == 'transport' for q in current)}
    except (ValueError, OSError, KeyError):
        raise HTTPException(503, detail='Reviewed supplier quotes unavailable; no prices substituted.') from None


def fare_reference(body, listing_id):
    """Independently observed fare listings are not complete group quotes."""
    try:
        file = ROOT / 'transport-fare-snapshots.json'
        if file.stat().st_size > 100_000:
            raise ValueError()
        rows = json.loads(file.read_text(encoding='utf-8'))['offers']
        for row in rows:
            if row['listing_id'] != listing_id or row['destination'] != body.trip.destination:
                continue
            legs = row['legs']
            if len(legs) != 2 or row['all_mandatory_charges_confirmed'] is not False:
                raise ValueError()
            for leg in legs:
                if type(leg['display_fare_minor']) is not int or leg['display_fare_minor'] < 0:
                    raise ValueError()
                # Same restricted filename contract as the verified registry.
                import re
                if not re.fullmatch(r'[a-z0-9][a-z0-9-]*\.txt', leg['evidence_file']):
                    raise ValueError()
                evidence = ROOT / 'evidence' / leg['evidence_file']
                if evidence.is_symlink() or evidence.stat().st_size > 1_000_000:
                    raise ValueError()
                if hashlib.sha256(evidence.read_bytes()).hexdigest() != leg['evidence_sha256']:
                    raise ValueError()
            a, b = legs
            if (a['origin'] != b['destination'] or a['destination'] != b['origin']
                    or a['destination'] != body.trip.destination or row['source_url'] != 'https://natco.gov.pk/'):
                raise ValueError()
            return {'category': 'transport', 'listing_id': listing_id, 'name': 'NATCO dated fare references',
                    'status': 'dated_fare_reference', 'amount': None, 'fare_legs': [
                        {k: v for k, v in leg.items() if k not in ('evidence_file', 'evidence_sha256')} for leg in legs],
                    'scope_matches': a['origin'] == body.origin and a['service_date'] == str(body.trip.start_date)
                    and b['service_date'] == str(body.trip.end_date),
                    'source_url': row['source_url'], 'reviewed_on': row['reviewed_on'], 'conditions': row['conditions']}
    except (ValueError, OSError, KeyError, TypeError):
        raise HTTPException(503, detail='Transport fare evidence unavailable; no fare substituted.') from None
    return None


def quote_line(quote):
    return {'category': quote.kind, 'listing_id': quote.listing_id, 'name': quote.name,
            'status': 'verified_quote', 'amount': None, 'amount_minor': quote.total_minor,
            'quote_id': quote.id, 'currency': quote.currency, 'source_url': quote.source_url,
            'observed_at': quote.observed_at, 'valid_until': quote.valid_until,
            'room_type': quote.room_type, 'rooms': quote.rooms,
            'hotel_pricing': quote.hotel_pricing.model_dump() if quote.hotel_pricing else None,
            'legs': [leg.model_dump() for leg in quote.legs],
            'conditions': ['Exact adult group quote; recheck before booking.',
                           *['Included: ' + i for i in quote.inclusions],
                           *['Excluded: ' + e for e in quote.exclusions]]}
