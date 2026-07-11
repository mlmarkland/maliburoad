"""PlaceWorkflow — durable HITL placement orchestration (PR-1b-f)."""

from __future__ import annotations

import json
import logging
import os
import uuid
from typing import Any

from app.config import settings
from app.place.hitl import BundleStatus, PlacementBundleOut, _now, get_bundle
from app.place.live_common import placement_succeeded

logger = logging.getLogger(__name__)


def _workflow_enabled() -> bool:
    mode = (settings.place_workflow_mode or "sync").strip().lower()
    return mode == "sfn" and bool((settings.place_workflow_arn or "").strip())


def _lambda_function_name() -> str:
    return os.environ.get("AWS_LAMBDA_FUNCTION_NAME", "").strip()


def _api_lambda_arn() -> str:
    explicit = (settings.place_workflow_lambda_arn or "").strip()
    if explicit:
        return explicit
    name = _lambda_function_name()
    if not name:
        return ""
    region = settings.aws_region
    account = os.environ.get("AWS_ACCOUNT_ID", "").strip()
    if not account:
        try:
            import boto3

            account = boto3.client("sts", region_name=region).get_caller_identity()["Account"]
        except Exception:
            logger.exception("unable to resolve AWS account for place workflow")
            return ""
    return f"arn:aws:lambda:{region}:{account}:function:{name}"


def place_single_channel(bundle_id: str, channel_id: str) -> str:
    from app.place.adapters import get_adapter, _service_for_channel
    from app.place.channel_text import channel_text
    from app.place.hitl import _save_bundle
    from app.place.live_common import placement_error

    bundle = get_bundle(bundle_id)
    if not bundle:
        raise KeyError(bundle_id)

    results = dict(bundle.placement_results or {})
    prior = results.get(channel_id)
    if prior and placement_succeeded(prior):
        return prior

    adapter = get_adapter(channel_id)
    caption = channel_text(bundle, channel_id)
    service = _service_for_channel(channel_id)
    try:
        if adapter:
            results[channel_id] = adapter.place(bundle, caption)
        else:
            results[channel_id] = f"manual:export:{channel_id}"
    except Exception as exc:
        results[channel_id] = placement_error(service, exc)

    bundle.placement_results = results
    _save_bundle(bundle)
    return results[channel_id]


def _write_placement_audit(bundle: PlacementBundleOut) -> None:
    """PR-1b-f audit trail — dual-write placement finalize to creatives bucket when configured."""
    bucket = (settings.creative_source_bucket or "").strip()
    if not bucket:
        return
    try:
        import boto3

        key = f"ops/placement-audit/{bundle.bundle_id}.json"
        body = {
            "bundle_id": bundle.bundle_id,
            "status": bundle.status.value if hasattr(bundle.status, "value") else str(bundle.status),
            "placed_at": bundle.placed_at,
            "placement_results": bundle.placement_results,
            "social_channels": bundle.social_channels,
            "private_channels": bundle.private_channels,
            "workflow_execution_arn": getattr(bundle, "placement_workflow_execution_arn", None),
            "workflow_started_at": getattr(bundle, "placement_workflow_started_at", None),
            "audited_at": _now(),
        }
        boto3.client("s3", region_name=settings.aws_region).put_object(
            Bucket=bucket,
            Key=key,
            Body=json.dumps(body, indent=2).encode("utf-8"),
            ContentType="application/json",
        )
    except Exception:
        logger.exception("placement audit write failed for %s", bundle.bundle_id)


def finalize_bundle_placement(bundle_id: str) -> PlacementBundleOut:
    from app.events import log_event
    from app.place.hitl import _save_bundle

    bundle = get_bundle(bundle_id)
    if not bundle:
        raise KeyError(bundle_id)

    channels = bundle.social_channels + bundle.private_channels
    channel_results = [bundle.placement_results.get(channel_id, "") for channel_id in channels]
    if channel_results and not all(":error:" in result for result in channel_results):
        bundle.status = BundleStatus.PLACED
        bundle.placed_at = bundle.placed_at or _now()

    _save_bundle(bundle)
    _write_placement_audit(bundle)

    email_result = (bundle.placement_results or {}).get("email", "")
    if email_result.startswith("ses:sent:"):
        log_event(
            {
                "event_type": "placement_ses_live",
                "segment": "hitl_placement",
                "utm_medium": "ses",
                "bundle_id": bundle.bundle_id,
                "placement_result": email_result,
            }
        )
    elif email_result.startswith("ses:dry-run:"):
        log_event(
            {
                "event_type": "placement_ses_dry_run",
                "segment": "hitl_placement",
                "utm_medium": "ses",
                "bundle_id": bundle.bundle_id,
            }
        )
    return bundle


def run_place_workflow_sync(bundle_id: str) -> PlacementBundleOut:
    bundle = get_bundle(bundle_id)
    if not bundle:
        raise KeyError(bundle_id)

    for channel_id in bundle.social_channels + bundle.private_channels:
        place_single_channel(bundle_id, channel_id)
    return finalize_bundle_placement(bundle_id)


def start_place_workflow(bundle_id: str) -> str:
    import boto3

    bundle = get_bundle(bundle_id)
    if not bundle:
        raise KeyError(bundle_id)

    channels = bundle.social_channels + bundle.private_channels
    if not channels:
        raise ValueError("Bundle has no channels selected")

    client = boto3.client("stepfunctions", region_name=settings.aws_region)
    execution_name = f"place-{bundle_id[:8]}-{uuid.uuid4().hex[:10]}"
    response = client.start_execution(
        stateMachineArn=settings.place_workflow_arn.strip(),
        name=execution_name[:80],
        input=json.dumps({"bundle_id": bundle_id, "channels": channels}),
    )
    return response["executionArn"]


def dispatch_place_workflow(bundle_id: str) -> PlacementBundleOut:
    from app.place.hitl import _save_bundle

    bundle = get_bundle(bundle_id)
    if not bundle:
        raise KeyError(bundle_id)

    if _workflow_enabled():
        try:
            execution_arn = start_place_workflow(bundle_id)
            bundle.placement_workflow_execution_arn = execution_arn
            bundle.placement_workflow_started_at = _now()
            _save_bundle(bundle)
            return bundle
        except Exception:
            logger.exception(
                "PlaceWorkflow SFN start failed for %s — falling back to sync placement",
                bundle_id,
            )

    return run_place_workflow_sync(bundle_id)


def handle_place_workflow_action(event: dict[str, Any]) -> dict[str, Any]:
    action = event.get("maliburoad_action")
    bundle_id = str(event.get("bundle_id", "")).strip()
    if not bundle_id:
        raise ValueError("bundle_id is required")

    if action == "place_channel":
        channel_id = str(event.get("channel_id", "")).strip()
        if not channel_id:
            raise ValueError("channel_id is required")
        result = place_single_channel(bundle_id, channel_id)
        return {"ok": True, "bundle_id": bundle_id, "channel_id": channel_id, "result": result}

    if action == "finalize_placement":
        bundle = finalize_bundle_placement(bundle_id)
        return {
            "ok": True,
            "bundle_id": bundle_id,
            "status": bundle.status.value,
            "placement_results": bundle.placement_results,
        }

    raise ValueError(f"Unknown place workflow action: {action}")