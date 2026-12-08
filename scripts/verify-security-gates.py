"""Negative fixtures live only in a temporary directory, never in git."""
import json
import subprocess
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    # A scanner test credential, assembled at runtime; not a usable token.
    (root/'fixture.txt').write_text('github_token = "'+'ghp_'+'Ab3nY8kL4uW6sQ2mF5jT7xR9cV1zE0hB4dG6'+'"\n',encoding='utf-8')
    result = subprocess.run(['gitleaks','dir',folder,'--no-banner','--redact','--exit-code','1'],capture_output=True,text=True)
    assert result.returncode == 1, f'Gitleaks exit {result.returncode}: {result.stderr}'
    (root/'fixture.txt').unlink()
    # Widely known vulnerable Python dependency tests the actual Trivy vulnerability DB.
    (root/'requirements.txt').write_text('Django==1.2\n',encoding='utf-8')
    report = root/'result.json'
    result = subprocess.run(['trivy','fs','--scanners','vuln','--severity','HIGH,CRITICAL','--exit-code','1','--format','json','--output',str(report),folder],capture_output=True,text=True)
    assert result.returncode == 1 and report.exists(), 'Trivy did not produce a blocking report'
    data = json.loads(report.read_text(encoding='utf-8'))
    assert any(r.get('Vulnerabilities') for r in data.get('Results',[])), 'Expected real vulnerability findings'
print('PASS: Gitleaks and Trivy returned blocking exits on negative fixtures.')
