"""Fail closed on public secrets, private artifacts and unsafe workflow references."""

import argparse
import re
import subprocess
from pathlib import Path

import yaml
from build_git_bundle import SECRET_PATTERNS
from checkpoint import ROOT, files


def inspect_public_file(path, root):
    relative = path.relative_to(root).as_posix()
    name = path.name.lower()
    private = (relative.startswith(('data/', 'exports/', '.work/', '.milestones/', '.aws/', '.venv'))
               or path.suffix in {'.dpapi', '.sqlite', '.parquet', '.pem', '.key', '.docx', '.pbix'}
               or '.duckdb' in name or (name.startswith('.env') and name != '.env.example')
               or (name.startswith('credentials') and relative != 'src/navguard/credentials.py'))
    failures = [f'Private source artifact: {relative}'] if private else []
    if path.is_file() and any(pattern.search(path.read_bytes()) for pattern in SECRET_PATTERNS):
        failures.append(f'Possible secret: {relative}')
    return failures


def inspect_site(directory):
    from html.parser import HTMLParser

    class Links(HTMLParser):
        def __init__(self):
            super().__init__()
            self.links = []

        def handle_starttag(self, tag, attrs):
            if tag in {'a', 'script', 'link'}:
                self.links.extend(value for key, value in attrs if key in {'href', 'src'})

    failures = []
    for relative in ('index.html', 'scorecard.json', 'assets/app.css', 'assets/app.js'):
        if not (directory / relative).is_file():
            failures.append(f'Missing site entry: {relative}')
    page = directory / 'index.html'
    if page.exists():
        links = Links()
        links.feed(page.read_text(encoding='utf-8'))
        for link in links.links:
            if not link or link.startswith(('#', 'https:', 'http:', 'mailto:')):
                continue
            if not (directory / link.split('#')[0]).is_file():
                failures.append(f'Broken primary navigation: {link}')
    for path in directory.rglob('*'):
        if path.is_file() and path.suffix in {'.duckdb', '.sqlite', '.parquet', '.dpapi', '.pem', '.key'}:
            failures.append(f'Private site artifact: {path.name}')
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site', type=Path)
    parser.add_argument('--workspace', action='store_true', help='Inspect exporter candidates in the protected source checkout')
    args = parser.parse_args()
    failures = []
    if args.workspace:
        public = list(files())
    else:
        tracked = subprocess.run(['git', 'ls-files', '-z'], cwd=ROOT, capture_output=True,
                                 check=True).stdout.decode('utf-8').split('\0')
        public = [ROOT / relative for relative in tracked if relative]
    for path in public:
        failures.extend(inspect_public_file(path, ROOT))
    for path in (ROOT / '.github/workflows').glob('*.yml'):
        workflow = yaml.load(path.read_text(encoding='utf-8'), Loader=yaml.BaseLoader)
        if not workflow.get('permissions'):
            failures.append(f'Workflow lacks explicit permissions: {path.name}')
        for job in workflow.get('jobs', {}).values():
            if 'timeout-minutes' not in job:
                failures.append(f'Job lacks timeout: {path.name}')
            for step in job.get('steps', []):
                action = step.get('uses', '')
                if action and not re.fullmatch(r'[\w.-]+/[\w./-]+@[0-9a-f]{40}', action):
                    failures.append(f'Unpinned action: {path.name}: {action}')
    if args.site:
        failures.extend(inspect_site(args.site.resolve()))
    for failure in failures:
        print(f'[FAIL] {failure}')
    print(f'Inspected {len(public)} allowlisted public files; {len(failures)} failures')
    return int(bool(failures))


if __name__ == '__main__':
    raise SystemExit(main())
