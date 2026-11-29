"""Verify immutable checkpoint archives and generate their public provenance index."""

import hashlib
import json
import re
import zipfile

from navguard.config import ROOT


def main():
    rows = []
    for archive in sorted((ROOT / '.milestones').glob('M*.zip'), key=lambda p: int(re.match(r'M(\d+)', p.name)[1])):
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        manifest = ROOT / 'milestones' / f'{archive.stem}.json'
        record = json.loads(manifest.read_text(encoding='utf-8')) if manifest.exists() else None
        if record and record['archive_sha256'] != digest:
            raise ValueError(f'Archive digest mismatch: {archive.name}')
        with zipfile.ZipFile(archive) as saved:
            if saved.testzip() is not None:
                raise ValueError(f'Corrupt archive: {archive.name}')
            if record:
                for entry in record['files']:
                    if hashlib.sha256(saved.read(entry['path'])).hexdigest() != entry['sha256']:
                        raise ValueError(f'Checkpoint content mismatch: {archive.name}: {entry["path"]}')
        rows.append({'milestone': archive.stem, 'sha256': digest, 'bytes': archive.stat().st_size,
                     'manifest_verified': bool(record),
                     'summary': record['summary'] if record else 'Recovered checkpoint; no matching original manifest',
                     'saved_at': record.get('saved_at') if record else None})
    output = ROOT / 'milestones/index.json'
    output.write_text(json.dumps({'archives': rows, 'dates_backfilled': False}, indent=2) + '\n', encoding='utf-8')
    lines = ['# Saved milestones', '',
             'Original archives remain private in `.milestones/`. This index preserves their hashes and recorded dates.',
             'Manifests are source checkpoints, not retroactively invented Git commits. The portable Git bundle retains actual recovery commits.',
             '', '| Milestone | Verified against original manifest | SHA-256 |', '|---|---|---|']
    lines.extend(f"| {row['milestone']} | {'Yes' if row['manifest_verified'] else 'No; digest recorded now'} | `{row['sha256']}` |" for row in rows)
    (ROOT / 'docs/milestones.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(f'Verified {len(rows)} checkpoint archives; {sum(row["manifest_verified"] for row in rows)} original manifests')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
