"""Verify the deployed homework, including one application pod replacement."""
import json
import subprocess
import time
import uuid
import re
import urllib.request
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

NS = 'task-manager'
RELEASE = 'task-manager'
DB = 'task-manager-db'
evidence = []
proxy_url = ''


def run(args):
    return subprocess.run(args, check=True, capture_output=True, text=True, timeout=180).stdout.strip()


def k(*args):
    return run(['kubectl','-n',NS,*args])


def record(label, detail):
    item = {'time':datetime.now(timezone.utc).isoformat(),'check':label,'detail':detail}
    evidence.append(item)
    print(json.dumps(item),flush=True)


def wait(fn, timeout=300):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            result = fn()
            if result:
                return result
        except (AssertionError, subprocess.SubprocessError, KeyError, ValueError):
            pass
        time.sleep(3)
    raise AssertionError('Condition not reached within timeout')


def cluster():
    return json.loads(k('get','cluster',DB,'-o','json'))


def dbpods():
    return json.loads(k('get','pods','-l',f'cnpg.io/cluster={DB}','-o','json'))['items']


def sql(pod, statement):
    return k('exec',pod,'-c','postgres','--','psql','-U','postgres','-d','taskmanager','-Atc',statement)


def apppods():
    return json.loads(k('get','pods','-l',f'app={RELEASE}','-o','json'))['items']


def ready_pods(items, count):
    return len(items) == count and all(any(c['type']=='Ready' and c['status']=='True' for c in p['status'].get('conditions',[])) for p in items)


@contextmanager
def kubernetes_proxy():
    with subprocess.Popen(
        ['kubectl', 'proxy', '--address=127.0.0.1', '--port=0'],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    ) as process:
        try:
            address = process.stdout.readline()
            match = re.search(r'127[.]0[.]0[.]1:(\d+)', address)
            if not match:
                raise RuntimeError(f'kubectl proxy failed: {address}')
            yield f'http://{match.group()}/api/v1/namespaces/{NS}/services/http:{RELEASE}:80/proxy'
        finally:
            process.terminate()


def request(path, method='GET', payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(proxy_url + path, data=data, method=method,
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=10) as response:
        return {'status': response.status, 'body': response.read().decode()}


def main():
    record('cluster context',run(['kubectl','config','current-context']))
    nodes = json.loads(run(['kubectl','get','nodes','-o','json']))['items']
    assert nodes and all('+k3s' in n['status']['nodeInfo']['kubeletVersion'] for n in nodes), 'Expected K3s'
    record('K3s', [n['status']['nodeInfo']['kubeletVersion'] for n in nodes])
    release = json.loads(run(['helm','status',RELEASE,'-n',NS,'-o','json']))
    assert release['info']['status'] == 'deployed'
    record('Helm release', {'name': release['name'], 'revision': release['version']})
    wait(lambda: ready_pods(apppods(),3))
    wait(lambda: ready_pods(dbpods(),2))
    record('ready pods', k('get','pods','-o','wide'))
    primary = cluster()['status']['currentPrimary']
    replicas = [p['metadata']['name'] for p in dbpods() if p['metadata']['name'] != primary]
    assert len(replicas) == 1
    replica = replicas[0]
    assert sql(primary,'SELECT pg_is_in_recovery()') == 'f'
    assert sql(replica,'SELECT pg_is_in_recovery()') == 't'
    wait(lambda: int(sql(primary,"SELECT count(*) FROM pg_stat_replication WHERE state='streaming'")) >= 1)
    record('primary and streaming replica', {'primary':primary,'replica':replica})
    marker = 'verification-'+uuid.uuid4().hex
    created = request('/api/tasks','POST',{'title':marker,'priority':'high'})
    assert created['status'] == 201
    task_id = json.loads(created['body'])['id']
    record('CRUD create through Service',created)
    assert json.loads(request(f'/api/tasks/{task_id}')['body'])['title'] == marker
    assert json.loads(request(f'/api/tasks/{task_id}','PATCH',{'description':'Replication proof','completed':True})['body'])['completed']
    assert any(t['id']==task_id for t in json.loads(request('/api/tasks?status=completed&q='+marker)['body']))
    wait(lambda: sql(replica,f'SELECT completed FROM tasks WHERE id={task_id}') == 't')
    record('replication verified by replica SQL',sql(replica,f'SELECT id,title,completed FROM tasks WHERE id={task_id}'))
    # Verify every individual app sees the same task, independent of load balancing luck.
    for pod in apppods():
        name = pod['metadata']['name']
        script = f"import urllib.request,json; d=json.load(urllib.request.urlopen('http://localhost:8000/api/tasks/{task_id}')); assert d['title']=={marker!r}; print(d['id'])"
        assert k('exec',name,'-c','app','--','python','-c',script) == str(task_id)
    record('shared data visible in all three app pods', [p['metadata']['name'] for p in apppods()])
    victim = apppods()[0]['metadata']
    k('delete', 'pod', victim['name'], '--wait=true', '--timeout=120s')
    wait(lambda: ready_pods(apppods(), 3))
    assert victim['uid'] not in {p['metadata']['uid'] for p in apppods()}
    assert json.loads(request(f'/api/tasks/{task_id}')['body'])['title'] == marker
    record('persistence after one application pod replacement', victim['name'])
    assert request(f'/api/tasks/{task_id}', 'DELETE')['status'] == 204
    assert not json.loads(request('/api/tasks?q=' + marker)['body'])
    record('delete, Services and persistent volumes', k('get','svc,pvc,endpointslices'))
    record('RESULT','PASS: all live cluster checks completed')


if __name__ == '__main__':
    try:
        with kubernetes_proxy() as proxy_url:
            main()
    except Exception as exc:
        record('RESULT','FAIL: '+str(exc))
        raise
    finally:
        Path('evidence').mkdir(exist_ok=True)
        Path('evidence/cluster-verification.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
