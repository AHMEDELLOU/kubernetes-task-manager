import pytest
from fastapi.testclient import TestClient
from app.main import create_app


def test_crud_completion_and_stats(client):
    response = client.post('/api/tasks', json={'title':'  Learn K3s  ', 'priority':'high', 'due_date':'2026-12-12'})
    assert response.status_code == 201
    task = response.json()
    assert task['title'] == 'Learn K3s'
    task_id = task['id']
    assert client.get(f'/api/tasks/{task_id}').json() == task
    updated = client.patch(f'/api/tasks/{task_id}', json={'title':'Deploy K3s','description':'Helm','completed':True,'due_date':None})
    assert updated.status_code == 200
    assert updated.json()['completed'] is True
    assert updated.json()['due_date'] is None
    assert client.get('/api/stats').json() == {'total':1,'completed':1,'active':0,'high_priority':0}
    assert client.delete(f'/api/tasks/{task_id}').status_code == 204
    assert client.get(f'/api/tasks/{task_id}').status_code == 404
    assert client.delete(f'/api/tasks/{task_id}').status_code == 404
    assert client.patch(f'/api/tasks/{task_id}',json={'completed':False}).status_code == 404


def test_filters_search_pagination(client):
    for title, priority, done in [('Helm chart','high',False),('K3s server','low',True),('100% done','medium',False)]:
        assert client.post('/api/tasks',json={'title':title,'priority':priority,'completed':done,'description':'University'}).status_code == 201
    assert len(client.get('/api/tasks?status=active').json()) == 2
    assert len(client.get('/api/tasks?status=completed').json()) == 1
    assert len(client.get('/api/tasks?priority=high&q=hELM').json()) == 1
    assert len(client.get('/api/tasks?q=university').json()) == 3
    assert len(client.get('/api/tasks',params={'q':'%'}).json()) == 1
    assert len(client.get('/api/tasks',params={'q':"' OR 1=1 --"}).json()) == 0
    first = client.get('/api/tasks?limit=1&offset=0').json()
    second = client.get('/api/tasks?limit=1&offset=1').json()
    assert len(first) == len(second) == 1 and first[0]['id'] != second[0]['id']


@pytest.mark.parametrize('payload',[{'title':''},{'title':'   '},{'title':'x'*161},{'title':'ok','priority':'urgent'}, {'title':'ok','due_date':'invalid'},{'title':'ok','unknown':1},{'title':'ok','description':'x'*4001}])
def test_invalid_create(client,payload):
    assert client.post('/api/tasks',json=payload).status_code == 422


@pytest.mark.parametrize('payload',[{'title':None},{'description':None},{'completed':None},{'priority':None},{'title':'  '},{'priority':'urgent'},{'unknown':1}])
def test_invalid_patch(client,payload):
    task = client.post('/api/tasks',json={'title':'Keep me'}).json()
    assert client.patch(f"/api/tasks/{task['id']}",json=payload).status_code == 422
    assert client.get(f"/api/tasks/{task['id']}").json()['title'] == 'Keep me'


@pytest.mark.parametrize('query',['status=wrong','priority=urgent','limit=0','limit=201','offset=-1'])
def test_invalid_query(client,query):
    assert client.get('/api/tasks?'+query).status_code == 422


def test_frontend_health_security(client):
    assert client.get('/health/live').json()['status'] == 'alive'
    assert client.get('/health/ready').status_code == 200
    page = client.get('/')
    assert 'Kubernetes Task Manager' in page.text
    assert "frame-ancestors 'none'" in page.headers['Content-Security-Policy']
    assert page.headers['X-Content-Type-Options'] == 'nosniff'
    assert page.headers['X-Serving-Pod'] == client.get('/api/info').json()['pod']
    assert client.get('/static/app.js').status_code == 200
    assert client.get('/static/style.css').status_code == 200


def test_data_survives_app_recreation(tmp_path):
    url = f"sqlite:///{tmp_path / 'persist.db'}"
    with TestClient(create_app(url,initialize=True)) as first:
        task_id = first.post('/api/tasks',json={'title':'Persistent'}).json()['id']
    with TestClient(create_app(url,initialize=True)) as second:
        assert second.get(f'/api/tasks/{task_id}').json()['title'] == 'Persistent'


def test_readiness_fails_without_schema(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'empty.db'}")) as test:
        assert test.get('/health/live').status_code == 200
        response = test.get('/health/ready')
        assert response.status_code == 503
        assert 'temporarily unavailable' in response.json()['detail']
