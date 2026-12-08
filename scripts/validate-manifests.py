"""Semantic assertions on real helm template output (not a replacement for API validation)."""
import sys
import yaml

docs = [d for d in yaml.safe_load_all(open(sys.argv[1],encoding='utf-8')) if d]
deployment = next(d for d in docs if d['kind']=='Deployment')
cluster = next(d for d in docs if d['kind']=='Cluster')
assert deployment['spec']['replicas'] == 3
assert cluster['spec']['instances'] == 2
assert cluster['spec']['storage']['size']
pod = deployment['spec']['template']['spec']
assert pod['automountServiceAccountToken'] is False
for container in pod['containers']+pod['initContainers']:
    assert container['securityContext']['readOnlyRootFilesystem']
    assert container['securityContext']['allowPrivilegeEscalation'] is False
    assert container['resources']['limits']
    db_host = next(e['value'] for e in container['env'] if e['name']=='DB_HOST')
    assert db_host.endswith('-db-rw')
    assert next(e for e in container['env'] if e['name']=='DB_PASSWORD')['valueFrom']['secretKeyRef']
assert pod['containers'][0]['readinessProbe']
assert pod['containers'][0]['livenessProbe']
assert any(d['kind']=='Service' for d in docs)
print('Rendered Helm manifests: replica counts, credentials, storage, probes and security contexts passed.')
