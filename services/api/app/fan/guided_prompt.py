"""Generate unique Guided Remix prompts via xAI Responses API (web + X search)."""

from __future__ import annotations

from app.fan.remix_prompt import (
    build_remix_system_prompt as _build_system_prompt,
    generate_guided_remix_prompt,
    sanitize_remix_prompt as _sanitize_prompt,
)

__all__ = [
    "_build_system_prompt",
    "_sanitize_prompt",
    "generate_guided_remix_prompt",
]


def _build_request_body(preset, *, scope_id: str, nonce: str, user_text: str | None = None):
    """Back-compat for tests — delegates to generate_guided_remix_prompt internals."""
    from app.fan.remix_prompt import (
        bucket_modifier_for_preset,
        build_remix_system_prompt,
    )
    from app.fan.guided_remix import build_guided_job_plan, get_guided_remix_bucket

    steer = (user_text or "").strip() or None
    plan = build_guided_job_plan(preset["id"], scope_id, decoder_unlocked=True)
    bucket = get_guided_remix_bucket(preset.get("bucket_id", "")) or {}
    from app.gen.clients.common import style_prompt_fragment

    style_id = preset.get("style_id", "")
    return {
        "model": "grok-4-fast",
        "instructions": build_remix_system_prompt(
            bucket_modifier=bucket_modifier_for_preset(preset),
            has_steer=bool(steer),
        ),
        "input": [
            {
                "role": "user",
                "content": "\n".join(
                    [
                        f"Bucket: {bucket.get('label') or preset.get('bucket_id', 'unknown')}",
                        f"Preset: {preset.get('label')} — {preset.get('description', '')}",
                        f"Seed fragment: {preset.get('prompt_fragment', '')}",
                        f"Style pack: {style_id} ({style_prompt_fragment(style_id) or style_id})",
                        (
                            f"Scope: {scope_id} · trim ~{plan.get('default_trim_sec', 6)}s · "
                            f"output_mode {plan.get('output_mode')}"
                        ),
                        (
                            f"User creative direction: {steer}"
                            if steer
                            else "User creative direction: (none — style preset and bucket lead)"
                        ),
                        f"Uniqueness nonce (internal only — never include in output): {nonce}",
                    ]
                ),
            }
        ],
        "tools": [{"type": "web_search"}, {"type": "x_search"}],
        "temperature": 0.95,
    }