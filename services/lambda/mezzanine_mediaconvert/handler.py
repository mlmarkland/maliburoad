"""Submit and poll MediaConvert HLS jobs; write master.m3u8 when complete."""

from __future__ import annotations

import json
from typing import Any

import boto3


def _endpoint(client) -> str:
    resp = client.describe_endpoints(Mode="DEFAULT")
    return resp["Endpoints"][0]["Url"]


def _job_settings(*, role_arn: str, source_uri: str, dest_uri: str) -> dict[str, Any]:
    return {
        "Role": role_arn,
        "AccelerationSettings": {"Mode": "PREFERRED"},
        "Settings": {
            "TimecodeConfig": {"Source": "ZEROBASED"},
            "Inputs": [
                {
                    "FileInput": source_uri,
                    "AudioSelectors": {"Audio Selector 1": {"DefaultSelection": "DEFAULT"}},
                    "VideoSelector": {},
                }
            ],
            "OutputGroups": [
                {
                    "Name": "HLS 1080p24",
                    "OutputGroupSettings": {
                        "Type": "HLS_GROUP_SETTINGS",
                        "HlsGroupSettings": {
                            "Destination": dest_uri,
                            "SegmentLength": 6,
                            "MinSegmentLength": 0,
                            "DirectoryStructure": "SINGLE_DIRECTORY",
                            "ManifestDurationFormat": "INTEGER",
                            "StreamInfResolution": "INCLUDE",
                            "ClientCache": "ENABLED",
                            "CodecSpecification": "RFC_4281",
                            "OutputSelection": "MANIFESTS_AND_SEGMENTS",
                            "SegmentControl": "SEGMENTED_FILES",
                        },
                    },
                    "Outputs": [
                        {
                            "NameModifier": "_1080p24",
                            "ContainerSettings": {"Container": "M3U8", "M3u8Settings": {}},
                            "VideoDescription": {
                                "Width": 1920,
                                "Height": 1080,
                                "ScalingBehavior": "DEFAULT",
                                "RespondToAfd": "NONE",
                                "CodecSettings": {
                                    "Codec": "H_264",
                                    "H264Settings": {
                                        "RateControlMode": "QVBR",
                                        "QvbrSettings": {"QvbrQualityLevel": 8},
                                        "MaxBitrate": 5000000,
                                        "FramerateControl": "SPECIFIED",
                                        "FramerateNumerator": 24,
                                        "FramerateDenominator": 1,
                                        "GopSize": 2,
                                        "GopSizeUnits": "SECONDS",
                                        "CodecProfile": "MAIN",
                                        "CodecLevel": "LEVEL_4",
                                        "SceneChangeDetect": "ENABLED",
                                    },
                                },
                            },
                            "AudioDescriptions": [
                                {
                                    "AudioSourceName": "Audio Selector 1",
                                    "CodecSettings": {
                                        "Codec": "AAC",
                                        "AacSettings": {
                                            "Bitrate": 128000,
                                            "CodingMode": "CODING_MODE_2_0",
                                            "SampleRate": 48000,
                                        },
                                    },
                                }
                            ],
                        }
                    ],
                }
            ],
        },
    }


def _write_master_playlist(s3, bucket: str, prefix: str, variant_name: str) -> str:
    prefix = prefix.rstrip("/") + "/"
    master_key = f"{prefix}master.m3u8"
    body = (
        "#EXTM3U\n"
        "#EXT-X-VERSION:3\n"
        '#EXT-X-STREAM-INF:BANDWIDTH=5000000,RESOLUTION=1920x1080,CODECS="avc1.4d401f,mp4a.40.2"\n'
        f"{variant_name}\n"
    )
    s3.put_object(Bucket=bucket, Key=master_key, Body=body.encode(), ContentType="application/vnd.apple.mpegurl")
    return master_key


def _submit(event: dict[str, Any]) -> dict[str, Any]:
    bucket = event["source_s3_bucket"]
    source_key = event["source_s3_key"]
    mezzanine_prefix = event.get("mezzanine_s3_prefix", "fan/film/mezzanine/")
    role_arn = event["mediaconvert_role_arn"]

    source_uri = f"s3://{bucket}/{source_key}"
    dest_uri = f"s3://{bucket}/{mezzanine_prefix.rstrip('/')}/"

    mc = boto3.client("mediaconvert", endpoint_url=_endpoint(boto3.client("mediaconvert")))
    job = mc.create_job(**_job_settings(role_arn=role_arn, source_uri=source_uri, dest_uri=dest_uri))
    job_id = job["Job"]["Id"]

    result = {
        "action": "poll",
        "status": "PROGRESSING",
        "mediaconvert_job_id": job_id,
        "mezzanine_s3_prefix": mezzanine_prefix,
        "source_s3_bucket": bucket,
        "source_s3_key": source_key,
        "mediaconvert_role_arn": role_arn,
    }
    print(json.dumps(result))
    return result


def _poll(event: dict[str, Any]) -> dict[str, Any]:
    bucket = event["source_s3_bucket"]
    source_key = event["source_s3_key"]
    mezzanine_prefix = event.get("mezzanine_s3_prefix", "fan/film/mezzanine/")
    job_id = event["mediaconvert_job_id"]

    mc = boto3.client("mediaconvert", endpoint_url=_endpoint(boto3.client("mediaconvert")))
    desc = mc.get_job(Id=job_id)["Job"]
    status = desc["Status"]

    if status in {"ERROR", "CANCELED"}:
        raise RuntimeError(f"MediaConvert job {job_id} failed: {status} {desc.get('ErrorMessage', '')}")

    if status != "COMPLETE":
        result = {
            "action": "poll",
            "status": "PROGRESSING",
            "mediaconvert_job_id": job_id,
            "mezzanine_s3_prefix": mezzanine_prefix,
            "source_s3_bucket": bucket,
            "source_s3_key": source_key,
            "mediaconvert_role_arn": event.get("mediaconvert_role_arn", ""),
        }
        print(json.dumps(result))
        return result

    s3 = boto3.client("s3")
    listed = s3.list_objects_v2(Bucket=bucket, Prefix=mezzanine_prefix)
    keys = [o["Key"] for o in listed.get("Contents", []) if o["Key"].endswith(".m3u8")]
    variant = None
    for key in keys:
        name = key.split("/")[-1]
        if name != "master.m3u8":
            variant = name
            break
    if not variant:
        raise RuntimeError("No variant HLS playlist found after MediaConvert")

    master_key = _write_master_playlist(s3, bucket, mezzanine_prefix, variant)

    result = {
        "action": "poll",
        "status": "COMPLETE",
        "mediaconvert_job_id": job_id,
        "mezzanine_s3_prefix": mezzanine_prefix,
        "master_playlist_key": master_key,
        "variant_playlist": variant,
        "source_s3_bucket": bucket,
        "source_s3_key": source_key,
    }
    print(json.dumps(result))
    return result


def handler(event, _context):
    action = event.get("action", "submit")
    if action == "submit":
        return _submit(event)
    if action == "poll":
        return _poll(event)
    raise ValueError(f"unknown action: {action}")