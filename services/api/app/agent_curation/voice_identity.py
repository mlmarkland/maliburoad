"""Voice identity: enroll + cosine match (SageMaker ECAPA or local fake).

When endpoint_name is unset, embeddings are a deterministic sha256-derived
vector so unit tests need no AWS. Production sets endpoint_name to the
async/sync SageMaker endpoint (see infra/sagemaker/voice-embed/README.md).
"""
from __future__ import annotations

import hashlib
import logging
import math
import uuid
from typing import Any, Protocol

logger = logging.getLogger(__name__)

FAKE_DIM = 16
DEFAULT_MATCH_THRESHOLD = 0.5


class VoiceStore(Protocol):
    def put(self, character_id: str, embedding: list[float]) -> str: ...

    def all(self) -> list[tuple[str, list[float]]]: ...


class InMemoryVoiceStore:
    """Ephemeral voice embedding bank for tests and local dry-runs."""

    def __init__(self) -> None:
        self._entries: list[tuple[str, str, list[float]]] = []
        # (embedding_id, character_id, embedding)

    def put(self, character_id: str, embedding: list[float]) -> str:
        eid = f"voice-{uuid.uuid4().hex[:12]}"
        self._entries.append((eid, character_id, list(embedding)))
        return eid

    def all(self) -> list[tuple[str, list[float]]]:
        return [(cid, list(emb)) for _eid, cid, emb in self._entries]

    def delete(self, character_id: str, voice_embedding_id: str) -> bool:
        before = len(self._entries)
        self._entries = [
            row
            for row in self._entries
            if not (row[0] == voice_embedding_id and row[1] == character_id)
        ]
        return len(self._entries) < before


def _cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = 0.0
    na = 0.0
    nb = 0.0
    for x, y in zip(a, b):
        dot += x * y
        na += x * x
        nb += y * y
    if na <= 0.0 or nb <= 0.0:
        return 0.0
    return dot / (math.sqrt(na) * math.sqrt(nb))


def _fake_embed_from_bytes(audio: bytes, dim: int = FAKE_DIM) -> list[float]:
    """Deterministic unit-ish vector from sha256(audio). No model required."""
    digest = hashlib.sha256(audio or b"").digest()
    # Expand digest if dim > 32 by re-hashing
    raw = bytearray(digest)
    while len(raw) < dim:
        raw.extend(hashlib.sha256(bytes(raw)).digest())
    out: list[float] = []
    for i in range(dim):
        # map byte 0..255 → [-1, 1]
        out.append((raw[i] / 127.5) - 1.0)
    return out


def _pcm_embed_from_wav(audio: bytes, dim: int = 192) -> list[float] | None:
    """Content-based embedding from WAV PCM when SageMaker is unset.

    Uses frame energy, ZCR, and coarse spectral bands — real signal features
    (not pure hash of raw bytes). Not ECAPA; production sets endpoint_name.
    """
    if not audio or len(audio) < 44:
        return None
    # RIFF/WAVE
    if audio[:4] != b"RIFF" or audio[8:12] != b"WAVE":
        return None
    # find data chunk
    i = 12
    data = b""
    while i + 8 <= len(audio):
        cid = audio[i : i + 4]
        clen = int.from_bytes(audio[i + 4 : i + 8], "little")
        if cid == b"data":
            data = audio[i + 8 : i + 8 + clen]
            break
        i += 8 + clen + (clen % 2)
    if len(data) < 512:
        return None
    # assume 16-bit mono PCM (MediaConvert extract path)
    n = len(data) // 2
    if n < 256:
        return None
    samples: list[float] = []
    step = max(1, n // 8000)
    for j in range(0, n, step):
        s = int.from_bytes(data[j * 2 : j * 2 + 2], "little", signed=True) / 32768.0
        samples.append(s)
    if len(samples) < 64:
        return None
    frame = 64
    feats: list[float] = []
    for start in range(0, len(samples) - frame, frame // 2):
        chunk = samples[start : start + frame]
        energy = sum(x * x for x in chunk) / frame
        zcr = sum(
            1 for a, b in zip(chunk, chunk[1:]) if (a >= 0) != (b >= 0)
        ) / max(1, frame - 1)
        # coarse bands via simple DFT bins
        bands = [0.0, 0.0, 0.0, 0.0]
        for k, x in enumerate(chunk):
            bands[k % 4] += abs(x)
        feats.extend([energy, zcr, *bands])
        if len(feats) >= dim:
            break
    while len(feats) < dim:
        feats.append(0.0)
    feats = feats[:dim]
    # L2 normalize
    norm = math.sqrt(sum(x * x for x in feats)) or 1.0
    return [x / norm for x in feats]


class VoiceIdentityClient:
    """Enroll / match speaker embeddings via store + optional SageMaker endpoint."""

    def __init__(
        self,
        store: VoiceStore,
        endpoint_name: str | None = None,
        region: str = "us-east-1",
    ) -> None:
        self.store = store
        import os

        env_ep = (os.environ.get("VOICE_EMBED_ENDPOINT") or "").strip()
        self.endpoint_name = (endpoint_name or env_ep or "").strip() or None
        self.region = region or "us-east-1"
        self.last_embed_mode = "unset"

    def _embed(self, audio: bytes) -> list[float]:
        if self.endpoint_name:
            self.last_embed_mode = "sagemaker_ecapa"
            return self._embed_sagemaker(audio)
        pcm = _pcm_embed_from_wav(audio)
        if pcm is not None:
            self.last_embed_mode = "real_audio_pcm_embed"
            return pcm
        self.last_embed_mode = "hash_fallback"
        return _fake_embed_from_bytes(audio, dim=192)

    def _embed_sagemaker(self, audio: bytes) -> list[float]:
        import json

        import boto3

        client = boto3.client("sagemaker-runtime", region_name=self.region)
        # Sync invoke; async path can wrap with InvokeEndpointAsync later.
        resp = client.invoke_endpoint(
            EndpointName=self.endpoint_name,
            ContentType="application/octet-stream",
            Body=audio,
        )
        body = resp["Body"].read()
        payload = json.loads(body)
        if isinstance(payload, dict) and "embedding" in payload:
            emb = payload["embedding"]
        elif isinstance(payload, list):
            emb = payload
        else:
            raise ValueError(f"Unexpected SageMaker voice embed payload: {type(payload)}")
        return [float(x) for x in emb]

    def enroll(self, character_id: str, audio: bytes) -> str:
        """Embed audio and store under character_id. Returns embedding id."""
        emb = self._embed(audio)
        eid = self.store.put(character_id, emb)
        logger.debug("voice enroll character_id=%s id=%s dim=%s", character_id, eid, len(emb))
        return eid

    def match(
        self,
        audio: bytes,
        threshold: float = DEFAULT_MATCH_THRESHOLD,
    ) -> list[dict[str, Any]]:
        """Cosine-match audio against all enrolled embeddings.

        Returns list of {character_id, score} for scores >= threshold,
        sorted by score descending. Best score per character is kept.
        """
        query = self._embed(audio)
        best: dict[str, float] = {}
        for character_id, emb in self.store.all():
            score = _cosine(query, emb)
            prev = best.get(character_id)
            if prev is None or score > prev:
                best[character_id] = score
        hits = [
            {"character_id": cid, "score": score}
            for cid, score in best.items()
            if score >= threshold
        ]
        hits.sort(key=lambda h: float(h["score"]), reverse=True)
        return hits

    def delete(self, character_id: str, voice_embedding_id: str) -> bool:
        delete = getattr(self.store, "delete", None)
        if not callable(delete):
            return False
        return bool(delete(character_id, voice_embedding_id))
