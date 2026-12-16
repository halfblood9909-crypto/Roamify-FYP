import copy,unittest
from datetime import timedelta
from unittest.mock import patch,MagicMock
from fastapi.testclient import TestClient
from Backend.main import app
from Backend.test_admin_quotes import fixture,NOW
from Backend.schemas.admin_quote import AdminQuoteDraft
from Backend.services.real_costing import RealPlanRequest,build
from Backend.repositories.saved_trips import digest
from Backend.security.identity import signed_identity,Identity

def request():
    q=fixture()
    return RealPlanRequest.model_validate({'trip':{k:q[k] for k in ('destination','start_date','end_date','people')}|{'budget':1000},'rooms':2,'origin':'Islamabad','adults_only_confirmed':True})
def record(id,kind='stay',base=10000,covered=True):
    q=fixture(kind);q['pricing']['display_amount_minor']=base
    if kind=='stay' and covered:q.update(covers_meals=True,covers_local_transfers=True,covers_activities=True,inclusions='SYNTHETIC package explicitly includes all meals, transfers and activities for every adult and trip date.')
    model=AdminQuoteDraft.model_validate(q)
    return (id,{'quote':model.model_dump(),'revision':1,'status':'published','reviewed_by':'test-admin','evidence_sha256':digest(model.evidence),'total_minor':model.reviewed_total(NOW)})

class RealCostingTests(unittest.TestCase):
    def test_three_distinct_tiers_and_exact_integer_totals(self):
        r=build(request(),[record('hotel1',base=10000),record('hotel2',base=20000),record('hotel3',base=30000),record('bus','transport')],NOW)
        self.assertEqual([p['total_minor'] for p in r['plans']],[38000,48000,58000])
        self.assertTrue(all(p['within_budget'] for p in r['plans']))
        self.assertIsNone(r['total'])
    def test_missing_meals_or_activity_never_become_zero(self):
        r=build(request(),[record('hotel',covered=False),record('bus','transport')],NOW)
        self.assertEqual(r['status'],'incomplete');self.assertTrue(all(p['total_minor'] is None for p in r['plans']))
        self.assertTrue(any('meals' in m for m in r['missing']))
        q=record('hotel',covered=True);q[1]['quote']['covers_activities']=False
        r=build(request(),[q,record('bus','transport')],NOW)
        self.assertTrue(any('activity' in m for m in r['missing']))
    def test_two_price_levels_do_not_invent_standard(self):
        r=build(request(),[record('hotel1'),record('hotel2',base=20000),record('bus','transport')],NOW)
        self.assertEqual([p['status'] for p in r['plans']],['available','unavailable','available'])
        self.assertIsNone(r['plans'][1]['within_budget'])
    def test_only_one_option_is_not_repeated_as_three_plans(self):
        r=build(request(),[record('hotel1'),record('bus','transport')],NOW)
        self.assertEqual([p['status'] for p in r['plans']],['available','unavailable','unavailable'])
    def test_scope_origin_rooms_party_and_expiry_are_enforced(self):
        rows=[record('hotel'),record('bus','transport')]
        for b in [request().model_copy(update={'rooms':1}),request().model_copy(update={'origin':'Wrong city'}),request().model_copy(update={'adults_only_confirmed':False})]:
            self.assertEqual(build(b,rows,NOW)['status'],'incomplete')
        self.assertEqual(build(request(),rows,NOW+timedelta(hours=2))['status'],'incomplete')
        rows[0][1]['status']='revoked';self.assertEqual(build(request(),rows,NOW)['status'],'incomplete')
    def test_over_budget_is_shown_honestly(self):
        b=request();b.trip.budget=1
        p=build(b,[record('hotel'),record('bus','transport')],NOW)['plans'][0]
        self.assertFalse(p['within_budget']);self.assertLess(p['remaining_minor'],0)
    def test_integrity_failures_are_not_substituted(self):
        row=record('hotel');row[1]['total_minor']+=1
        with self.assertRaises(ValueError):build(request(),[row,record('bus','transport')],NOW)
    def test_standalone_services_and_daily_activity_coverage(self):
        rows=[record('hotel',covered=False),record('bus','transport')]
        for kind in ('meal','transfer'):
            q=fixture('activity');q.update(category=kind,rooms=None,room_type='',full_service_confirmed=True,supplier_terms='SYNTHETIC full trip confirmed group service.')
            m=AdminQuoteDraft.model_validate(q);rows.append((kind,{'quote':m.model_dump(),'status':'published','revision':1,'reviewed_by':'test','evidence_sha256':digest(m.evidence),'total_minor':m.reviewed_total(NOW)}))
        b=request()
        for i in range(3):
            q=fixture('activity');day=str(b.trip.start_date+timedelta(days=i));q.update(start_date=day,end_date=day,rooms=None,room_type='')
            m=AdminQuoteDraft.model_validate(q);rows.append(('activity'+str(i),{'quote':m.model_dump(),'status':'published','revision':1,'reviewed_by':'test','evidence_sha256':digest(m.evidence),'total_minor':m.reviewed_total(NOW)}))
        self.assertEqual(build(b,rows,NOW)['plans'][0]['total_minor'],90500)
        self.assertEqual(build(b,rows[:-1],NOW)['status'],'incomplete')
    def test_balanced_tier_exists_for_multiple_binary_component_choices(self):
        rows=[record('h1'),record('h2',base=20000),record('b1','transport'),record('b2','transport',base=30000)]
        totals=[p['total_minor'] for p in build(request(),rows,NOW)['plans']]
        self.assertTrue(totals[0]<totals[1]<totals[2])
    def test_browser_totals_rejected_and_owner_auth_required(self):
        c=TestClient(app)
        self.assertEqual(c.post('/api/real/plans',json={}).status_code,401)
        app.dependency_overrides[signed_identity]=lambda:Identity(uid='test',anonymous=False)
        try:self.assertEqual(c.post('/api/real/plans',json=request().model_dump(mode='json')|{'total_minor':1},headers={'Idempotency-Key':'costing-test-1234567'}).status_code,422)
        finally:app.dependency_overrides.clear()
    def test_full_package_can_be_cheaper_than_a_lower_hotel_component(self):
        rows=[record('cheap-hotel',covered=False),record('included-hotel',base=30000),record('bus','transport')]
        for kind in ('meal','transfer','activity'):
            q=fixture('activity');q.update(category=kind,rooms=None,room_type='',full_service_confirmed=True,supplier_terms='SYNTHETIC all required services for every trip date and adult.')
            m=AdminQuoteDraft.model_validate(q);rows.append((kind,{'quote':m.model_dump(),'status':'published','revision':1,'reviewed_by':'test','evidence_sha256':digest(m.evidence),'total_minor':m.reviewed_total(NOW)}))
        r=build(request(),rows,NOW)
        self.assertEqual(r['plans'][0]['total_minor'],58000)
        self.assertIn('included-hotel',[c['quote_id'] for c in r['plans'][0]['components']])
    def test_partial_meal_service_cannot_complete_a_trip(self):
        q=fixture('activity');q.update(category='meal',rooms=None,room_type='',supplier_terms='Breakfast only, not lunch or dinner.')
        with self.assertRaises(ValueError):AdminQuoteDraft.model_validate(q).reviewed_total(NOW)
