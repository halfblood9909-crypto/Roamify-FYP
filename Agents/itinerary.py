"""Dated allowlists and deterministic feasible baseline."""
from Backend.repositories.catalog_snapshot import Selection, resolve_destination


def validate_arrangement(destination, proposal, decisions):
    selection = Selection.model_validate(proposal)
    if len(selection.activity_ids) != len(decisions) or any(
            activity not in decision.allowed_activity_ids for activity, decision in zip(selection.activity_ids, decisions)):
        raise ValueError('Activity is not eligible on its scheduled date.')
    return resolve_destination(destination, selection.model_dump(), len(decisions))


def deterministic_selection(destination, decisions, *, cheapest=False):
    activities = {r['id']: r for r in [*destination['activities'], *destination.get('activity_options', [])]}
    ids = [min(day.allowed_activity_ids, key=lambda id: (activities[id]['price'], id)) if cheapest
           else day.allowed_activity_ids[index % len(day.allowed_activity_ids)] for index, day in enumerate(decisions)]
    return {'stay_id': destination['hotel']['id'], 'transport_id': destination['transport']['id'], 'activity_ids': ids}
