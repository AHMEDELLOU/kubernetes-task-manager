"""Generate credentials on stdin to kubectl; never write them to source or arguments."""
import base64
import json
import secrets
import subprocess

namespace = 'task-manager'
subprocess.run(['kubectl','create','namespace',namespace],check=False, capture_output=True)
exists = subprocess.run(['kubectl','-n',namespace,'get','secret','task-manager-db-auth'],capture_output=True)
if exists.returncode == 0:
    print('Existing database secret preserved.'); raise SystemExit(0)
secret = {'apiVersion':'v1','kind':'Secret','metadata':{'name':'task-manager-db-auth','namespace':namespace},
          'type':'kubernetes.io/basic-auth','data':{
              'username':base64.b64encode(b'taskmanager').decode(),
              'password':base64.b64encode(secrets.token_urlsafe(36).encode()).decode()}}
subprocess.run(['kubectl','apply','-f','-'],input=json.dumps(secret),text=True,check=True)
print('Database credentials created. No credential was printed or written to disk.')
