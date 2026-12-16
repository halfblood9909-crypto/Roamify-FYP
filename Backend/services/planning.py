"""Compatibility use case over the focused M3 agent pipeline."""
from Backend.catalog import catalog
from Backend.weather import forecast
from Backend.gemini import arrange
from Backend.schemas.trip import TripRequest
from Backend.schemas.plan import PlanV1
from Agents.errors import CatalogChoiceError
from Agents.orchestrator import run


def build_plan(trip: TripRequest) -> PlanV1:
    from Backend.product_mode import require_sample
    require_sample()
    return run(trip, catalog.snapshot(), forecast, arrange)
