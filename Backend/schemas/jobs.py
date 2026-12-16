"""M5 public job contracts; worker internals must never appear in these models."""
from typing import Annotated, Literal
from pydantic import Field, model_validator
from Backend.schemas.trip import Contract, TripRequest
from Backend.schemas.saved_trips import ResourceId, Revision

JobState = Literal['queued', 'running', 'succeeded', 'failed', 'cancelled']
JobStage = Literal['queued', 'planning', 'publishing', 'complete']
JobError = Literal['DEADLINE_EXCEEDED', 'ATTEMPTS_EXHAUSTED', 'PLANNING_FAILED']


class CreateJobRequest(Contract):
    trip: TripRequest
    mode:Literal['single','three_plans']='single'


class JobStatus(Contract):
    id: ResourceId
    state: JobState
    stage: JobStage
    attempt: Annotated[int, Field(ge=0, le=3)]
    result_id: ResourceId | None = None
    result_revision: Revision | None = None
    error_code: JobError | None = None
    poll_after_ms: Annotated[int, Field(ge=1000, le=10000)] | None = None
    recommendation_set_id:ResourceId | None=None

    @model_validator(mode='after')
    def consistent_state(self):
        terminal = self.state in ('succeeded', 'failed', 'cancelled')
        if terminal != (self.stage == 'complete'):
            raise ValueError('Terminal jobs must have complete stage.')
        if terminal == (self.poll_after_ms is not None):
            raise ValueError('Only active jobs provide polling intervals.')
        if self.state == 'succeeded':
            if (bool(self.result_id)==bool(self.recommendation_set_id)) or not self.result_revision or self.error_code:
                raise ValueError('Success requires an immutable result reference.')
        elif self.result_id is not None or self.result_revision is not None or self.recommendation_set_id is not None:
            raise ValueError('Only success exposes a result.')
        if (self.state == 'failed') != (self.error_code is not None):
            raise ValueError('Only failed jobs provide a safe error code.')
        if self.state == 'queued' and self.stage != 'queued':
            raise ValueError('Queued jobs must have queued stage.')
        if self.state == 'running' and (self.stage not in ('planning', 'publishing') or self.attempt == 0):
            raise ValueError('Running jobs require an attempt and active stage.')
        return self
