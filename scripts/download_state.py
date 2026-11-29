"""Download private state only after a successful S3 existence check."""

import os
from pathlib import Path

import boto3

from navguard.cloud import download_state

if __name__ == '__main__':
    restored = download_state(boto3.client('s3'), os.environ['RAW_BUCKET'],
                              Path('data/live/navguard.duckdb'))
    print('Private state restored' if restored else 'State key confirmed absent; first run')
