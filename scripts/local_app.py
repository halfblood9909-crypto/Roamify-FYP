"""Start/stop only this workspace's recorded servers. Windows double-click entrypoint."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import webbrowser
import httpx
import psutil

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / '.local'
STATE = RUNTIME / 'processes.json'
SERVICES = {
    'backend': {'port': 8000, 'url': 'http://127.0.0.1:8000/api/health/ready', 'cwd': ROOT,
                'command': [str(ROOT/'.venv'/'Scripts'/'python.exe'), '-m', 'uvicorn', 'Backend.main:app', '--host', '127.0.0.1', '--port', '8000']},
    'frontend': {'port': 3001, 'url': 'http://127.0.0.1:3001/', 'cwd': ROOT/'Frontend',
                 'command': ['node.exe', str(ROOT/'Frontend'/'node_modules'/'next'/'dist'/'bin'/'next'), 'start', '--hostname', '127.0.0.1', '--port', '3001']},
}


def client_environment():
    # Reading backend settings must not propagate provider/Admin secrets into Next or the local CLI.
    private={'GEMINI_API_KEY','GOOGLE_APPLICATION_CREDENTIALS','FIREBASE_TOKEN','GOOGLE_OAUTH_ACCESS_TOKEN',
             'BOOKING_DEMAND_API_TOKEN','BOOKING_DEMAND_AFFILIATE_ID'}
    return {key:value for key,value in os.environ.items() if key not in private}


def configure_local_accounts():
    sys.path.insert(0,str(ROOT))
    from Backend.settings import get_settings
    settings=get_settings()
    if settings.saved_trips_enabled:
        SERVICES['worker']={'port':None,'cwd':ROOT,'command':[str(ROOT/'.venv'/'Scripts'/'python.exe'),'-m','Backend.worker']}
        SERVICES['worker-watchdog']={'port':None,'cwd':ROOT,'command':[str(ROOT/'.venv'/'Scripts'/'python.exe'),'-m','Backend.worker_watchdog']}
    if not settings.saved_trips_enabled or not settings.firebase_auth_emulator_host:
        return
    tool=ROOT/'Tools'/'node_modules'/'firebase-tools'/'lib'/'bin'/'firebase.js'
    if not tool.is_file(): raise RuntimeError('Local account tools are missing. Run npm ci from Tools.')
    export=RUNTIME/'firestore-export'
    command=['node.exe',str(tool),'emulators:start','--only','firestore,auth','--project',settings.firestore_project_id,
             '--config',str(ROOT/'firebase.json'),'--export-on-exit',str(export)]
    if (export/'firebase-export-metadata.json').is_file(): command+=['--import',str(export)]
    environment=client_environment()
    java=list((RUNTIME/'tools'/'java21').glob('*/bin/java.exe'))
    if java:
        environment['JAVA_HOME']=str(java[0].parent.parent)
        environment['PATH']=str(java[0].parent)+os.pathsep+environment.get('PATH','')
    emulator={'port':8080,'url':'http://127.0.0.1:8080/','cwd':ROOT,'command':command,'env':environment}
    # Emulator starts before API; no cloud resources or system services are changed.
    existing=list(SERVICES.items()); SERVICES.clear(); SERVICES['emulators']=emulator; SERVICES.update(existing)


@contextmanager
def launcher_lock():
    import msvcrt
    RUNTIME.mkdir(exist_ok=True)
    with (RUNTIME/'launcher.lock').open('a+b') as handle:
        if handle.tell() == 0:
            handle.write(b'0'); handle.flush()
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise RuntimeError('Roamify launcher is already busy. Try again shortly.') from None
        try:
            yield
        finally:
            handle.seek(0); msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


def ready(name):
    if name in ("worker","worker-watchdog"): return any(e["name"]==name and verified(e) for e in read_state())
    try:
        with httpx.Client(timeout=2, trust_env=False) as client:
            response = client.get(SERVICES[name]['url'])
            response.raise_for_status()
        if name == 'backend':
            body = response.json()
            return body.get('service') == 'roamify-api' and body.get('status') == 'ready'
        if name == 'emulators':
            with httpx.Client(timeout=2,trust_env=False) as client:
                return client.get('http://127.0.0.1:9099/').status_code==200
        return 'roamify' in response.text.lower()
    except (httpx.HTTPError, ValueError):
        return False


def verified(entry):
    if entry.get('workspace') != str(ROOT) or entry.get('name') not in SERVICES:
        return None
    try:
        process = psutil.Process(entry['pid'])
        if process.create_time() != entry['created_at']:
            return None
        command = process.cmdline()
        expected = entry.get('argv') if entry['name']=='emulators' else None
        if expected is not None and expected[:2] != SERVICES['emulators']['command'][1:3]: return None
        expected = expected or SERVICES[entry['name']]['command'][1:]
        if command[1:] != expected or Path(process.cwd()).resolve() != SERVICES[entry['name']]['cwd']:
            return None
        return process
    except (psutil.Error, KeyError, TypeError):
        return None


def read_state():
    if not STATE.exists():
        return []
    try:
        records = json.loads(STATE.read_text(encoding='utf-8-sig'))
        if not isinstance(records, list) or any(not isinstance(entry, dict) for entry in records):
            raise ValueError()
        return records
    except (OSError, ValueError):
        raise RuntimeError('Launcher state is invalid. Inspect .local/processes.json before continuing.') from None


def save_state(entries):
    temporary = STATE.with_suffix('.tmp')
    temporary.write_text(json.dumps(entries, indent=2), encoding='utf-8')
    temporary.replace(STATE)


def stop_tree(entry):
    process = verified(entry)
    if process is None:
        return False
    # The Windows venv executable owns a real Python child. Verify the root
    # creation time/command before stopping that process and its descendants.
    children = process.children(recursive=True)
    for child in reversed(children):
        try:
            child.terminate()
        except psutil.NoSuchProcess:
            pass
    try:
        process.terminate()
    except psutil.NoSuchProcess:
        pass
    _, alive = psutil.wait_procs([*children, process], timeout=5)
    for child in alive:
        child.kill()
    return True


def start(open_browser=True):
    if not Path(SERVICES['backend']['command'][0]).is_file():
        raise RuntimeError('Python environment is missing. Follow Docs/local-development.md.')
    if not (ROOT/'Frontend'/'.next'/'BUILD_ID').is_file():
        raise RuntimeError('Frontend build is missing. Run npm run build from Frontend first.')
    if 'worker' in SERVICES:
        RUNTIME.mkdir(exist_ok=True);(RUNTIME/'worker-supervision.json').write_text(json.dumps({'enabled':True}),encoding='utf-8')
    existing = [entry for entry in read_state() if verified(entry)]
    started = []
    try:
        for name, service in SERVICES.items():
            from Backend.product_mode import product_mode
            if product_mode()=='real' and name=='emulators':continue
            if name in ('worker','worker-watchdog') and any(e['name']==name and verified(e) for e in existing): continue
            listeners = [c for c in psutil.net_connections(kind='tcp')
                         if c.status == psutil.CONN_LISTEN and c.laddr.port == service['port']]
            if listeners:
                if not ready(name):
                    raise RuntimeError(f"Port {service['port']} is occupied or the server is not ready. No existing process was stopped.")
                print(f"{name} is already running on port {service['port']}.")
                continue
            with (RUNTIME/f'{name}.out.log').open('w', encoding='utf-8') as output, \
                 (RUNTIME/f'{name}.err.log').open('w', encoding='utf-8') as errors:
                child = subprocess.Popen(service['command'], cwd=service['cwd'], stdin=subprocess.DEVNULL,
                                         stdout=output, stderr=errors, env=service.get('env') or (client_environment() if name=='frontend' else dict(os.environ, ROAMIFY_LOCAL_PRESENTATION='1') if name=='backend' else None),creationflags=subprocess.CREATE_NO_WINDOW)
            process = psutil.Process(child.pid)
            entry = {'name':name, 'pid':child.pid, 'created_at':process.create_time(), 'workspace':str(ROOT)}
            if name=='emulators': entry['argv']=service['command'][1:]
            started.append(entry); existing.append(entry); save_state(existing)
            deadline = time.monotonic() + (55 if name == 'emulators' else 35)
            while time.monotonic() < deadline:
                if child.poll() is not None:
                    break
                if ready(name):
                    print(f"{name} started on port {service['port']}.")
                    break
                time.sleep(.4)
            else:
                raise RuntimeError(f'{name} did not become ready. See .local/{name}.err.log.')
            if child.poll() is not None:
                raise RuntimeError(f'{name} exited. See .local/{name}.err.log.')
        print('Website: http://localhost:3001/ | API: http://127.0.0.1:8000/docs')
        print('Logs: .local | Stop: Stop-Roamify.cmd')
        if open_browser:
            webbrowser.open('http://localhost:3001/')
    except Exception:
        for entry in started:
            if entry.get('name')=='emulators':
                try: export_accounts(entry)
                except Exception: continue
            stop_tree(entry)
        save_state([entry for entry in existing if verified(entry)])
        raise


def export_accounts(entry):
    settings_command=['node.exe',*entry.get('argv',SERVICES['emulators']['command'][1:])]
    project=settings_command[settings_command.index('--project')+1]
    export=[settings_command[0],settings_command[1],'emulators:export',str(RUNTIME/'firestore-export'),
            '--force','--project',project,'--config',str(ROOT/'firebase.json')]
    result=subprocess.run(export,cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                          env=client_environment(),timeout=45,creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode != 0: raise RuntimeError('Local account export failed. Database left running to preserve saved trips.')


def stop():
    (RUNTIME/'worker-supervision.json').write_text(json.dumps({'enabled':False}),encoding='utf-8')
    entries=read_state()
    for entry in sorted(entries,key=lambda e:(e.get('name')!='worker-watchdog',e.get('name')=='emulators')):
        if entry.get('name')=='emulators' and verified(entry):
            # Export before killing an owned local database tree. On failure keep it running.
            try: export_accounts(entry)
            except Exception:
                save_state([e for e in entries if verified(e)])
                raise RuntimeError('Local account export failed. Database left running to preserve saved trips.')
        if stop_tree(entry):
            print(f"Stopped {entry['name']}.")
    if STATE.exists():
        STATE.unlink()
    print('External servers were left running.')


if __name__ == '__main__':
    try:
        configure_local_accounts()
        with launcher_lock():
            if sys.argv[1:2] == ['stop']:
                stop()
            elif sys.argv[1:2] == ['start']:
                start('--no-browser' not in sys.argv)
            else:
                raise RuntimeError('Use start [--no-browser] or stop.')
    except Exception as error:
        # Local lifecycle errors only. No environment/provider credentials.
        print(str(error), file=sys.stderr)
        sys.exit(1)
