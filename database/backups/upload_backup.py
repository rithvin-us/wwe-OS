"""Upload one backup file to the R2/S3 bucket in BACKUP_S3_BUCKET.

Uses the same endpoint and keys as platform storage (STORAGE_S3_*), so no
extra credentials are needed. Prints the s3:// location on success.
Usage: python upload_backup.py <file>
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import boto3


def main() -> int:
    path = Path(sys.argv[1])
    bucket = os.environ["BACKUP_S3_BUCKET"]
    key = f"db/{path.name}"
    client = boto3.client(
        "s3",
        endpoint_url=os.environ.get("STORAGE_S3_ENDPOINT_URL") or None,
        region_name=os.environ.get("STORAGE_S3_REGION") or "auto",
        aws_access_key_id=os.environ.get("STORAGE_S3_ACCESS_KEY_ID") or None,
        aws_secret_access_key=os.environ.get("STORAGE_S3_SECRET_ACCESS_KEY") or None,
    )
    client.upload_file(str(path), bucket, key)
    # Read it back: an upload that cannot be listed did not land.
    size = client.head_object(Bucket=bucket, Key=key)["ContentLength"]
    if size != path.stat().st_size:
        print(f"uploaded size {size} != local size {path.stat().st_size}", file=sys.stderr)
        return 1
    print(f"s3://{bucket}/{key}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
