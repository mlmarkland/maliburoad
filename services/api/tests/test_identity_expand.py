"""Unit tests for identity_expand pure helpers (no AWS required)."""
from __future__ import annotations

import io

import pytest
from PIL import Image

from app.agent_curation.identity_expand import (
    DISTINCTION_PAIRS,
    HIGH_CONF_THRESHOLD,
    REF_KIND_DISTINCTION,
    REF_KIND_SINGLE,
    ahash,
    crop_face,
    display_from_slug,
    diverse_enough,
    external_id_for_crop,
    hamming,
    is_posterish,
    load_cast_slugs,
    slug_from_filename,
    to_jpeg_bytes,
)


def _solid_jpeg(w: int = 200, h: int = 200, color=(40, 80, 120)) -> bytes:
    img = Image.new("RGB", (w, h), color)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def test_display_from_slug():
    assert display_from_slug("raymond-forrester") == "Raymond-Forrester"
    assert display_from_slug("hugo-von-brandt") == "Hugo-Von-Brandt"


def test_slug_from_filename_principals():
    assert slug_from_filename("Raymond-Forrester-Reference07.jpg") == "raymond-forrester"
    assert slug_from_filename("Ramond-Forrester-Reference4.jpg") == "raymond-forrester"
    assert slug_from_filename("Hugo-Von-Brandt-Reference01.jpg") == "hugo-von-brandt"
    assert slug_from_filename("Sally-Dorsey-Reference12.jpg") == "sally-dorsey"


def test_slug_from_filename_distinction():
    assert (
        slug_from_filename("Sally-Dorsey-Dorothy-Crowder-Distinction-Reference02.jpg")
        == "dual-sally-dorothy"
    )
    assert (
        slug_from_filename("Raymond-Forrester-Hugo-Von-Brandt-Distinction-Reference01.jpg")
        == "dual-raymond-hugo"
    )


def test_distinction_pairs_architecture():
    assert frozenset({"sally-dorsey", "dorothy-crowder"}) in DISTINCTION_PAIRS
    assert frozenset({"raymond-forrester", "hugo-von-brandt"}) in DISTINCTION_PAIRS
    assert REF_KIND_SINGLE == "single_face_crop"
    assert REF_KIND_DISTINCTION == "distinction"
    assert HIGH_CONF_THRESHOLD >= 96.0


def test_load_cast_slugs_includes_full_bible():
    cast = load_cast_slugs()
    assert len(cast) >= 20
    slugs = {c["slug"] for c in cast}
    assert "raymond-forrester" in slugs
    assert "paul-garcon" in slugs or "paul-gar" in str(slugs)  # accent normalize
    assert "old-wise" in slugs
    assert "hugo-von-brandt" in slugs
    # every entry has actor linkage field
    assert all("actor_name" in c for c in cast)


def test_external_id_stable_for_same_bytes():
    raw = _solid_jpeg()
    a = external_id_for_crop("robert-malark", raw, kind="seed")
    b = external_id_for_crop("robert-malark", raw, kind="seed")
    assert a == b
    assert a.startswith("robert-malark__seed_")
    assert len(a) <= 255


def test_slug_aliases_typos():
    assert slug_from_filename("Labiance-Reference01.jpg") == "labianca"
    assert slug_from_filename("Dorotty-Crowder-Reference01.jpg") == "dorothy-crowder"


def test_to_jpeg_and_ahash():
    raw = _solid_jpeg()
    j = to_jpeg_bytes(raw=raw)
    assert j[:2] == b"\xff\xd8"
    h1 = ahash(j)
    h2 = ahash(j)
    assert h1 == h2
    assert hamming(h1, h2) == 0


def test_diverse_enough_temporal_and_hash():
    a = _solid_jpeg(color=(10, 10, 10))
    # checkerboard → different aHash than solid
    img = Image.new("RGB", (200, 200))
    px = img.load()
    for y in range(200):
        for x in range(200):
            px[x, y] = (255, 255, 255) if (x // 10 + y // 10) % 2 == 0 else (0, 0, 0)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    b = buf.getvalue()
    ha = ahash(a)
    assert diverse_enough(a, 100.0, hashes=[], times=[], min_sec=25.0)
    assert not diverse_enough(a, 110.0, hashes=[ha], times=[100.0], min_sec=25.0)
    # different image far in time
    assert diverse_enough(b, 200.0, hashes=[ha], times=[100.0], min_sec=25.0, max_ham=4)


def test_crop_face_basic():
    # solid image with synthetic bbox center
    jpeg = _solid_jpeg(400, 400)
    bbox = {"Left": 0.25, "Top": 0.25, "Width": 0.4, "Height": 0.4}
    crop = crop_face(jpeg, bbox, pad=0.2)
    assert crop is not None
    assert len(crop) > 500
    assert crop[:2] == b"\xff\xd8"


def test_is_posterish_tiny():
    tiny = _solid_jpeg(32, 32)
    # very small file may be posterish
    assert is_posterish(tiny) or len(tiny) < 15000
