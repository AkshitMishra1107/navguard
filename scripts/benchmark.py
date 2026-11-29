"""Measure complete synthetic capture processing at increasing scheme counts."""

import argparse
import json
import platform
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from navguard.capture import capture_bytes
from navguard.config import ROOT, contract
from navguard.demo import synthetic_isin
from navguard.pipeline import process_capture
from navguard.warehouse import Warehouse


def source(count, day):
    lines = [';'.join(contract()['layouts']['extended_v2']),
             'Open Ended Schemes(Equity Scheme - Flexi Cap Fund)',
             'Example Benchmark Asset Management (SYNTHETIC)']
    for index in range(count):
        code = 600000 + index
        lines.append(f'{code};{synthetic_isin(code)};-;Example Benchmark {code} Direct Growth;'
                     f'Direct Plan;Growth;100.0000;{day:%d-%b-%Y}')
    return ('\n'.join(lines) + '\n').encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sizes', default='1000,15000,50000')
    parser.add_argument('--report', type=Path, default=ROOT / 'docs/benchmark.json')
    args = parser.parse_args()
    sizes = [int(value) for value in args.sizes.split(',')]
    if not sizes or any(not 1 <= size <= 100000 for size in sizes):
        parser.error('Sizes must be between 1 and 100000 schemes')
    report = {'recorded_at': datetime.now(timezone.utc).isoformat(), 'python': platform.python_version(),
              'platform': platform.system(), 'mode': 'synthetic', 'measurements': [], 'passed': False,
              'scope': 'Single-machine full capture/control/incident/history persistence; not distributed scale'}
    work = ROOT / '.work/benchmarks'
    work.mkdir(parents=True, exist_ok=True)
    receipt = args.report
    receipt.parent.mkdir(parents=True, exist_ok=True)
    for size in sizes:
        with tempfile.TemporaryDirectory(prefix='load-', dir=work) as folder:
            root = Path(folder)
            at = datetime(2026, 11, 28, 18, tzinfo=timezone.utc)
            body = source(size, at.date())
            db = Warehouse(root / 'benchmark.duckdb', backend='duckdb')
            try:
                start = time.perf_counter()
                metadata = capture_bytes(body, root, fetched_at=at)
                run = process_capture(db, metadata, processed_at=at + timedelta(seconds=2))
                elapsed = time.perf_counter() - start
                rows = db.rows('select count(*) as n from observations')[0]['n']
                history = db.rows('select count(*) as n from scheme_history')[0]['n']
                controls = db.rows('select count(*) as n from dq_results')[0]['n']
                repeated = process_capture(db, metadata)
                passed = (rows == size == history and run['rows_loaded'] == size
                          and run['status'] == 'success' and run['published'] == 1
                          and repeated['run_id'] == run['run_id']
                          and db.rows('select count(*) as n from observations')[0]['n'] == size
                          and controls >= size and run['rows_rejected'] == 0)
                measurement = {'schemes': size, 'rows': rows, 'quality_results': controls,
                               'seconds': round(elapsed, 3), 'rows_per_second': round(rows / elapsed, 1),
                               'input_bytes': len(body), 'database_bytes': db.path.stat().st_size,
                               'idempotent_replay': repeated['run_id'] == run['run_id'],
                               'pipeline_status': run['status'], 'passed': passed}
                report['measurements'].append(measurement)
                receipt.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
                print(json.dumps(measurement), flush=True)
                if not passed:
                    return 1
            finally:
                db.close()
    report['passed'] = all(row['passed'] for row in report['measurements'])
    receipt.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
