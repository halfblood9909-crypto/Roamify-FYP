"""Booking.com Demand 3.2 read-only availability setup.

Availability is preliminary. No booking/preview tokens are saved or exposed,
no orders are created, and no availability amount enters authoritative costing.
"""
import json
import os
from datetime import timedelta
from typing import Annotated, Literal

import httpx
from pydantic import Field, SecretStr, field_validator, model_validator
from Backend.clock import today_in_pakistan
from Backend.schemas.trip import Contract, iso_date
from Backend.schemas.catalog import CatalogId
import Backend.settings  # Load the existing server .env without overwriting environment.

HOSTS = {'sandbox': 'https://demandapi-sandbox.booking.com/3.2',
         'production': 'https://demandapi.booking.com/3.2'}
REQUIRED = ['BOOKING_DEMAND_API_TOKEN', 'BOOKING_DEMAND_AFFILIATE_ID']
SANDBOX_HOTELS = {'booking-sandbox-orion': 10507360, 'booking-sandbox-multiroom': 4462291}


class SupplierAccessError(ValueError):
    """Only fixed error codes may leave the adapter; never provider bodies/keys."""


class BookingAccess(Contract):
    enabled: bool
    environment: Literal['sandbox', 'production']
    token: SecretStr
    affiliate_id: SecretStr

    @property
    def configured(self):
        return bool(self.token.get_secret_value() and self.affiliate_id.get_secret_value())


def access():
    enabled = os.getenv('BOOKING_DEMAND_ENABLED', 'false').strip().lower()
    environment = os.getenv('BOOKING_DEMAND_ENVIRONMENT', 'sandbox').strip()
    token = os.getenv('BOOKING_DEMAND_API_TOKEN', '').strip()
    affiliate = os.getenv('BOOKING_DEMAND_AFFILIATE_ID', '').strip()
    if (enabled not in {'true', 'false'} or environment not in HOSTS
            or len(token) > 8192 or any(ord(c) < 33 or ord(c) > 126 for c in token)
            or (affiliate and (not affiliate.isascii() or not affiliate.isdigit() or len(affiliate) > 20))):
        raise SupplierAccessError('SUPPLIER_CONFIGURATION_INVALID')
    return BookingAccess(enabled=enabled == 'true', environment=environment,
                         token=SecretStr(token), affiliate_id=SecretStr(affiliate))


def readiness():
    try:
        config = access()
        missing = [key for key, value in zip(REQUIRED, [config.token, config.affiliate_id]) if not value.get_secret_value()]
        hotel = {'provider': 'booking_demand', 'environment': config.environment, 'enabled': config.enabled,
                 'credentials_present': config.configured, 'missing_variables': missing,
                 'status': 'disabled' if not config.enabled else 'credentials_missing' if missing else 'configured_untested'}
    except SupplierAccessError:
        hotel = {'provider': 'booking_demand', 'status': 'configuration_invalid', 'credentials_present': False}
    return {'hotel': hotel,
            'transport': {'status': 'partner_access_required', 'adapter_implemented': False,
                          'requirements': ['Approved supplier API documentation and sandbox access',
                                           'Authentication method and credentials issued by provider',
                                           'Both dated route legs with complete mandatory fees and group availability']},
            'complete_live_costing_enabled': False,
            'notice': 'Configuration presence is not a successful supplier connection. Sandbox data is not a real quote.'}


class AvailabilityProbe(Contract):
    listing_id: CatalogId
    checkin: str
    checkout: str
    adults_per_room: Annotated[list[Annotated[int, Field(ge=1, le=20)]], Field(min_length=1, max_length=20)]
    booker_country: Annotated[str, Field(pattern=r'^[a-z]{2}$')]
    platform: Literal['desktop', 'mobile', 'android', 'ios', 'tablet']

    @field_validator('checkin', 'checkout')
    @classmethod
    def valid_date(cls, value):
        return str(iso_date(value))

    @model_validator(mode='after')
    def exact_allocation(self):
        start, end = iso_date(self.checkin), iso_date(self.checkout)
        if not today_in_pakistan() <= start <= today_in_pakistan() + timedelta(days=500):
            raise ValueError('Check-in must be today or within 500 days.')
        if not 1 <= (end-start).days <= 14 or sum(self.adults_per_room) > 20:
            raise ValueError('Use 1–14 nights and at most 20 adults with explicit room allocation.')
        return self


