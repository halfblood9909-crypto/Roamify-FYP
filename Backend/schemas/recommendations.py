from typing import Annotated, Literal
from pydantic import Field, model_validator
from Backend.schemas.trip import Contract, TripRequest
from Backend.schemas.plan import PlanV1
from Backend.schemas.providers import Generation

TIERS=('economy','standard','premium')

class Variant(Contract):
    tier:Literal['economy','standard','premium']
    plan:PlanV1

class RecommendationContent(Contract):
    schema_version:Literal[1]
    trip:TripRequest
    catalog_revision:str
    options:Annotated[list[Variant],Field(min_length=1,max_length=3)]
    unavailable_tiers:list[Literal['economy','standard','premium']]
    notice:str
    candidate_count:Annotated[int,Field(ge=1,le=5000)]
    policy_version:Literal['three-cost-bands-v1']
    ai_proposal:Generation

    @model_validator(mode='after')
    def consistent(self):
        if [o.tier for o in self.options]!=list(TIERS[:len(self.options)]) or self.unavailable_tiers!=list(TIERS[len(self.options):]):
            raise ValueError('Cost bands must be ordered with explicit missing tiers.')
        totals=[o.plan.total for o in self.options]
        if any(a>=b for a,b in zip(totals,totals[1:])):
            raise ValueError('Cost bands require distinct increasing group totals.')
        for o in self.options:
            if (o.plan.recommendation_tier!=o.tier or o.plan.trip!=self.trip or o.plan.catalog_revision!=self.catalog_revision
                    or o.plan.forecast!=self.options[0].plan.forecast):
                raise ValueError('Alternatives must share the exact trip, catalog and forecast snapshot.')
        return self
