"""Gemini arranges approved IDs. Server catalog records remain authoritative."""
import json
import re
import httpx
from time import monotonic
from Backend.catalog import Selection
from Backend.repositories.catalog_snapshot import resolve_destination
from Backend.settings import gemini_key, gemini_model
from Backend.provider_errors import gemini_failure_code


def arrange(trip, destination, weather, *, client=None, allowed_by_date=None, deadline=None):
    key = gemini_key()
    if not key:
        return None, {'method': 'deterministic', 'status': 'not_configured', 'catalog_validated': True, 'code': 'GEMINI_NOT_CONFIGURED',
                      'message': 'AI planning is not configured. This itinerary uses the sample planning rules.'}
    model = gemini_model()
    fallback = {'method': 'deterministic', 'status': 'fallback', 'catalog_validated': True,
                'message': 'AI planning was unavailable or its output could not be verified. Sample planning rules were used.'}
    if not re.fullmatch(r'[a-zA-Z0-9.\-]+', model): return None, fallback | {'code': 'GEMINI_INVALID_CONFIG'}
    count = (trip.end_date - trip.start_date).days + 1
    destination = {key: value for key, value in destination.items() if key not in {'reviewed_stays', 'reviewed_transport', 'reviewed_activities'}}
    prompt = ('Arrange one approved activity per trip day, in date order. Return ONLY stay_id, transport_id and activity_ids. '
              'Use only IDs from this destination. Repeats are allowed when necessary. Never add prices, inventory, prose or booking promises. '
              'Consider supplied weather only on dates with forecasts; do not infer missing conditions or activity opening hours. '
              'Keep activities varied and consider the whole-group budget using catalog estimates. Weather does not establish road safety.\n'
              + 'When dated allowlists are supplied, the activity at each array index MUST belong to that date. '
              + json.dumps({'trip': trip.model_dump(mode='json'), 'day_count': count, 'catalog': destination,
                            'weather': weather, 'dated_allowlists': allowed_by_date}))
    schema = {'type': 'object', 'properties': {
        'stay_id': {'type': 'string', 'enum': [destination['hotel']['id'], *[s['id'] for s in destination.get('stay_options', [])]]},
        'transport_id': {'type': 'string', 'enum': [destination['transport']['id'], *[r['id'] for r in destination.get('transport_options', [])]]},
        'activity_ids': {'type': 'array', 'minItems': count, 'maxItems': count,
                         'items': {'type': 'string', 'enum': [a['id'] for a in [*destination['activities'], *destination.get('activity_options', [])]]}},
    }, 'required': ['stay_id', 'transport_id', 'activity_ids'], 'additionalProperties': False}
    owned = client is None
    client = client or httpx.Client(timeout=httpx.Timeout(7, connect=3), follow_redirects=False)
    try:
        # At most one repair for invalid model JSON/IDs; provider failures are not retried.
        for attempt in range(2):
            remaining = deadline-monotonic() if deadline is not None else None
            if remaining is not None and remaining < .3:
                return None, fallback | {'code': 'GEMINI_TIMEOUT'}
            payload = {'contents': [{'role': 'user', 'parts': [{'text': prompt}]}],
                       'generationConfig': {'maxOutputTokens': 2048, 'responseFormat': {'text': {'mimeType': 'APPLICATION_JSON', 'schema': schema}}}}
            response = client.post(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
                                   headers={'x-goog-api-key': key}, json=payload,
                                   **({'timeout': httpx.Timeout(min(7,remaining/2),connect=min(3,remaining/2))} if remaining is not None else {}))
            response.raise_for_status()
            if deadline is not None and monotonic() > deadline:
                return None, fallback | {'code': 'GEMINI_TIMEOUT'}
            try:
                candidate = response.json()['candidates'][0]
                if candidate.get('finishReason') != 'STOP': raise ValueError('Incomplete output')
                text = ''.join(part.get('text', '') for part in candidate['content']['parts'] if not part.get('thought'))
                # Pydantic also rejects extra/model-supplied price fields.
                selection = Selection.model_validate_json(text)
                resolve_destination(destination, selection.model_dump(), count)
                if allowed_by_date is not None and (len(allowed_by_date) != count or any(
                        id not in day['allowed_activity_ids'] for id, day in zip(selection.activity_ids, allowed_by_date))):
                    raise ValueError('Activity is not eligible on this date.')
                return selection.model_dump(), {'method': 'gemini', 'status': 'assisted', 'model': model,
                                                'catalog_validated': True, 'message': 'Gemini arranged approved sample activities. All prices and totals come from the server catalog.'}
            except (ValueError, KeyError, IndexError, TypeError):
                if attempt == 0: prompt += '\nPrevious response failed validation. Return a complete ID-only object matching the schema and day count.'
        return None, fallback | {'code': 'GEMINI_INVALID_OUTPUT'}
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as error:
        return None, fallback | {'code': gemini_failure_code(error)}
    finally:
        if owned: client.close()
