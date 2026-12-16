"""Only approved per-person return routes, ranked by whole-group cost."""
from Backend.schemas.catalog import Transport
from Agents.contracts import RankedTransport
from Agents.errors import CatalogChoiceError, PlanningOptionsError


def rank_transport(trip, destination):
    ranked = []
    for raw in [destination['transport'], *destination.get('transport_options', [])]:
        record = Transport.model_validate(raw)
        if record.provenance.availability == 'unavailable':
            continue
        ranked.append(RankedTransport(record=record, subtotal=record.return_price*trip.people,
            reason=f'{trip.people} traveller(s) × PKR {record.return_price} return from Islamabad.'))
    ranked.sort(key=lambda item: (item.subtotal, item.record.id))
    if trip.transport_id and trip.transport_id not in {item.record.id for item in ranked}:
        raise CatalogChoiceError('transport_id')
    if not ranked:
        raise PlanningOptionsError('NO_TRANSPORT_OPTIONS', 'No eligible priced return route is available for this destination.')
    return ranked
