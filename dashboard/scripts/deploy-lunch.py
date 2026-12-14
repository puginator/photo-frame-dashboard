#!/usr/bin/env python3
"""Deploy only public/lunch.json to the live home-dashboard Worker.

Reuses the live Worker script (downloaded from Cloudflare) and the local dist/ build, swapping in
public/lunch.json, so unfinished local code changes never ship. Run from anywhere:
  python3 dashboard/scripts/deploy-lunch.py
"""
# ponytail: assumes dist/ is the last deployed build (npm run deploy rebuilds it); if you deploy
# from another machine, rebuild dist/ from the deployed commit first or this re-ships stale assets.
import email, email.policy, pathlib, shutil, subprocess, tempfile, tomllib, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ACCOUNT = 'dd174fe2cc6cf052093aa4c7f7971c27'
CREDS = pathlib.Path.home() / 'Library/Preferences/.wrangler/config/default.toml'

subprocess.run(['node', 'js/lunch.test.js'], cwd=ROOT, check=True)

# wrangler refreshes the expired OAuth token in its config file as a side effect.
subprocess.run([str(ROOT / 'node_modules/.bin/wrangler'), 'whoami'], cwd=ROOT, check=True, capture_output=True)
token = tomllib.loads(CREDS.read_text())['oauth_token']
req = urllib.request.Request(
    f'https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/workers/scripts/home-dashboard',
    headers={'Authorization': 'Bearer ' + token})
with urllib.request.urlopen(req) as r:
    raw = ('Content-Type: ' + r.headers['Content-Type'] + '\r\nMIME-Version: 1.0\r\n\r\n').encode() + r.read()

stage = pathlib.Path(tempfile.mkdtemp(prefix='lunch-deploy-'))
modules = 0
for part in email.message_from_bytes(raw, policy=email.policy.default).iter_parts():
    name = part.get_filename() or part.get_param('name', header='content-disposition')
    if name:
        (stage / name).parent.mkdir(parents=True, exist_ok=True)
        (stage / name).write_bytes(part.get_payload(decode=True))
        modules += 1
if not modules:
    raise SystemExit('No Worker modules downloaded; aborting.')

shutil.copytree(ROOT / 'dist', stage / 'dist')
shutil.copy(ROOT / 'public/lunch.json', stage / 'dist/lunch.json')
shutil.copy(ROOT / 'wrangler.jsonc', stage / 'wrangler.jsonc')
subprocess.run([str(ROOT / 'node_modules/.bin/wrangler'), 'deploy', '--config', str(stage / 'wrangler.jsonc'),
                '--keep-vars'], cwd=ROOT, check=True)
