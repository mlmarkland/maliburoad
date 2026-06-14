#!/bin/bash
set -euo pipefail

: "${DRIVE_FILE_ID:?DRIVE_FILE_ID required}"
: "${SOURCE_S3_BUCKET:?SOURCE_S3_BUCKET required}"
: "${SOURCE_S3_KEY:?SOURCE_S3_KEY required}"

LOCAL_FILE="${LOCAL_FILENAME:-MalibuRoad_MotionPicture.mp4}"
TMP="/tmp/${LOCAL_FILE}"

echo "Downloading Google Drive file ${DRIVE_FILE_ID} ..."
if [[ -n "${DRIVE_URL:-}" ]]; then
  gdown "${DRIVE_URL}" --fuzzy -O "${TMP}"
elif [[ -n "${DRIVE_RESOURCE_KEY:-}" ]]; then
  GDOWN_URL="https://drive.google.com/file/d/${DRIVE_FILE_ID}/view?usp=sharing&resourcekey=${DRIVE_RESOURCE_KEY}"
  gdown "${GDOWN_URL}" --fuzzy -O "${TMP}"
else
  gdown "${DRIVE_FILE_ID}" --fuzzy -O "${TMP}"
fi

BYTES=$(stat -c%s "${TMP}" 2>/dev/null || stat -f%z "${TMP}")
echo "Downloaded ${BYTES} bytes -> s3://${SOURCE_S3_BUCKET}/${SOURCE_S3_KEY}"

aws s3 cp "${TMP}" "s3://${SOURCE_S3_BUCKET}/${SOURCE_S3_KEY}" --content-type video/mp4

python3.12 - <<'PY'
import json, os, subprocess
bucket = os.environ["SOURCE_S3_BUCKET"]
key = os.environ["SOURCE_S3_KEY"]
raw = subprocess.check_output([
    "aws", "s3api", "head-object", "--bucket", bucket, "--key", key, "--output", "json"
], text=True)
meta = json.loads(raw)
print(json.dumps({
    "source_s3_bucket": bucket,
    "source_s3_key": key,
    "source_bytes": int(meta.get("ContentLength", 0)),
    "etag": meta.get("ETag", ""),
}))
PY