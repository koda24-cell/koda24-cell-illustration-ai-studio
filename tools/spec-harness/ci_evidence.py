"""CI execution record, not a human approval or per-requirement attestation."""
import hashlib
import json
import os
from pathlib import Path
from harness import git, git_paths

def main():
    base = os.environ['BASE']
    paths = git_paths('diff', '--no-renames', '--name-only', base + '...HEAD')
    specs = [p for p in paths if p.startswith('docs/specs/') and p.count('/') == 3 and p.endswith('/spec.json') and Path(p).is_file() and not Path(p).is_symlink()]
    report = {
        'format': 1, 'kind': 'ci-step-record', 'repository': os.environ['GITHUB_REPOSITORY'],
        'head': git('rev-parse', 'HEAD'), 'base': base,
        'run_id': os.environ['GITHUB_RUN_ID'], 'run_attempt': os.environ['GITHUB_RUN_ATTEMPT'],
        'run_url': os.environ['GITHUB_SERVER_URL'] + '/' + os.environ['GITHUB_REPOSITORY'] + '/actions/runs/' + os.environ['GITHUB_RUN_ID'],
        'specs': [{'path': p, 'sha256': hashlib.sha256(Path(p).read_bytes()).hexdigest()} for p in specs],
        'steps': {'scope': os.environ['SCOPE_OUTCOME'], 'unit_tests': os.environ['UNIT_OUTCOME']},
        'human_approval': 'not_checked', 'domain_qa': 'not_checked',
    }
    out = Path(os.environ['RUNNER_TEMP']) / 'spec-ci-record.json'
    out.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')

if __name__ == '__main__':
    main()
