from typing import Any

DEFAULT_WEIGHTS = {"tubi": 0.6, "amazon": 0.4}

PLATFORM_CLICK_EVENTS = {
    "platform_click_tubi": "tubi",
    "platform_click_amazon": "amazon",
}

REVIEW_EVENTS = {
    "review_click_rt",
    "review_click_letterboxd",
    "review_click_imdb",
}

FUNNEL_EVENTS = {
    "hub_visit",
    "trailer_play",
}

FAN_EVENTS = {
    "fan_studio_visit",
    "fan_job_complete",
    "fan_share_click",
    "fan_download_click",
    "fan_studio_watch_click",
    "fan_guided_create",
    "fan_extend_remix",
    "fan_full_film_remix_start",
    "fan_full_film_remix_complete",
    "fan_scene_lander_visit",
    "fan_prompt_preview_view",
}

WORKFLOW_BUCKETS = ("quick", "guided", "custom")

PLACEMENT_EVENTS = {
    "placement_ses_live",
    "placement_ses_dry_run",
}

# Higher mission priority when placement converts (Harness + swarm ingest)
PLACEMENT_PRIORITY_BOOST = {
    "placement_ses_live": 3,
    "placement_ses_dry_run": 1,
}


def compute_scorecard(
    events: list[dict[str, Any]],
    *,
    weights: dict[str, float] | None = None,
) -> dict[str, Any]:
    w = weights or DEFAULT_WEIGHTS
    tubi_w = float(w.get("tubi", DEFAULT_WEIGHTS["tubi"]))
    amazon_w = float(w.get("amazon", DEFAULT_WEIGHTS["amazon"]))

    platform_clicks = {"tubi": 0, "amazon": 0}
    funnel = {"hub_visit": 0, "trailer_play": 0}
    fan_advocacy: dict[str, int] = {key: 0 for key in FAN_EVENTS}
    reviews: dict[str, int] = {key: 0 for key in REVIEW_EVENTS}
    placement: dict[str, int] = {key: 0 for key in PLACEMENT_EVENTS}
    fan_by_workflow: dict[str, dict[str, int]] = {
        workflow: {"complete": 0, "watch": 0} for workflow in WORKFLOW_BUCKETS
    }
    hero_seo = {"lander_visits": 0, "lander_to_studio": 0}
    mission_priority_score = 0.0
    by_segment: dict[str, dict[str, int]] = {}
    by_medium: dict[str, int] = {}

    for event in events:
        event_type = event.get("event_type", "")
        segment = event.get("utm_source") or event.get("segment") or "unknown"
        medium = event.get("utm_medium") or "unknown"

        by_medium[medium] = by_medium.get(medium, 0) + 1

        if segment not in by_segment:
            by_segment[segment] = {"tubi": 0, "amazon": 0, "total": 0}
        by_segment[segment]["total"] += 1

        if event_type in PLATFORM_CLICK_EVENTS:
            platform = PLATFORM_CLICK_EVENTS[event_type]
            platform_clicks[platform] += 1
            by_segment[segment][platform] += 1
        elif event_type in FUNNEL_EVENTS:
            funnel[event_type] += 1
        elif event_type in FAN_EVENTS:
            fan_advocacy[event_type] += 1
            workflow = (event.get("workflow") or "").strip().lower()
            if workflow in fan_by_workflow:
                if event_type == "fan_job_complete":
                    fan_by_workflow[workflow]["complete"] += 1
                elif event_type == "fan_studio_watch_click":
                    fan_by_workflow[workflow]["watch"] += 1
            if event_type == "fan_scene_lander_visit":
                hero_seo["lander_visits"] += 1
        elif event_type in REVIEW_EVENTS:
            reviews[event_type] += 1
        elif event_type in PLACEMENT_EVENTS:
            placement[event_type] += 1
            mission_priority_score += PLACEMENT_PRIORITY_BOOST.get(event_type, 0)

    conversion_score = (
        platform_clicks["tubi"] * tubi_w + platform_clicks["amazon"] * amazon_w
    )

    fan_funnel = {
        "studio_visit": fan_advocacy.get("fan_studio_visit", 0),
        "job_complete": fan_advocacy.get("fan_job_complete", 0),
        "share_or_download": (
            fan_advocacy.get("fan_share_click", 0)
            + fan_advocacy.get("fan_download_click", 0)
        ),
        "watch_click": fan_advocacy.get("fan_studio_watch_click", 0),
        "complete_to_watch_rate": 0.0,
    }
    if fan_funnel["job_complete"]:
        fan_funnel["complete_to_watch_rate"] = round(
            fan_funnel["watch_click"] / fan_funnel["job_complete"],
            3,
        )

    return {
        "conversion_score": round(conversion_score, 2),
        "weights": {"tubi": tubi_w, "amazon": amazon_w},
        "platform_clicks": platform_clicks,
        "funnel": funnel,
        "fan_advocacy": fan_advocacy,
        "fan_funnel": fan_funnel,
        "fan_by_workflow": fan_by_workflow,
        "hero_seo": hero_seo,
        "reviews": reviews,
        "placement": placement,
        "mission_priority_score": round(mission_priority_score, 2),
        "by_segment": by_segment,
        "by_medium": by_medium,
        "total_events": len(events),
    }