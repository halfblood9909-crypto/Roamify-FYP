"""Catalog snapshot and strict ID-only boundary for future agent output."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict
from Backend.schemas.catalog import Destination


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    stay_id: str
    transport_id: str
    activity_ids: list[str]


class Catalog:
    def __init__(self, records):
        # Preserve old revision hashes when optional v2 fields were never present.
        self._records = [Destination.model_validate(record).model_dump(mode='json', exclude_unset=True) for record in records]
        ids = []
        for destination in self._records:
            ids.append(destination['id'])
            for record in [destination['hotel'], destination['transport'], *destination['activities'], *destination.get('activity_options', []),
                           *destination.get('stay_options', []), *destination.get('transport_options', []),
                           *destination.get('reviewed_stays', []), *destination.get('reviewed_transport', []), *destination.get('reviewed_activities', [])]:
                ids.append(record['id'])
        if len(ids) != len(set(ids)):
            raise ValueError('Catalog IDs must be unique.')
        names = [record['name'] for record in self._records]
        if not names or len(names) != len(set(names)):
            raise ValueError('Catalog destinations must be nonempty and unique.')
        serialized = json.dumps(self._records, sort_keys=True, separators=(',', ':'))
        self.revision = hashlib.sha256(serialized.encode()).hexdigest()[:16]

    def destinations(self):
        return deepcopy(self._records)

    def destination(self, name):
        return deepcopy(next(d for d in self._records if d['name'] == name))

    def resolve(self, destination_name, proposal, day_count):
        return resolve_destination(self.destination(destination_name), proposal, day_count)


def resolve_destination(destination, proposal, day_count):
    """Validate against the provided pinned snapshot, never a fresh database read."""
    selection = Selection.model_validate(proposal)
    activities = {a['id']: a for a in [*destination['activities'], *destination.get('activity_options', [])]}
    stays = {a['id']: a for a in [destination['hotel'], *destination.get('stay_options', [])]}
    routes = {a['id']: a for a in [destination['transport'], *destination.get('transport_options', [])]}
    if selection.stay_id not in stays:
        raise ValueError('Stay is not approved for this destination.')
    if selection.transport_id not in routes:
        raise ValueError('Transport is not approved for this destination.')
    if len(selection.activity_ids) != day_count:
        raise ValueError('Exactly one approved activity is required per trip day.')
    if any(item not in activities for item in selection.activity_ids):
        raise ValueError('Activity is not approved for this destination.')
    return stays[selection.stay_id], routes[selection.transport_id], [activities[item] for item in selection.activity_ids]


