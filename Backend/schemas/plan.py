from datetime import timedelta
from typing import Annotated, Literal
from pydantic import Field, model_validator
from Backend.schemas.trip import Contract, TripRequest, Money, PositiveInt
from Backend.schemas.catalog import Stay, Transport, Activity
from Backend.schemas.providers import Forecast, Generation
from Backend.schemas.costs import Costs
from Backend.services.costing import calculate_costs
from Agents.contracts import PlanningReport


class PlanDay(Contract):
    day: PositiveInt
    date: str
    activity: Activity
    note: str


class PlanV1(Contract):
    schema_version: Literal[1] = 1
    catalog_revision: str
    currency: Literal['PKR'] = 'PKR'
    amount_unit: Literal['whole_rupees'] = 'whole_rupees'
    generation: Generation
    trip: TripRequest
    nights: Annotated[int, Field(strict=True, ge=1, le=14)]
    rooms: PositiveInt
    hotel: Stay
    transport: Transport
    days: list[PlanDay]
    costs: Costs
    total: Money
    remaining: Annotated[int, Field(strict=True)]
    within_budget: bool
    mode: Literal['sample'] = 'sample'
    weather: str
    forecast: Forecast
    notice: str
    planning: PlanningReport | None = None
    recommendation_tier: Literal['economy','standard','premium'] | None = None

    @model_validator(mode='after')
    def consistency(self):
        if self.nights != (self.trip.end_date - self.trip.start_date).days or len(self.days) != self.nights + 1:
            raise ValueError('Plan duration does not match its brief.')
        expected = [str(self.trip.start_date + timedelta(days=i)) for i in range(self.nights + 1)]
        if [day.date for day in self.days] != expected or [day.day for day in self.days] != list(range(1, len(expected) + 1)):
            raise ValueError('Plan must cover every date once and in order.')
        records = [self.hotel, self.transport, *(day.activity for day in self.days)]
        if ((self.trip.stay_id and self.trip.stay_id != self.hotel.id)
                or (self.trip.transport_id and self.trip.transport_id != self.transport.id)):
            raise ValueError('Plan must respect explicit trip option preferences.')
        if any(not record.id.startswith(self.trip.destination.lower() + '-') for record in records):
            raise ValueError('Plan contains another destination\'s records.')
        actual = {day.date for day in self.forecast.days} | set(self.forecast.missing_dates)
        if actual != set(expected) or self.weather != self.forecast.message:
            raise ValueError('Forecast coverage does not match the trip.')
        summary = calculate_costs(self.trip, self.hotel, self.transport, [day.activity for day in self.days])
        if any(getattr(self, field) != getattr(summary, field) for field in ('rooms', 'costs', 'total', 'remaining', 'within_budget')):
            raise ValueError('Plan costs do not match server catalog quantities.')
        if self.planning:
            decisions = self.planning.activity_decisions
            if ([d.date for d in decisions] != expected or any(day.activity.id not in decision.allowed_activity_ids
                    for day, decision in zip(self.days, decisions))):
                raise ValueError('Published activities must match dated eligibility.')
            if self.planning.cheapest_feasible_total > self.total:
                raise ValueError('Feasible baseline cannot exceed a valid selected result.')
            for rows, record, value in [(self.planning.ranked_stays,self.hotel,self.costs.accommodation),
                                       (self.planning.ranked_transport,self.transport,self.costs.transport)]:
                if not any(r.id == record.id and r.group_subtotal == value for r in rows):
                    raise ValueError('Ranking explanation must match the selected group cost.')
        return self


def to_v1(plan: PlanV1) -> dict:
    """One compatibility serializer: preserve date strings and whole-PKR fields."""
    return plan.model_dump(mode='json', exclude_none=True) | {
        # Unknown forecast values must stay null, not disappear or become zero.
        'forecast': plan.forecast.model_dump(mode='json', exclude={'code'} if plan.forecast.code is None else set()),
    }
