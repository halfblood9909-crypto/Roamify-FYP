"""Rank whole-stay cost, accounting for room capacity, then stable ID."""
from Backend.schemas.catalog import Stay
from Agents.contracts import RankedStay
from Agents.errors import CatalogChoiceError, PlanningOptionsError


def rank_stays(trip, destination):
    nights = (trip.end_date-trip.start_date).days
    ranked = []
    for raw in [destination['hotel'], *destination.get('stay_options', [])]:
        record = Stay.model_validate(raw)
        if record.provenance.availability == 'unavailable':
            continue
        rooms = (trip.people+record.room_capacity-1)//record.room_capacity
        subtotal = rooms*nights*record.nightly_price
        ranked.append(RankedStay(record=record, rooms=rooms, subtotal=subtotal,
            reason=f'{rooms} room(s) × {nights} nights × PKR {record.nightly_price}; capacity {record.room_capacity}.'))
    ranked.sort(key=lambda item: (item.subtotal, item.record.id))
    if trip.stay_id and trip.stay_id not in {item.record.id for item in ranked}:
        raise CatalogChoiceError('stay_id')
    if not ranked:
        raise PlanningOptionsError('NO_STAY_OPTIONS', 'No eligible priced stay is available for this destination.')
    return ranked