def payload(probe, environment):
    # Only locally mapped real property IDs; no arbitrary caller URLs or IDs.
    if environment == 'sandbox':
        if probe.listing_id not in SANDBOX_HOTELS:
            raise SupplierAccessError('SUPPLIER_ENVIRONMENT_MISMATCH')
        identifier = SANDBOX_HOTELS[probe.listing_id]
    else:
        if probe.listing_id in SANDBOX_HOTELS:
            raise SupplierAccessError('SUPPLIER_ENVIRONMENT_MISMATCH')
        from Backend.api.pricing import FILE
        try:
            rows = json.loads(FILE.with_name('provider-hotel-snapshots.json').read_text(encoding='utf-8-sig'))['offers']
            row = next((r for r in rows if r['id'] == probe.listing_id), None)
            if not row:
                raise ValueError()
            identifier = int(row['id'].rsplit('-', 1)[1])
            if identifier <= 0:
                raise ValueError()
        except (ValueError, KeyError, OSError, TypeError):
            raise SupplierAccessError('HOTEL_MAPPING_REQUIRED') from None
    return {'accommodations': [identifier], 'checkin': probe.checkin, 'checkout': probe.checkout,
            'currency': 'PKR', 'booker': {'country': probe.booker_country, 'platform': probe.platform},
            'guests': {'number_of_adults': sum(probe.adults_per_room), 'number_of_rooms': len(probe.adults_per_room),
                       'allocation': [{'number_of_adults': n, 'children': []} for n in probe.adults_per_room]},
            'extras': ['extra_charges']}


def probe_availability(probe, client=None):
    config = access()
    if not config.enabled:
        raise SupplierAccessError('SUPPLIER_DISABLED')
    if not config.configured:
        raise SupplierAccessError('SUPPLIER_CREDENTIALS_MISSING')
    body = payload(probe, config.environment)
    owned = client is None
    client = client or httpx.Client(timeout=httpx.Timeout(7, connect=3), follow_redirects=False, trust_env=False)
    try:
        with client.stream('POST', HOSTS[config.environment] + '/accommodations/availability',
                           headers={'Authorization': 'Bearer ' + config.token.get_secret_value(),
                                    'X-Affiliate-Id': config.affiliate_id.get_secret_value()},
                           json=body, follow_redirects=False, timeout=httpx.Timeout(7, connect=3)) as response:
            if response.status_code != 200:
                code = {401: 'SUPPLIER_UNAUTHORIZED', 403: 'SUPPLIER_ACCESS_DENIED', 429: 'SUPPLIER_RATE_LIMITED'}.get(
                    response.status_code, 'SUPPLIER_UNAVAILABLE')
                raise SupplierAccessError(code)
            chunks = bytearray()
            for chunk in response.iter_bytes():
                chunks.extend(chunk)
                if len(chunks) > 1_000_000:
                    raise SupplierAccessError('SUPPLIER_RESPONSE_TOO_LARGE')
            data = json.loads(chunks)
            if not isinstance(data, dict) or not isinstance(data.get('data'), list) or data.get('errors'):
                raise SupplierAccessError('SUPPLIER_INVALID_RESPONSE')
            # Diagnostics only. Do not mistake per-product prices for the group total.
            rows = data['data']
            expected_id = body['accommodations'][0]
            if any(not isinstance(r, dict) or r.get('id') != expected_id or not isinstance(r.get('products'), list) for r in rows):
                raise SupplierAccessError('SUPPLIER_INVALID_RESPONSE')
            products = [p for row in rows for p in row['products']]
            if any(not isinstance(p, dict) for p in products):
                raise SupplierAccessError('SUPPLIER_INVALID_RESPONSE')
            return {'status': 'availability_received' if products else 'no_availability',
                    'environment': config.environment, 'sandbox_data': config.environment == 'sandbox',
                    'accommodations_received': len(rows), 'products_received': len(products),
                    'products_with_charge_details': sum(isinstance(p.get('price'), dict)
                        and isinstance(p['price'].get('charges'), list) for p in products),
                    'complete_quote': False, 'total_minor': None,
                    'next_step': 'Validate actual response mapping and obtain final order-preview permission before accepting complete hotel quotes.'}
    except httpx.TimeoutException:
        raise SupplierAccessError('SUPPLIER_TIMEOUT') from None
    except httpx.HTTPError:
        raise SupplierAccessError('SUPPLIER_UNAVAILABLE') from None
    except (ValueError, KeyError, TypeError) as error:
        if isinstance(error, SupplierAccessError):
            raise
        raise SupplierAccessError('SUPPLIER_INVALID_RESPONSE') from None
    finally:
        if owned:
            client.close()
