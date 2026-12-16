"""Synthetic fixtures only: never imported into the real supplier registry."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from pydantic import ValidationError
from Backend.api.pricing import RealPriceRequest, estimate
from Backend.schemas.supplier_quote import SupplierQuote, QuoteFile, timestamp
from Backend.supplier_quotes import load_registry, matching_quote, fare_reference

NOW = timestamp('2026-11-13T08:00:00Z')


def synthetic_quote(kind='stay'):
    pricing = {'display_amount_minor': 100000, 'mandatory_charges': [
        {'name': 'Included sales tax', 'amount_minor': 10000, 'treatment': 'included'},
        {'name': 'Additional service fee', 'amount_minor': 5000, 'treatment': 'additional'}],
        'total_minor': 105000, 'mandatory_charges_complete': True,
        'charges_statement': 'SYNTHETIC TEST ONLY. All required charges enumerated.'}
    q = {'id': 'synthetic-' + kind, 'listing_id': 'lahore-provider-hotel-17038580' if kind == 'stay' else 'lahore-reviewed-daewoo',
         'kind': kind, 'destination': 'Lahore', 'name': 'SYNTHETIC TEST ONLY', 'supplier': 'Synthetic supplier',
         'currency': 'PKR', 'start_date': '2026-11-16', 'end_date': '2026-11-18', 'people': 2,
         'visitor_category': 'domestic', 'party_basis': 'adults_only', 'total_minor': 105000,
         'source_url': 'https://example.test/synthetic-only', 'observed_at': '2026-11-13T07:00:00Z',
         'valid_until': '2026-11-13T09:00:00Z', 'reviewed_by': 'Synthetic test fixture',
         'evidence_file': 'synthetic.txt', 'evidence_sha256': hashlib.sha256(b'SYNTHETIC TEST ONLY').hexdigest(),
         'inclusions': ['All mandatory charges'], 'exclusions': ['Meals', 'Local transfers']}
    if kind == 'stay':
        q.update(rooms=1, room_type='Synthetic double room', hotel_pricing=pricing)
    else:
        q.update(origin='Islamabad', legs=[
            {'origin': 'Islamabad', 'destination': 'Lahore', 'service_date': '2026-11-16',
             'service_class': 'Synthetic adult fare', 'passengers': 2, 'pricing': copy.deepcopy(pricing)},
            {'origin': 'Lahore', 'destination': 'Islamabad', 'service_date': '2026-11-18',
             'service_class': 'Synthetic adult fare', 'passengers': 2, 'pricing': copy.deepcopy(pricing)}], total_minor=211000)
        # Distinct return price demonstrates that one leg is never simply doubled.
        q['legs'][1]['pricing']['display_amount_minor'] = 101000
        q['legs'][1]['pricing']['total_minor'] = 106000
    return q


def body():
    with patch('Backend.schemas.trip.today_in_pakistan', return_value=NOW.date()):
        return RealPriceRequest.model_validate({'trip': {'destination': 'Lahore', 'start_date': '2026-11-16',
            'end_date': '2026-11-18', 'people': 2, 'budget': 100000}, 'visitor_category': 'domestic',
            'rooms': 1, 'origin': 'Islamabad', 'adults_only_confirmed': True,
            'stay_id': 'lahore-provider-hotel-17038580', 'transport_id': 'lahore-reviewed-daewoo'})


class SupplierQuoteTests(unittest.TestCase):
    def test_included_tax_not_added_twice_and_return_is_independently_priced(self):
        stay = SupplierQuote.model_validate(synthetic_quote())
        transport = SupplierQuote.model_validate(synthetic_quote('transport'))
        self.assertEqual(stay.total_minor, 105000)
        self.assertEqual([l.pricing.total_minor for l in transport.legs], [105000, 106000])
        registry = QuoteFile(schema_version=1, quotes=[stay, transport])
        with patch('Backend.supplier_quotes.load_registry', return_value=registry), patch(
                'Backend.api.pricing.matching_quote', side_effect=lambda b,k,i: matching_quote(b,k,i,now=NOW)):
            result = estimate(body())
        self.assertEqual(result['verified_component_subtotal_minor'], 316000)
        self.assertTrue(result['hotel_transport_complete'])
        self.assertIsNone(result['total'])  # Meals, transfers and admissions remain unresolved.
        self.assertEqual(result['lines'][0]['status'], 'verified_quote')

    def test_unknown_tax_wrong_arithmetic_fractional_or_boolean_price_rejected(self):
        for mutate in (lambda q: q['hotel_pricing'].update(mandatory_charges_complete=False),
                       lambda q: q['hotel_pricing'].update(total_minor=115000),
                       lambda q: q.update(total_minor=1.5),
                       lambda q: q.update(total_minor=True),
                       lambda q: q['hotel_pricing']['mandatory_charges'].append(copy.deepcopy(q['hotel_pricing']['mandatory_charges'][0]))):
            q = synthetic_quote(); mutate(q)
            with self.assertRaises(ValidationError): SupplierQuote.model_validate(q)

    def test_missing_or_wrong_return_leg_not_verified(self):
        for change in ('missing', 'route', 'date', 'people', 'total'):
            q = synthetic_quote('transport')
            if change == 'missing': q['legs'].pop()
            elif change == 'route': q['legs'][1]['destination'] = 'Rawalpindi'
            elif change == 'date': q['legs'][1]['service_date'] = '2026-11-19'
            elif change == 'people': q['legs'][1]['passengers'] = 1
            else: q['total_minor'] = 210000
            with self.assertRaises(ValidationError): SupplierQuote.model_validate(q)

    def test_scope_eligibility_and_expiry_never_scale_or_reuse_quote(self):
        registry = QuoteFile(schema_version=1, quotes=[SupplierQuote.model_validate(synthetic_quote())])
        with patch('Backend.supplier_quotes.load_registry', return_value=registry):
            self.assertIsNotNone(matching_quote(body(), 'stay', body().stay_id, now=NOW))
            for field, value in [('rooms', 2), ('rooms', None), ('adults_only_confirmed', False), ('visitor_category', 'student')]:
                b = body(); setattr(b, field, value)
                self.assertIsNone(matching_quote(b, 'stay', b.stay_id, now=NOW))
            b = body(); b.trip.people = 3
            self.assertIsNone(matching_quote(b, 'stay', b.stay_id, now=NOW))
            b = body(); b.trip.destination = 'Hunza'
            self.assertIsNone(matching_quote(b, 'stay', b.stay_id, now=NOW))
            for time in ('2026-11-13T06:59:00Z', '2026-11-13T09:00:00Z'):
                self.assertIsNone(matching_quote(body(), 'stay', body().stay_id, now=timestamp(time)))
        registry = QuoteFile(schema_version=1, quotes=[SupplierQuote.model_validate(synthetic_quote('transport'))])
        with patch('Backend.supplier_quotes.load_registry', return_value=registry):
            b = body(); b.origin = 'Rawalpindi'
            self.assertIsNone(matching_quote(b, 'transport', b.transport_id, now=NOW))

    def test_evidence_hash_and_missing_files_fail_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); (root/'evidence').mkdir()
            evidence = root/'evidence/synthetic.txt'; evidence.write_bytes(b'SYNTHETIC TEST ONLY')
            file = root/'quotes.json'; file.write_text(json.dumps({'schema_version': 1, 'quotes': [synthetic_quote()]}), encoding='utf-8')
            self.assertEqual(len(load_registry(file).quotes), 1)
            evidence.write_bytes(b'CHANGED')
            with self.assertRaises(ValueError): load_registry(file)
            evidence.unlink()
            with self.assertRaises(OSError): load_registry(file)
        with patch('Backend.supplier_quotes.load_registry', side_effect=ValueError()):
            with self.assertRaises(HTTPException) as raised: matching_quote(body(), 'stay', body().stay_id, now=NOW)
            self.assertEqual(raised.exception.status_code, 503)

    def test_importer_rejects_synthetic_examples_even_with_review_flag(self):
        from scripts.import_supplier_quotes import validate_candidate
        registry = QuoteFile(schema_version=1, quotes=[SupplierQuote.model_validate(synthetic_quote())])
        with patch('scripts.import_supplier_quotes.load_registry', return_value=registry):
            with self.assertRaisesRegex(ValueError,'Synthetic/example'):
                validate_candidate(Path('not-read.json'))

    def test_unsafe_evidence_paths_duplicate_ids_and_unbounded_validity_rejected(self):
        for mutate in (lambda q: q.update(evidence_file='../key.txt'),
                       lambda q: q.update(source_url='http://example.test/quote'),
                       lambda q: q.update(valid_until='2026-11-15T07:00:00Z'),
                       lambda q: q.update(observed_at='2026-11-13T07:00:00')):
            q = synthetic_quote(); mutate(q)
            with self.assertRaises(ValidationError): SupplierQuote.model_validate(q)
        with self.assertRaises(ValidationError): QuoteFile.model_validate({'schema_version': 1, 'quotes': [synthetic_quote(), synthetic_quote()]})

    def test_live_registry_never_contains_synthetic_test_quotes(self):
        registry = load_registry()
        self.assertFalse(any(q.source_url.startswith('https://example.test') for q in registry.quotes))

    def test_real_dated_fares_keep_independent_directions_and_unknown_group_total(self):
        b = body(); b.trip.destination = 'Hunza'; b.origin = 'Rawalpindi'
        line = fare_reference(b, 'hunza-reviewed-natco')
        self.assertEqual([leg['display_fare_minor'] for leg in line['fare_legs']], [400000,535000])
        self.assertTrue(line['scope_matches']); self.assertIsNone(line['amount'])
        b.trip.people = 6
        self.assertEqual(fare_reference(b, 'hunza-reviewed-natco')['fare_legs'], line['fare_legs'])
        b.origin = 'Islamabad'
        self.assertFalse(fare_reference(b, 'hunza-reviewed-natco')['scope_matches'])
        self.assertIsNone(fare_reference(b, 'skardu-reviewed-natco'))
