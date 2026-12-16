"""Own the temporary QA server/accounts and always clean up this run's records."""
import subprocess,sys,time,json,re
from pathlib import Path
from urllib.request import urlopen
from scripts.g5_live_qa import prepare,cleanup
from scripts.admin_browser_fixture import main as fixtures

def account_command(command):
    previous=sys.argv;sys.argv=['admin_browser_fixture',command]
    try:fixtures()
    finally:sys.argv=previous

def main():
    if Path('.local/admin-browser-fixture.json').exists() or Path('.local/g5-live-qa.json').exists():
        raise RuntimeError('A previous fixture needs explicit cleanup first; refusing to reuse unknown test state.')
    server=None;passed=False
    with Path('.local/g5-live-server.log').open('w',encoding='utf-8') as log:
        try:
            account_command('prepare');prepare()
            server=subprocess.Popen([sys.executable,'-m','scripts.g5_live_qa','serve'],stdout=log,stderr=log)
            deadline=time.monotonic()+30
            while time.monotonic()<deadline:
                if server.poll() is not None:raise RuntimeError('Isolated server failed; inspect the private local log.')
                try:
                    with urlopen('http://127.0.0.1:8002/health',timeout=1) as r:
                        if json.load(r).get('isolated_qa'):break
                except Exception:time.sleep(.25)
            else:raise RuntimeError('Isolated server did not become ready.')
            outcome=subprocess.run(['node','scripts/verify_g5_live_browser.mjs'],timeout=600,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace')
            safe=re.sub(r'Bearer\s+[A-Za-z0-9._~-]+','Bearer [redacted]',outcome.stdout,flags=re.I)
            safe=re.sub(r'eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+','[redacted token]',safe)
            print(safe,flush=True)
            if outcome.returncode:raise RuntimeError('G5 browser flow did not pass; see the private failure summary.')
            passed=True
        finally:
            if server:
                server.terminate()
                try:server.wait(timeout=10)
                except subprocess.TimeoutExpired:server.kill();server.wait(timeout=5)
            # Preserve fixture identities if storage cleanup fails so a later
            # verified cleanup can still identify the exact owners safely.
            cleanup();account_command('cleanup')
            if passed:
                result=Path('Docs/g5-live-browser.json');proof=json.loads(result.read_text());proof['qa_server_stopped']=server is not None and server.poll() is not None;proof['qa_records_and_accounts_removed']=not Path('.local/g5-live-qa.json').exists() and not Path('.local/admin-browser-fixture.json').exists();result.write_text(json.dumps(proof,indent=2),encoding='utf-8')

if __name__=='__main__':main()
