"""Isolated export/import drill. Never stops or changes the main emulator."""
import os,sys,json,time,subprocess,secrets
from pathlib import Path
from uuid import uuid4
import httpx,psutil
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts.local_app import client_environment

def main():
 runtime=ROOT/'.local'/'restore-drill';runtime.mkdir(parents=True,exist_ok=True)
 project='demo-roamify-restore';config=runtime/'firebase.json';export=runtime/('export-'+uuid4().hex)
 config.write_text(json.dumps({'emulators':{'auth':{'host':'127.0.0.1','port':19099},'firestore':{'host':'127.0.0.1','port':18080},'hub':{'host':'127.0.0.1','port':14400},'logging':{'host':'127.0.0.1','port':14500},'ui':{'enabled':False},'singleProjectMode':True}}))
 for port in (19099,18080,14400,14500):
  assert not any(c.status==psutil.CONN_LISTEN and c.laddr.port==port for c in psutil.net_connections(kind='tcp')),'Isolated port occupied'
 env=client_environment();java=list((ROOT/'.local/tools/java21').glob('*/bin/java.exe'))
 if java:env.update(JAVA_HOME=str(java[0].parent.parent),PATH=str(java[0].parent)+os.pathsep+env.get('PATH',''))
 cli=['node.exe',str(ROOT/'Tools/node_modules/firebase-tools/lib/bin/firebase.js')]
 processes=[];logs=[]
 def start(importing=False):
  log=(runtime/('import.log' if importing else 'start.log')).open('w',encoding='utf-8');logs.append(log)
  args=cli+['emulators:start','--only','firestore,auth','--project',project,'--config',str(config)]
  if importing:args+=['--import',str(export)]
  proc=subprocess.Popen(args,cwd=ROOT,env=env,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW);processes.append(proc)
  deadline=time.monotonic()+120
  while time.monotonic()<deadline:
   if proc.poll() is not None:raise RuntimeError('Isolated emulator exited; inspect drill logs')
   try:
    if httpx.get('http://127.0.0.1:19099/',timeout=1).status_code==200 and httpx.get('http://127.0.0.1:18080/',timeout=1).status_code==200:return proc
   except httpx.HTTPError:pass
   time.sleep(.5)
  raise RuntimeError('Isolated emulator readiness timeout')
 def stop(proc):
  if proc.poll() is not None:return
  p=psutil.Process(proc.pid);children=p.children(recursive=True)
  assert str(Path(p.cwd()).resolve())==str(ROOT)
  for child in reversed(children):
   try:child.terminate()
   except psutil.NoSuchProcess:pass
  proc.terminate();psutil.wait_procs(children+[p],timeout=5)
 try:
  first=start();print('Isolated emulators ready.',flush=True)
  os.environ.update(FIRESTORE_EMULATOR_HOST='127.0.0.1:18080',FIREBASE_AUTH_EMULATOR_HOST='127.0.0.1:19099',FIRESTORE_PROJECT_ID=project,SAVED_TRIPS_ENABLED='true')
  from google.cloud import firestore
  from google.auth.credentials import AnonymousCredentials
  from Backend.repositories.saved_trips import SavedTripRepository
  from Backend.repositories.jobs import JobRepository
  from Backend.api.receipts import ReceiptRepository,ConfirmReceipt
  from Backend.security.identity import Identity
  from Backend.schemas.trip import TripRequest
  from Backend.schemas.saved_trips import SaveRequest
  from Backend.services.planning import build_plan
  from Backend.schemas.plan import to_v1
  from Backend.test_fixtures import unavailable_forecast,SAMPLE_GENERATION
  from Backend.clock import today_in_pakistan
  from datetime import timedelta
  from unittest.mock import patch
  password=secrets.token_urlsafe(20);email='restore-'+uuid4().hex+'@example.test'
  payload={'email':email,'password':password,'returnSecureToken':True};url='http://127.0.0.1:19099/identitytoolkit.googleapis.com/v1/accounts:'
  a=httpx.post(url+'signUp?key=demo-key',json=payload,timeout=10);a.raise_for_status();uid=a.json()['localId'];identity=Identity(uid=uid,anonymous=False)
  client=firestore.Client(project=project,credentials=AnonymousCredentials());repo=SavedTripRepository(client)
  startdate=today_in_pakistan()+timedelta(days=3);trip=TripRequest(destination='Hunza',start_date=startdate,end_date=startdate+timedelta(days=2),people=3,budget=100000)
  with patch('Backend.services.planning.forecast',side_effect=unavailable_forecast),patch('Backend.services.planning.arrange',return_value=(None,SAMPLE_GENERATION)):plan=to_v1(build_plan(trip))
  reservation=repo.reserve(identity,uuid4().hex,trip.model_dump(mode='json'));result=repo.publish(identity,reservation,plan)
  saved=repo.save(identity,SaveRequest(result_id=result['result_id'],expected_revision=result['revision']),uuid4().hex)
  receipts=ReceiptRepository(repo);receipt=receipts.confirm(identity,ConfirmReceipt(saved_id=saved['saved_id'],expected_revision=result['revision'],demo_acknowledged=True),uuid4().hex)
  job=JobRepository(repo).create(identity,uuid4().hex,trip.model_dump(mode='json'))
  cmd=cli+['emulators:export',str(export),'--project',project,'--config',str(config),'--force']
  exported=subprocess.run(cmd,cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=90);assert exported.returncode==0,'Export failed'
  client.close();stop(first);second=start(True)
  login=httpx.post(url+'signInWithPassword?key=demo-key',json=payload,timeout=10);login.raise_for_status();assert login.json()['localId']==uid
  client=firestore.Client(project=project,credentials=AnonymousCredentials());repo=SavedTripRepository(client)
  assert repo.open_saved(uid,saved['saved_id'])['plan']==plan
  assert ReceiptRepository(repo).read(uid,receipt['receipt_id'])==receipt
  assert JobRepository(repo).read(uid,job['id'])['state']=='queued'
  assert repo.result_ref(result['result_id']).get().to_dict()['receipt_refs']==1
  evidence={'project':project,'auth_login_restored':True,'same_uid':True,'saved_snapshot_identical':True,'receipt_identical':True,'queued_job_restored':True,'receipt_reference_preserved':True,'main_database_untouched':True}
  (ROOT/'Docs/backup-restore-evidence.json').write_text(json.dumps(evidence,indent=2));print(json.dumps(evidence),flush=True);client.close()
 finally:
  for p in reversed(processes):stop(p)
  for log in logs:log.close()
if __name__=='__main__':main()
