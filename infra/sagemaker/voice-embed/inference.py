"""SageMaker inference entry for SpeechBrain ECAPA-TDNN speaker embeddings."""
from __future__ import annotations

import io
import json
import logging
import tempfile
from pathlib import Path
from typing import Any

import torch
import torchaudio

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

_MODEL = None
_DEVICE = "cpu"


def model_fn(model_dir: str) -> Any:
    global _MODEL, _DEVICE
    from speechbrain.inference.speaker import EncoderClassifier

    _DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
    savedir = Path(model_dir) / "ecapa"
    if not savedir.is_dir():
        savedir = Path("/opt/ml/model/ecapa")
    logger.info("Loading ECAPA from %s device=%s", savedir, _DEVICE)
    _MODEL = EncoderClassifier.from_hparams(
        source="speechbrain/spkrec-ecapa-voxceleb",
        savedir=str(savedir),
        run_opts={"device": _DEVICE},
    )
    return _MODEL


def input_fn(request_body: bytes, content_type: str = "application/octet-stream") -> bytes:
    if content_type not in (
        "application/octet-stream",
        "audio/wav",
        "audio/x-wav",
        "audio/flac",
        "audio/mpeg",
    ):
        raise ValueError(f"Unsupported content_type: {content_type}")
    if not request_body:
        raise ValueError("empty audio body")
    return request_body


def _load_mono_16k(audio: bytes) -> torch.Tensor:
    # torchaudio load from buffer
    buf = io.BytesIO(audio)
    try:
        wav, sr = torchaudio.load(buf)
    except Exception:
        # write temp file for formats torchaudio needs on path
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            f.write(audio)
            path = f.name
        wav, sr = torchaudio.load(path)
        Path(path).unlink(missing_ok=True)
    if wav.shape[0] > 1:
        wav = wav.mean(dim=0, keepdim=True)
    if sr != 16000:
        wav = torchaudio.functional.resample(wav, sr, 16000)
    return wav


def predict_fn(audio: bytes, model: Any) -> list[float]:
    wav = _load_mono_16k(audio)
    # encode_batch expects [batch, time]
    with torch.no_grad():
        emb = model.encode_batch(wav)
    vec = emb.squeeze().detach().cpu().float().numpy().tolist()
    if isinstance(vec[0], list):
        vec = vec[0]
    return [float(x) for x in vec]


def output_fn(prediction: list[float], accept: str = "application/json") -> str:
    _ = accept
    return json.dumps({"embedding": prediction, "dim": len(prediction), "backend": "speechbrain_ecapa"})
