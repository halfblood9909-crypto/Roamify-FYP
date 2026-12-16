"""Controlled local stop/start acceptance: supervision must respect an intentional stop."""
import json,time
from pathlib import Path
from scripts.local_app import configure_local_accounts,launcher_lock,read_state,verified,stop,start,RUNTIME

def main():
    configure_local_accounts();entries=read_state()
    with launcher_lock():stop()
    time.sleep(3)
    assert json.loads((RUNTIME/'worker-supervision.json').read_text())['enabled'] is False
    assert not any(verified(e) for e in entries)
    assert not any(verified(e) for e in read_state())
    with launcher_lock():start(False)
    alive={e['name']:bool(verified(e)) for e in read_state()}
    assert all(alive.get(name) for name in ('backend','frontend','worker','worker-watchdog'))
    Path('Docs/g4-lifecycle-check.json').write_text(json.dumps({'intentionalStopRespected':True,'watchdogDidNotResurrectStoppedServices':True,'servicesRestarted':alive},indent=2))
    print('Intentional stop respected; API, frontend, worker and watchdog restarted successfully.')

if __name__=='__main__':main()
