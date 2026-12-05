"""Preview or send one batch's verified Bronze inputs to an existing S3 bucket."""

import argparse
import base64
import hashlib
import json
from pathlib import Path


def upload(batch, bucket, owner, client=None):
    manifest = json.loads((batch / "manifest.json").read_text(encoding="utf-8"))
    bronze = (batch / "bronze").resolve()
    if manifest["batch_id"] != batch.name:
        raise ValueError("Batch directory does not match the manifest")
    plan = []
    for filename, expected in sorted(manifest["input_sha256"].items()):
        path = (bronze / filename).resolve()
        if not path.is_relative_to(bronze):
            raise ValueError("Input outside the Bronze directory")
        with path.open("rb") as stream:
            checksum = hashlib.file_digest(stream, "sha256").digest()
        if checksum.hex() != expected:
            raise ValueError(f"Input changed: {filename}")
        key = f"northstar/raw/{batch.name}/{filename}"
        plan.append((path, key, base64.b64encode(checksum).decode()))
    for path, key, checksum in plan:
        if client is not None:
            with path.open("rb") as stream:
                try:
                    client.put_object(
                        Bucket=bucket,
                        Key=key,
                        Body=stream,
                        ChecksumSHA256=checksum,
                        ChecksumAlgorithm="SHA256",
                        ExpectedBucketOwner=owner,
                        ServerSideEncryption="AES256",
                        IfNoneMatch="*",
                    )
                except Exception as exc:
                    details = getattr(exc, "response", {})
                    if details.get("ResponseMetadata", {}).get("HTTPStatusCode") != 412:
                        raise
                    current = client.head_object(
                        Bucket=bucket,
                        Key=key,
                        ExpectedBucketOwner=owner,
                        ChecksumMode="ENABLED",
                    )
                    if current.get("ChecksumSHA256") != checksum:
                        raise ValueError(
                            f"Existing S3 object has a different checksum: {key}"
                        ) from exc
    return {
        "mode": "uploaded" if client is not None else "preview",
        "batch_id": batch.name,
        "keys": [entry[1] for entry in plan],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path)
    parser.add_argument("--bucket", required=True)
    parser.add_argument(
        "--owner", required=True, help="12-digit AWS account ID that owns the bucket"
    )
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    s3 = None
    if args.apply:
        import boto3

        s3 = boto3.client("s3")
    print(json.dumps(upload(args.batch, args.bucket, args.owner, s3), indent=2))
