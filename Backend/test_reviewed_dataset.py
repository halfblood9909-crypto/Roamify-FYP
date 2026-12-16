import unittest,json
from copy import deepcopy
from pathlib import Path
from pydantic import ValidationError
from Backend.schemas.catalog import ReviewedListing,Destination
from Backend.repositories.catalog_snapshot import Catalog
from Backend.api.catalog import list_catalog,CatalogQuery

class ReviewedDatasetTests(unittest.TestCase):
 def setUp(self):self.data=json.loads(Path('Data/destinations.json').read_text(encoding='utf-8'))
 def test_all_destination_coverage_evidence_and_no_fake_zero_prices(self):
  self.assertEqual({d['name'] for d in self.data},{'Hunza','Skardu','Murree','Swat','Lahore'})
  ids=[]
  for d in self.data:
   for key,minimum in [('reviewed_stays',5),('reviewed_transport',3),('reviewed_activities',5)]:
    self.assertGreaterEqual(len(d[key]),minimum)
    for r in d[key]:
     ReviewedListing.model_validate(r);ids.append(r['id']);self.assertFalse(r['planning_eligible']);self.assertNotEqual(r['advertised_price'],0)
     self.assertTrue(r['provenance']['source_url'].startswith('https://'));self.assertTrue(r['provenance']['limitations'])
  self.assertEqual(len(ids),len(set(ids)))
 def test_activity_kind_units_and_suitability_validation(self):
  r=deepcopy(self.data[0]['reviewed_activities'][0])
  for change in [{'planning_eligible':True},{'kind':'stay'},{'suitability_basis':None},{'advertised_price':0}]:
   with self.assertRaises(ValidationError):ReviewedListing.model_validate(r|change)
  d=deepcopy(self.data[0]);d['reviewed_activities'][0]['kind']='transport'
  with self.assertRaises(ValidationError):Destination.model_validate(d)
 def test_curated_activities_are_browsable_and_paginated(self):
  first=list_catalog('activities',CatalogQuery(source_type='curated',limit=10))
  self.assertEqual(len(first['items']),10);self.assertEqual(first['inventory_status'],'curated')
  second=list_catalog('activities',CatalogQuery(source_type='curated',limit=10,cursor=first['next_cursor']))
  self.assertTrue(set(x['record']['id'] for x in first['items']).isdisjoint(x['record']['id'] for x in second['items']))
  for d in self.data:
   page=list_catalog('activities',CatalogQuery(source_type='curated',destination_id=d['id']))
   self.assertEqual(len(page['items']),5)
 def test_reference_update_does_not_rewrite_existing_snapshot(self):
  before=Catalog(self.data);original=before.destination('Hunza');modified=deepcopy(self.data)
  modified[0]['reviewed_activities'][0]['name']='Changed later reference'
  later=Catalog(modified);self.assertNotEqual(before.revision,later.revision);self.assertEqual(before.destination('Hunza'),original)
