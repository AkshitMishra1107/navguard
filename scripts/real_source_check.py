"""Inspect one official AMFI response in memory, without retaining NAV data."""

import hashlib
import json
import time
from datetime import datetime, timezone

from navguard.capture import fetch
from navguard.config import ROOT, contract
from navguard.parser import parse


def main():
    start = time.perf_counter()
    body, status = fetch(contract()['source'], retries=1)
    fetched_at = datetime.now(timezone.utc).isoformat()
    parsed = parse(body.decode('utf-8-sig', errors='strict'))
    report = {
        'checked_at': fetched_at, 'source': contract()['source'], 'http_status': status,
        'source_sha256': hashlib.sha256(body).hexdigest(), 'bytes': len(body),
        'parsed_rows': len(parsed.rows), 'rejected_rows': len(parsed.rejected),
        'nonblank_lines': parsed.nonblank_lines, 'accounting_ok': parsed.accounting_ok,
        'header_fingerprint': parsed.header_fingerprint,
        'duration_seconds': round(time.perf_counter() - start, 3),
        'raw_data_retained': False, 'nav_values_published': False,
        'scope': 'Single-response parser compatibility only; not live pipeline, accuracy, or historical evidence',
        'terms': 'https://www.amfiindia.com/terms-of-use',
    }
    report['passed'] = status == 200 and parsed.accounting_ok and len(parsed.rows) > 1000
    (ROOT / 'docs/real-source-verification.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
