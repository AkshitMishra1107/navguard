"""Package verified saved checkpoints as release assets, never as invented commits."""

import hashlib
import json
import zipfile
from pathlib import Path

from build_git_bundle import SECRET_PATTERNS
from verify_milestones import main as verify_milestones

from navguard.config import ROOT


def main():
    verify_milestones()
    index = ROOT / 'milestones/index.json'
    records = json.loads(index.read_text(encoding='utf-8'))['archives']
    output = ROOT / 'output/release/NAVGuard_Saved_Milestones.zip'
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_STORED) as target:
        target.write(index, 'index.json')
        for record in records:
            source = ROOT / '.milestones' / f"{record['milestone']}.zip"
            if hashlib.sha256(source.read_bytes()).hexdigest() != record['sha256']:
                raise ValueError('Checkpoint changed during packaging')
            with zipfile.ZipFile(source) as archive:
                for entry in archive.infolist():
                    path = Path(entry.filename)
                    if path.name.startswith('.env') and path.name != '.env.example':
                        raise ValueError(f'Private file in saved archive: {source.name}')
                    if path.suffix in {'.dpapi', '.pem', '.key', '.sqlite', '.duckdb', '.docx'}:
                        raise ValueError(f'Private file in saved archive: {source.name}')
                    if path.suffix in {'.py', '.json', '.md', '.yml', '.yaml', '.txt', '.ps1'}:
                        if any(pattern.search(archive.read(entry)) for pattern in SECRET_PATTERNS):
                            raise ValueError(f'Possible credential in saved archive: {source.name}: {path.name}')
            target.write(source, source.name)
    receipt = {'file': output.name, 'bytes': output.stat().st_size,
               'sha256': hashlib.sha256(output.read_bytes()).hexdigest(), 'archives': len(records)}
    output.with_suffix('.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
