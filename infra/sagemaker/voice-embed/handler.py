"""Minimal SageMaker inference stub for maliburoad-voice-embed.

Replace load_model / embed_audio with SpeechBrain ECAPA (or pyannote) in the
real container image. This stub is documentation + shape only — not deployed.
"""
from __future__ import annotations

import json
from typing import Any


def model_fn(model_dir: str) -> Any:
    """SageMaker entry: load ECAPA once at container start.

    Real implementation::

        from speechbrain.inference.speaker import EncoderClassifier
        return EncoderClassifier.from_hparams(
            source="speechbrain/spkrec-ecapa-voxceleb",
            savedir=model_dir,
        )
    """
    return {"model_dir": model_dir, "backend": "stub"}


def input_fn(request_body: bytes, content_type: str = "application/octet-stream") -> bytes:
    if content_type not in (
        "application/octet-stream",
        "audio/wav",
        "audio/x-wav",
        "audio/flac",
    ):
        raise ValueError(f"Unsupported content_type: {content_type}")
    return request_body


def predict_fn(audio: bytes, model: Any) -> list[float]:
    """Return speaker embedding. Stub: zeros; production calls model.encode_batch."""
    _ = model
    # Real: waveform = load_audio(audio); emb = model.encode_batch(waveform)
    dim = 192
    if not audio:
        return [0.0] * dim
    # Deterministic placeholder so local smoke of the handler is non-empty
    return [((b % 256) / 127.5) - 1.0 for b in audio[:dim]] + [0.0] * max(0, dim - len(audio))


def output_fn(prediction: list[float], accept: str = "application/json") -> str:
    _ = accept
    return json.dumps({"embedding": prediction, "dim": len(prediction)})
