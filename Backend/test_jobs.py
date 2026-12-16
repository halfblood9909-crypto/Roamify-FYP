import unittest
from pydantic import ValidationError
from Backend.schemas.jobs import JobStatus


class JobContractTests(unittest.TestCase):
    def status(self, **changes):
        return JobStatus.model_validate(dict(id='a'*32, state='queued', stage='queued', attempt=0, poll_after_ms=1500) | changes)

    def test_active_and_success(self):
        self.status()
        self.status(state='running',stage='planning',attempt=1)
        self.status(state='succeeded',stage='complete',attempt=1,poll_after_ms=None,result_id='b'*32,result_revision='c'*64)

    def test_terminal_does_not_poll(self):
        for state in ('failed','cancelled'):
            with self.assertRaises(ValidationError):
                self.status(state=state,stage='complete',error_code='PLANNING_FAILED' if state=='failed' else None)
        self.status(state='cancelled',stage='complete',poll_after_ms=None)
        self.status(state='failed',stage='complete',poll_after_ms=None,error_code='DEADLINE_EXCEEDED')

    def test_partial_or_premature_results_rejected(self):
        for changes in ({'result_id':'b'*32},{'state':'succeeded','stage':'complete','poll_after_ms':None}):
            with self.assertRaises(ValidationError): self.status(**changes)

    def test_internal_fields_and_impossible_stages_rejected(self):
        for changes in ({'owner_uid':'other'},{'lease_token':'secret'},{'state':'running','stage':'queued','attempt':1},{'attempt':True},{'error_code':'raw provider secret'}):
            with self.assertRaises(ValidationError): self.status(**changes)
