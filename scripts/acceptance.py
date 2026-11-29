"""Reproduce local release acceptance without credentials or external services."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import yaml

from navguard.catalog import build_site
from navguard.cloud import export_athena
from navguard.config import ROOT
from navguard.demo import build_demo
from navguard.evaluation import evaluate_assistant
from navguard.presentation import content_digests, require_synthetic
from navguard.transfer import export_tables, restore_tables
from navguard.warehouse import SCHEMA, Warehouse


def model_digests(db):
    models = yaml.safe_load((ROOT / 'dbt/models/schema.yml').read_text(encoding='utf-8'))['models']
    return {model['name']: hashlib.sha256('\n'.join(sorted(
        json.dumps(row, sort_keys=True, default=str) for row in db.rows(f"select * from analytics.{model['name']}")
    )).encode()).hexdigest() for model in models}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', type=Path, help='Reuse an existing synthetic DuckDB fixture')
    parser.add_argument('--report', type=Path, default=ROOT / 'docs/local-acceptance.json')
    parser.add_argument('--artifacts', type=Path, help='Copy only selected fresh dbt evidence for CI upload')
    args = parser.parse_args()
    started = datetime.now(timezone.utc)
    work = ROOT / '.work/acceptance' / started.strftime('%Y%m%dT%H%M%S%fZ')
    work.mkdir(parents=True)
    database = args.database.resolve() if args.database else work / 'fixture/navguard.duckdb'
    report = {'recorded_at': started.isoformat(), 'scope': 'Local synthetic end-to-end acceptance',
              'checks': [], 'passed': False, 'external_services_verified': False}

    def save():
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')

    def check(name, passed, **details):
        report['checks'].append({'name': name, 'passed': bool(passed), **details})
        save()
        print(f"[{'PASS' if passed else 'FAIL'}] {name}", flush=True)
        if not passed:
            raise RuntimeError(f'Acceptance failed: {name}; see private logs under .work/acceptance')

    environment = os.environ.copy()
    environment.update(NAVGUARD_DB=str(database), DBT_SEND_ANONYMOUS_USAGE_STATS='false', DO_NOT_TRACK='1')
    environment['PYTHONPATH'] = str(ROOT / 'src')

    def dbt(name, *arguments):
        command = [sys.executable, '-m', 'dbt.cli.main', *arguments,
                   '--project-dir', str(ROOT / 'dbt'), '--profiles-dir', str(ROOT / 'dbt'),
                   '--target', 'local', '--target-path', str(work / 'dbt-target'),
                   '--log-path', str(work / 'dbt-logs')]
        with (work / f'{name}.log').open('w', encoding='utf-8') as handle:
            result = subprocess.run(command, cwd=ROOT, env=environment, stdout=handle,
                                    stderr=subprocess.STDOUT, timeout=300, check=False)
        details = {}
        result_file = work / 'dbt-target/run_results.json'
        if result_file.exists() and name != 'dbt_docs':
            results = json.loads(result_file.read_text(encoding='utf-8'))['results']
            details['nodes'] = len(results)
        check(name, result.returncode == 0, **details)

    try:
        before = time.perf_counter()
        db = Warehouse(database, backend='duckdb')
        try:
            if not args.database:
                build_demo(db, database.parent)
            require_synthetic(db)
            captures = db.rows('select count(*) as n from pipeline_runs')[0]['n']
            check('native_fixture', captures == 100, captures=captures,
                  observations=db.rows('select count(*) as n from observations')[0]['n'],
                  duration_seconds=round(time.perf_counter() - before, 3), reused=bool(args.database))
        finally:
            db.close()
        dbt('dbt_build', 'build')
        db = Warehouse(database, backend='duckdb')
        try:
            initial = model_digests(db)
            initial_history = db.rows('select count(*) as n from navguard_snapshots.dim_scheme_history')[0]['n']
            check('source_core_reconciliation', db.rows('select count(*) as n from analytics.fct_nav_snapshot')[0]['n']
                  == db.rows('select count(*) as n from observations where typed_valid=1')[0]['n'])
        finally:
            db.close()
        dbt('dbt_repeat_build', 'build')
        db = Warehouse(database, backend='duckdb')
        try:
            check('repeat_build_content', model_digests(db) == initial, models=len(initial))
            check('snapshot_unchanged', db.rows(
                'select count(*) as n from navguard_snapshots.dim_scheme_history')[0]['n'] == initial_history)
        finally:
            db.close()
        dbt('dbt_docs', 'docs', 'generate')
        # Exercise a changed dimension in a disposable COPY, preserving the demo.
        changed = work / 'snapshot-change.duckdb'
        shutil.copy2(database, changed)
        db = Warehouse(changed, backend='duckdb')
        try:
            db.execute("update observations set scheme_name_raw='Synthetic renamed scheme' where scheme_code='900001'")
            db.commit()
        finally:
            db.close()
        environment['NAVGUARD_DB'] = str(changed)
        dbt('snapshot_change_build', 'build')
        db = Warehouse(changed, backend='duckdb')
        try:
            history = db.rows("select dbt_valid_to, scheme_name_raw from navguard_snapshots.dim_scheme_history "
                              "where scheme_code='900001'")
            check('snapshot_change_history', len(history) == 2
                  and sum(row['dbt_valid_to'] is None for row in history) == 1
                  and any(row['scheme_name_raw'] == 'Synthetic renamed scheme' and row['dbt_valid_to'] is None
                          for row in history))
        finally:
            db.close()
        environment['NAVGUARD_DB'] = str(database)
        db = Warehouse(database, backend='duckdb')
        try:
            expected = content_digests(db)
            for format in ('csv', 'jsonl', 'parquet'):
                output = work / f'export-{format}'
                export_tables(db, output, format)
                restored = Warehouse(work / f'restored-{format}.duckdb', backend='duckdb')
                try:
                    restore_tables(restored, output)
                    check(f'{format}_restore', content_digests(restored) == expected, tables=len(expected))
                finally:
                    restored.close()
            export_athena(db, work / 'athena-input')
            counts = {}
            for table in SCHEMA:
                pattern = str((work / 'athena-input' / table / '**/*.parquet').resolve()).replace("'", "''")
                counts[table] = db.rows(f"select count(*) as n from read_parquet('{pattern}', hive_partitioning=false)")[0]['n']
            check('partitioned_parquet', all(counts[table] == expected[table]['rows'] for table in SCHEMA),
                  tables=len(counts))
            evaluation = evaluate_assistant(db, 'local', work / 'evaluation')
            correct = sum(group['correct'] for group in evaluation['groups'])
            check('assistant_development_regression', evaluation['complete'] and correct == 48,
                  correct=correct, cases=evaluation['attempted'], unseen_accuracy_claim=False)
            check('catalog_build', build_site(db, ROOT / 'site/public').is_file())
        finally:
            db.close()
        report['passed'] = True
    except Exception as error:
        report['error'] = f'{type(error).__name__}: {error}'
        print(report['error'], file=sys.stderr, flush=True)
    report['finished_at'] = datetime.now(timezone.utc).isoformat()
    if args.artifacts:
        args.artifacts.mkdir(parents=True, exist_ok=True)
        for name in ('manifest.json', 'catalog.json', 'run_results.json'):
            source = work / 'dbt-target' / name
            if source.is_file():
                shutil.copy2(source, args.artifacts / name)
    save()
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
