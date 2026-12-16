from typing import Annotated
from pydantic import Field
from Backend.schemas.trip import Contract, Money, PositiveInt


class Costs(Contract):
    accommodation: Money
    transport: Money
    activities: Money
    meals: Money


class CostSummary(Contract):
    rooms: PositiveInt
    costs: Costs
    total: Money
    remaining: Annotated[int, Field(strict=True)]
    within_budget: bool
