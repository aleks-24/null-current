#!/usr/bin/env python3
"""Run a bounded OpenCode job in a disposable checkout for Sol to review."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--task', required=True, type=Path)
    parser.add_argument('--base', required=True)
    parser.add_argument('--allow', required=True, action='append')
    args = parser.parse_args()
    repo = Path(__file__).resolve().parent.parent
    task = args.task.read_text(encoding='utf-8').strip()
    if not task:
        parser.error('task is empty')
    paths = [p.rstrip('/') for p in args.allow]
    for path in paths:
        if not re.fullmatch(r'[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*', path) or '..' in path.split('/'):
            parser.error(f'invalid path: {path}')
    binary = shutil.which('opencode')
    if not binary:
        parser.error('OpenCode v1.19.6 must be on PATH')
    version = subprocess.check_output([binary, '--version'], text=True).strip()
    if not re.search(r'(^|\s)v?1\.19\.6($|\s)', version):
        parser.error(f'expected OpenCode v1.19.6, found {version}')
    revision = subprocess.check_output(['git', '-C', str(repo), 'rev-parse', '--verify', args.base + '^{commit}'], text=True).strip()
    job = Path(tempfile.mkdtemp(prefix='null-current-worker-'))
    checkout = job / 'checkout'
    print(f'Job: {job}', flush=True)
    subprocess.run(['git', 'clone', '--no-hardlinks', '--no-checkout', '--', str(repo), str(checkout)], check=True)
    subprocess.run(['git', '-C', str(checkout), 'checkout', '--detach', revision], check=True)
    edit = {'*': 'deny'}
    for path in paths:
        edit[path] = 'allow'
        edit[path + '/*'] = 'allow'
    config = {
        '$schema': 'https://opencode.ai/config.json',
        'model': 'opencode-go/glm-5.3-flash', 'autoupdate': False,
        'permission': {'*': 'deny', 'read': 'allow', 'glob': 'allow', 'grep': 'allow',
                       'edit': edit, 'bash': 'deny', 'task': 'deny', 'webfetch': 'deny',
                       'websearch': 'deny', 'external_directory': 'deny'},
    }
    if os.environ.get('OPENCODE_GO_API_KEY'):
        config['provider'] = {'opencode-go': {'options': {'apiKey': '{env:OPENCODE_GO_API_KEY}'}}}
    config_path = job / 'worker-config.json'
    config_path.write_text(json.dumps(config), encoding='utf-8')
    env = os.environ.copy()
    env.update(OPENCODE_CONFIG=str(config_path), OPENCODE_DISABLE_EXTERNAL_SKILLS='true',
               OPENCODE_DISABLE_PROJECT_CONFIG='true')
    prompt = ('Work only in these paths: ' + ', '.join(paths) +
              '. Do not execute commands, use external services, or access credentials. '
              'Complete this task and report changed files and verification limits:\n\n' + task)
    try:
        with (job / 'output.txt').open('w', encoding='utf-8') as out, (job / 'error.txt').open('w', encoding='utf-8') as err:
            result = subprocess.run([binary, 'run', prompt], cwd=checkout, env=env,
                                    stdout=out, stderr=err, timeout=900)
    except subprocess.TimeoutExpired:
        raise SystemExit(f'Worker timed out; inspect {job}')
    status = subprocess.check_output(['git', '-C', str(checkout), 'status', '--porcelain=v1', '-z', '--untracked-files=all'])
    records = status.decode('utf-8', errors='surrogateescape').split('\0')
    changed = [record[3:] for record in records if record]
    outside = [p for p in changed if not any(p == allowed or p.startswith(allowed + '/') for allowed in paths)]
    print('Changed paths:', *changed, sep='\n')
    if result.returncode or outside:
        raise SystemExit(f'Worker failed or changed paths outside scope; inspect {job}')
    print(f'Review the checkout and output in {job}')


if __name__ == '__main__':
    main()
