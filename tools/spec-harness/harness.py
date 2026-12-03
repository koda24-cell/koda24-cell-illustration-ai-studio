"""Dependency-free, opt-in specification gate. No arbitrary spec commands."""
import argparse
import fnmatch
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

VERSION = 1
DOMAINS = {'code', 'ui', '3d', 'illustration', 'animation', 'audio', 'docs', 'harness'}
CHECKS = {'harness-tests', 'changed-file-qa', 'browser-smoke', 'domain-qa', 'human-review'}

def git(*args):
    return subprocess.check_output(['git', *args], text=True).strip()

def git_paths(*args):
    return [p.decode('utf-8', errors='surrogateescape') for p in subprocess.check_output(['git', *args, '-z']).split(b'\0') if p]

def strict_history(base, spec_path):
    common = git('merge-base', base, 'HEAD')
    commits = git('rev-list', '--first-parent', '--reverse', common + '..HEAD').splitlines()
    need(commits, 'strict branch must have a spec-first commit')
    first = commits[0]
    initial = git_paths('diff', '--no-renames', '--name-only', first + '^', first)
    need(initial == [spec_path], 'strict branch first commit must contain only its new spec')
    exists = subprocess.run(['git', 'cat-file', '-e', common + ':' + spec_path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    need(exists.returncode != 0, 'strict task needs a new spec path')
    validate(json.loads(subprocess.check_output(['git', 'show', first + ':' + spec_path])))
    return first

def need(condition, message):
    if not condition:
        raise ValueError(message)

def nonempty(value):
    return isinstance(value, str) and bool(value.strip())

def validate(spec):
    need(isinstance(spec, dict), 'spec must be an object')
    need(type(spec.get('version')) is int and spec['version'] == VERSION, 'unsupported version')
    need(isinstance(spec.get('id'), str) and re.fullmatch(r'[A-Z][A-Z0-9-]+', spec['id']), 'invalid spec ID')
    need(isinstance(spec.get('domain'), str) and spec['domain'] in DOMAINS, 'invalid domain')
    for key in ('goal', 'rationale', 'non_goals', 'risk', 'rollback'):
        need(nonempty(spec.get(key)), 'missing ' + key)
    scope = spec.get('scope')
    need(isinstance(scope, list) and scope and all(nonempty(p) and not p.startswith('/') and '..' not in p.split('/') and re.fullmatch(r'[A-Za-z0-9_.-]+', p.split('/')[0]) and p.split('/')[0] not in ('.', '..') and '\\' not in p for p in scope), 'invalid scope')
    reqs = spec.get('requirements')
    need(isinstance(reqs, list) and reqs, 'requirements required')
    seen = set()
    for req in reqs:
        need(isinstance(req, dict), 'invalid requirement')
        rid = req.get('id')
        need(isinstance(rid, str) and re.fullmatch(re.escape(spec['id']) + r'-\d{3}', rid) and rid not in seen, 'invalid/duplicate requirement ID')
        seen.add(rid)
        need(nonempty(req.get('acceptance')) and nonempty(req.get('test_ref')), 'acceptance and test_ref required: ' + rid)
        need(isinstance(req.get('check'), str) and req['check'] in CHECKS, 'unknown check: ' + rid)
    return spec

def scoped(spec, paths, own_path):
    return [p for p in paths if p != own_path and not any(fnmatch.fnmatchcase(p, pattern) for pattern in spec['scope'])]

def verify(spec, evidence, head, digest):
    need(isinstance(evidence, dict) and evidence.get('head') == head and evidence.get('spec_sha256') == digest, 'stale evidence')
    rows = evidence.get('results')
    need(isinstance(rows, list) and all(isinstance(r, dict) for r in rows), 'invalid results')
    ids = [r.get('id') for r in rows]
    need(all(isinstance(i, str) for i in ids) and len(ids) == len(set(ids)), 'duplicate/invalid evidence ID')
    need(set(ids) == {r['id'] for r in spec['requirements']}, 'missing/extra evidence')
    need(all(r.get('status') == 'passed' and nonempty(r.get('source')) for r in rows), 'not all requirements passed')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['validate', 'scope', 'verify', 'pr-check'])
    parser.add_argument('--spec', type=Path)
    parser.add_argument('--base')
    parser.add_argument('--strict', action='store_true', help='require a new spec-only first commit')
    parser.add_argument('--evidence', type=Path)
    args = parser.parse_args()
    if args.command == 'pr-check':
        need(args.base, '--base required')
        paths = git_paths('diff', '--no-renames', '--name-only', args.base + '...HEAD')
        specs = [p for p in paths if re.fullmatch(r'docs/specs/[^/]+/spec\.json', p)]
        if not specs:
            need(not args.strict, 'strict branch requires a changed task spec')
            print('LEGACY: no opt-in spec changed; existing CI still applies')
            return
        need(len(specs) == 1, 'one opt-in spec per PR')
        args.spec = Path(specs[0])
    need(args.spec is not None, '--spec required')
    raw = args.spec.read_bytes()
    spec = validate(json.loads(raw))
    if args.strict:
        need(args.command in ('scope', 'pr-check') and args.base, '--strict requires scope/pr-check and base')
        print('Spec-first commit:', strict_history(args.base, args.spec.as_posix()))
    if args.command in ('scope', 'pr-check'):
        need(args.base, '--base required')
        paths = git_paths('diff', '--no-renames', '--name-only', args.base + '...HEAD')
        outside = scoped(spec, paths, args.spec.as_posix())
        need(not outside, 'out of scope: ' + ', '.join(outside))
    if args.command == 'verify':
        need(args.evidence is not None, '--evidence required')
        verify(spec, json.loads(args.evidence.read_text(encoding='utf-8')), git('rev-parse', 'HEAD'), hashlib.sha256(raw).hexdigest())
        print('Evidence structure passed; source authenticity and approval require separate review')
    else:
        print('PASS ' + args.command + ': ' + spec['id'] + ' (not a completion or approval verdict)')

if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError, TypeError) as exc:
        print('BLOCKED: ' + str(exc), file=sys.stderr)
        sys.exit(1)
