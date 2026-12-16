"""Restart only this workspace's recorded worker; Stop-Roamify disables supervision first."""
import json,subprocess,time
from scripts.local_app import ROOT,RUNTIME,read_state,verified,configure_local_accounts,client_environment

def enabled():
    try:return json.loads((RUNTIME/'worker-supervision.json').read_text(encoding='utf-8')).get('enabled') is True
    except (OSError,ValueError):return False

def main():
    configure_local_accounts();backoff=2
    while enabled():
        try:
            alive=any(e['name']=='worker' and verified(e) for e in read_state())
            if not alive and enabled():
                result=subprocess.run([str(ROOT/'.venv'/'Scripts'/'python.exe'),str(ROOT/'scripts'/'local_app.py'),'start','--no-browser'],
                    cwd=ROOT,env=client_environment(),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=30,creationflags=subprocess.CREATE_NO_WINDOW)
                if result.returncode==0:backoff=2;print('Owned worker restarted; expired leases will resume from checkpoints.',flush=True)
                else:backoff=min(30,backoff*2)
        except Exception:backoff=min(30,backoff*2)
        time.sleep(backoff)

if __name__=='__main__':main()
