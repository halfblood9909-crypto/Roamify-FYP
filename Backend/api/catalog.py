"""Read-only catalog lists. No generation or provider calls."""
import base64
import json
from typing import Annotated, Literal
from fastapi import APIRouter, HTTPException, Query
from pydantic import Field
from Backend.catalog import catalog
from Backend.schemas.catalog import CatalogId, Stay, Transport, Activity, ReviewedListing
from Backend.schemas.trip import Contract

router = APIRouter(prefix='/api/v2/catalog', tags=['catalog'])


class CatalogQuery(Contract):
    destination_id: Literal['hunza', 'skardu', 'murree', 'swat', 'lahore'] | None = None
    limit: Annotated[int, Field(strict=False, ge=1, le=50)] = 20
    cursor: Annotated[str, Field(max_length=1024)] | None = None
    source_type: Literal['sample', 'curated', 'provider'] | None = None


class CatalogItem(Contract):
    destination_id: CatalogId
    destination_name: str
    record: Stay | Transport | Activity | ReviewedListing


class CatalogPage(Contract):
    catalog_revision: str
    items: list[CatalogItem]
    next_cursor: str | None
    inventory_status: Literal['sample', 'curated', 'provider', 'mixed']


def list_catalog(kind, query):
    snapshot = catalog.snapshot()
    rows = []
    for destination in snapshot.destinations():
        if query.destination_id and destination['id'] != query.destination_id:
            continue
        if kind == 'activities':
            records = [*destination['activities'], *destination.get('activity_options', []), *destination.get('reviewed_activities', [])]
        elif kind == 'stays':
            records = [destination['hotel'], *destination.get('stay_options', []), *destination.get('reviewed_stays', [])]
        else:
            records = [destination['transport'], *destination.get('transport_options', []), *destination.get('reviewed_transport', [])]
        for record in records:
            if query.source_type and record['provenance']['source_type'] != query.source_type:
                continue
            rows.append({'destination_id': destination['id'], 'destination_name': destination['name'], 'record': record})
    rows.sort(key=lambda row: row['record']['id'])
    after = None
    if query.cursor:
        try:
            token = json.loads(base64.urlsafe_b64decode(query.cursor + '=' * (-len(query.cursor) % 4)))
            if (set(token) != {'revision', 'kind', 'destination', 'after', 'source'} or token['kind'] != kind
                    or token['source'] != query.source_type
                    or token['destination'] != query.destination_id or not isinstance(token['after'], str)):
                raise ValueError()
            if token['revision'] != snapshot.revision:
                raise HTTPException(409, detail='Catalog changed. Restart browsing from the first page.')
            after = token['after']
            if after not in {row['record']['id'] for row in rows}:
                raise ValueError()
        except HTTPException:
            raise
        except (ValueError, TypeError, KeyError):
            raise HTTPException(422, detail='Invalid catalog cursor.') from None
    available = [row for row in rows if after is None or row['record']['id'] > after]
    page = available[:query.limit]
    next_cursor = None
    if len(available) > query.limit:
        token = {'revision': snapshot.revision, 'kind': kind, 'destination': query.destination_id,
                 'after': page[-1]['record']['id'], 'source': query.source_type}
        next_cursor = base64.urlsafe_b64encode(json.dumps(token).encode()).decode().rstrip('=')
    source_types = {row['record']['provenance']['source_type'] for row in rows}
    status = next(iter(source_types)) if len(source_types) == 1 else 'mixed'
    return {'catalog_revision': snapshot.revision, 'items': page, 'next_cursor': next_cursor, 'inventory_status': status}


@router.get('/stays', response_model=CatalogPage)
def stays(query: Annotated[CatalogQuery, Query()]):
    return list_catalog('stays', query)


@router.get('/transport', response_model=CatalogPage)
def transport(query: Annotated[CatalogQuery, Query()]):
    return list_catalog('transport', query)


@router.get('/activities', response_model=CatalogPage)
def activities(query: Annotated[CatalogQuery, Query()]):
    return list_catalog('activities', query)
