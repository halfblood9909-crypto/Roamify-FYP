from typing import Literal
from pydantic import Field
from Backend.schemas.trip import Contract, Money, PositiveInt
from Backend.schemas.catalog import Stay, Transport, CatalogId


class RankedStay(Contract):
    record: Stay
    rooms: PositiveInt
    subtotal: Money
    reason: str


class RankedTransport(Contract):
    record: Transport
    subtotal: Money
    reason: str


class DayEligibility(Contract):
    date: str
    allowed_activity_ids: list[CatalogId]
    restricted: bool
    reason: str


class RankExplanation(Contract):
    id: CatalogId
    name: str
    group_subtotal: Money
    reason: str


class PlanningReport(Contract):
    policy_version: Literal['weather-options-v1'] = 'weather-options-v1'
    ranked_stays: list[RankExplanation]
    ranked_transport: list[RankExplanation]
    activity_decisions: list[DayEligibility]
    cheapest_feasible_total: Money
    proposed_total: Money
    budget_adjusted: bool
    selection_source: Literal['gemini', 'deterministic', 'budget_baseline']
    explanation: str
    cautions: list[str] = Field(default_factory=list)
