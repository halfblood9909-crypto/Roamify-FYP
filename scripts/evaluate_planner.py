"""Reproducible FYP comparison: one catalog/forecast snapshot per destination."""
import argparse,json,sys
from datetime import timedelta,datetime,timezone
from pathlib import Path
from time import perf_counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from Backend.catalog import catalog
from Backend.clock import today_in_pakistan
from Backend.schemas.trip import TripRequest
from Backend.weather import forecast
from Backend.gemini import arrange
from Agents.orchestrator import run
from Backend.test_fixtures import unavailable_forecast,SAMPLE_GENERATION

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--live',action='store_true',help='One Gemini/forecast call per destination');parser.add_argument('--output',default='Docs/evaluation-latest.json');args=parser.parse_args()
 snapshot=catalog.snapshot();start=today_in_pakistan()+timedelta(days=3);rows=[]
 for destination in ('Hunza','Skardu','Murree','Swat','Lahore'):
  trip=TripRequest(destination=destination,start_date=start,end_date=start+timedelta(days=2),people=3,budget=100000)
  weather=forecast(destination,start,trip.end_date) if args.live else unavailable_forecast(destination,start,trip.end_date)
  fixed_weather=lambda *_:weather
  variants={}
  for label,provider in [('baseline',lambda *a,**kw:(None,SAMPLE_GENERATION)),*([('live',arrange)] if args.live else [])]:
   began=perf_counter();plan=run(trip,snapshot,fixed_weather,provider)
   variants[label]={'seconds':round(perf_counter()-began,3),'generation':plan.generation.model_dump(mode='json'),'total':plan.total,'within_budget':plan.within_budget,'rooms':plan.rooms,'activities':[d.activity.id for d in plan.days],'weather_status':plan.forecast.status,'cheapest_feasible_total':plan.planning.cheapest_feasible_total}
  rows.append({'trip':trip.model_dump(mode='json',exclude_none=True),'variants':variants})
  print(destination+': '+', '.join(k+'='+v['generation']['status'] for k,v in variants.items()),flush=True)
 report={'recorded_at':datetime.now(timezone.utc).isoformat(),'mode':'live' if args.live else 'offline','catalog_revision':snapshot.revision,'method':'Same catalog and dated forecast per pair. One sample per variant; service-only latency excludes initial forecast lookup, HTTP, queue and browser. Not a quality or statistical latency benchmark.','cases':rows}
 Path(args.output).write_text(json.dumps(report,indent=2),encoding='utf-8')
if __name__=='__main__':main()
