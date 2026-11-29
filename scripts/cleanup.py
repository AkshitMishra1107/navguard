"""Preview/remove disposable caches and acceptance scratch; preserve project data."""

import argparse
import os
import shutil
from pathlib import Path

from navguard.config import ROOT


def candidates(root):
    for relative in ('.pytest_cache', '.ruff_cache', '.coverage', 'coverage.xml', 'test-results.xml',
                     'htmlcov', 'artifacts', 'logs', 'dbt/logs', '.work/acceptance', '.work/benchmarks',
                     '.work/install-temp'):
        path = root / relative
        if path.exists():
            yield path
    for directory in ('src', 'tests', 'scripts', 'ingestion'):
        for folder, directories, _files in os.walk(root / directory, followlinks=False):
            directories[:] = [name for name in directories if not (Path(folder) / name).is_symlink()
                              and not getattr(Path(folder) / name, 'is_junction', lambda: False)()]
            if '__pycache__' in directories:
                directories.remove('__pycache__')
                yield Path(folder) / '__pycache__'


def remove(root, paths):
    root = root.resolve()
    allowed = {path.resolve() for path in candidates(root)}
    for path in paths:
        if path.is_symlink() or getattr(path, 'is_junction', lambda: False)():
            raise ValueError(f'Not an owned disposable path: {path.name}')
        path = path.resolve()
        if path not in allowed or not path.is_relative_to(root):
            raise ValueError(f'Not an owned disposable path: {path.name}')
        if getattr(path, 'is_junction', lambda: False)():
            raise ValueError('Refusing a junction')
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    paths = list(candidates(ROOT))
    for path in paths:
        print(('Remove: ' if args.apply else 'Would remove: ') + path.relative_to(ROOT).as_posix())
    if args.apply:
        remove(ROOT, paths)
    print(f'{len(paths)} disposable paths; data, credentials, environments and milestones preserved')


if __name__ == '__main__':
    main()
