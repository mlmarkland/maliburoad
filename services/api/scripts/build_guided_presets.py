"""One-off builder for guided-remix-presets.json v2 (9-bucket grid)."""
from __future__ import annotations

import json
from pathlib import Path

BUCKETS = [
    (
        "visual-aesthetic",
        "visual",
        1,
        1,
        "Visual Aesthetic",
        "Aesthetic",
        "Surface look, texture, and material world",
        "Emphasize strong visual style, texture, and aesthetic cohesion.",
    ),
    (
        "color-lighting",
        "visual",
        1,
        2,
        "Color & Lighting",
        "Color",
        "Palette, contrast, and light behavior",
        "Focus heavily on color palette, lighting quality, and mood through light.",
    ),
    (
        "framing-composition",
        "visual",
        1,
        3,
        "Framing & Composition",
        "Framing",
        "Camera distance, angle, and spatial design",
        "Prioritize deliberate camera framing, composition, and spatial storytelling.",
    ),
    (
        "cinematic-tone",
        "atmosphere",
        2,
        1,
        "Cinematic Tone & Mood",
        "Tone",
        "Emotional temperature and suspense curve",
        "Strongly emphasize emotional atmosphere and psychological tone.",
    ),
    (
        "psychedelic-surreal",
        "atmosphere",
        2,
        2,
        "Psychedelic / Surreal",
        "Psychedelic",
        "Altered perception and dream rupture",
        "Lean into dreamlike, distorted, or hallucinatory visual logic while staying coherent.",
    ),
    (
        "narrative-perspective",
        "atmosphere",
        2,
        3,
        "Narrative Perspective",
        "Perspective",
        "Whose eyes — intimacy, distance, unreliability",
        "Shape the prompt around a specific storytelling viewpoint or camera voice.",
    ),
    (
        "era-influence",
        "genre",
        3,
        1,
        "Era Influence",
        "Era",
        "Decade texture and period mood",
        "Infuse authentic period-appropriate visual language and texture.",
    ),
    (
        "filmic-genre",
        "genre",
        3,
        2,
        "Filmic / Genre Reference",
        "Genre",
        "Cinema lineage and thriller grammar",
        "Draw from classic cinematic language and genre conventions of the chosen reference.",
    ),
    (
        "experimental-wildcard",
        "genre",
        3,
        3,
        "Experimental / Wildcard",
        "Wildcard",
        "Rule-breaking form and avant-garde play",
        "Allow more unconventional or bold visual approaches.",
    ),
]

PRESETS_BY_BUCKET: dict[str, list[tuple[str, str, str, str, str]]] = {
    "visual-aesthetic": [
        ("sun-bleached-noir", "Sun-Bleached Noir", "Faded coastal glare, washed highlights, dry Malibu decay", "sun-bleached noir, faded coastal highlights, dry decay texture", "neo_noir"),
        ("velvet-shadow", "Velvet Shadow", "Soft deep shadows, tactile darkness, intimate luxury noir", "velvet shadow texture, soft deep blacks, intimate luxury noir", "neo_noir"),
        ("acid-dream", "Acid Dream", "Liquid color bleed, hallucinatory surface shimmer", "acid dream surfaces, liquid color bleed, hallucinatory shimmer", "psychedelic"),
        ("retro-futurism", "Retro Futurism", "Past-forward tech, analog sci-fi sheen, nostalgic tomorrow", "retro futurism, analog sci-fi sheen, nostalgic tomorrow aesthetic", "psychedelic"),
        ("minimalist-decay", "Minimalist Decay", "Sparse frames, elegant ruin, negative space dread", "minimalist decay, sparse frames, elegant ruin, negative space", "raw"),
        ("hyper-real", "Hyper-Real", "Crisp hyper-detail, tactile skin and fabric, almost too vivid", "hyper-real detail, tactile textures, vivid independent film realism", "raw"),
    ],
    "color-lighting": [
        ("neon-drift", "Neon Drift", "Electric magenta-teal drift, night-city glow bleeding into fog", "neon drift lighting, electric magenta-teal, night fog glow", "psychedelic"),
        ("golden-hour-dread", "Golden Hour Dread", "Warm sunset beauty with ominous undercurrent", "golden hour dread, warm sunset light with ominous undertone", "neo_noir"),
        ("high-contrast-noir", "High Contrast Noir", "Crushed blacks, razor highlights, classic noir separation", "high contrast noir lighting, crushed blacks, razor highlights", "neo_noir"),
        ("acid-wash", "Acid Wash", "Chemically saturated color flood, unstable chroma tides", "acid wash color, saturated unstable chroma, psychedelic flood", "psychedelic"),
        ("cool-blue-melancholy", "Cool Blue Melancholy", "Moonlit blue wash, lonely cool tones, suspended grief", "cool blue melancholy, moonlit wash, lonely suspended grief", "neo_noir"),
        ("overexposed-heat", "Overexposed Heat", "Blown highlights, desert glare, sweaty overexposed tension", "overexposed heat, blown highlights, desert glare tension", "raw"),
    ],
    "framing-composition": [
        ("tight-intimate", "Tight Intimate", "Close faces, shallow space, confessional proximity", "tight intimate framing, close faces, confessional proximity", "raw"),
        ("wide-epic", "Wide Epic", "Landscape scale, small figures, fate in the frame", "wide epic composition, landscape scale, small figures in fate", "neo_noir"),
        ("dutch-angle-paranoia", "Dutch Angle Paranoia", "Tilted horizons, unstable world, creeping wrongness", "dutch angle paranoia, tilted horizons, unstable world", "psychedelic"),
        ("symmetry-obsession", "Symmetry Obsession", "Centered obsessive symmetry, Kubrickian unease", "symmetry obsession, centered frames, Kubrickian unease", "neo_noir"),
        ("handheld-unsteady", "Handheld Unsteady", "Breathing camera, documentary urgency, raw chase energy", "handheld unsteady camera, documentary urgency, raw chase", "raw"),
    ],
    "cinematic-tone": [
        ("seductive-danger", "Seductive Danger", "Alluring threat, heat and risk intertwined", "seductive danger tone, alluring threat, heat and risk", "neo_noir"),
        ("quiet-tension", "Quiet Tension", "Held breath silence, micro-movements, imminent snap", "quiet tension, held breath silence, imminent snap", "raw"),
        ("melancholic-heat", "Melancholic Heat", "Sad warmth, nostalgic ache under sun", "melancholic heat, sad warmth, nostalgic ache", "neo_noir"),
        ("paranoia-rising", "Paranoia Rising", "Escalating suspicion, eyes everywhere, trust collapsing", "paranoia rising, escalating suspicion, trust collapsing", "psychedelic"),
        ("dreamlike-detachment", "Dreamlike Detachment", "Floating emotional distance, Lynch-adjacent drift", "dream logic, non-linear symbolism, subconscious neo-noir drift", "psychedelic"),
        ("oppressive-atmosphere", "Oppressive Atmosphere", "Heavy air, claustrophobic mood, slow crushing dread", "oppressive atmosphere, claustrophobic mood, slow crushing dread", "raw"),
    ],
    "psychedelic-surreal": [
        ("lsd-cathedral", "LSD Cathedral", "Sacred psychedelic architecture, stained-glass motion", "LSD cathedral, sacred psychedelic architecture, stained-glass motion", "psychedelic"),
        ("fractured-reality", "Fractured Reality", "Splintered space, broken continuity, shard worlds", "fractured reality, splintered space, broken continuity", "psychedelic"),
        ("melting-paradise", "Melting Paradise", "Malibu paradise liquefying, beauty dissolving", "melting paradise, Malibu beauty liquefying, surreal dissolve", "psychedelic"),
        ("eternal-loop", "Eternal Loop", "Recursive time, déjà vu loops, trapped recurrence", "eternal loop, recursive time, déjà vu trapped recurrence", "psychedelic"),
        ("distorted-memory", "Distorted Memory", "Unreliable recall, warped flashback texture", "distorted memory, warped flashback texture, unreliable recall", "psychedelic"),
        ("hallucinatory-logic", "Hallucinatory Logic", "Dream cause-effect, impossible connections feel true", "hallucinatory logic, impossible connections, dream cause-effect", "psychedelic"),
    ],
    "narrative-perspective": [
        ("intimate-confession", "Intimate Confession", "First-person emotional spill, vulnerable direct address", "intimate confession perspective, vulnerable direct emotional address", "raw"),
        ("detached-observer", "Detached Observer", "Cool surveillance distance, clinical watching", "detached observer perspective, cool surveillance distance", "neo_noir"),
        ("unreliable-narrator", "Unreliable Narrator", "Shifting truth, contradictory POV, doubt the frame", "unreliable narrator perspective, shifting truth, doubtful frame", "psychedelic"),
        ("voyeuristic-gaze", "Voyeuristic Gaze", "Peering through barriers, forbidden watching", "voyeuristic gaze, peering through barriers, forbidden watching", "neo_noir"),
        ("first-person-fragmented", "First-Person Fragmented", "Splintered POV shards, identity in pieces", "first-person fragmented perspective, splintered POV shards", "psychedelic"),
    ],
    "era-influence": [
        ("1960s-psychedelia", "1960s Psychedelia", "Acid-era palette, period paranoia, analog warmth", "1960s psychedelia era, acid-era palette, period paranoia", "psychedelic"),
        ("1970s-sleaze", "1970s Sleaze", "Grainy seventies grit, sun-faded sleaze, analog unease", "1970s sleaze era, grainy grit, sun-faded analog unease", "neo_noir"),
        ("1980s-neon", "1980s Neon", "Neon-soaked eighties, chrome night, VHS glow", "1980s neon era, chrome night, VHS glow aesthetic", "neo_noir"),
        ("timeless-dream", "Timeless Dream", "Era-less dreamscape, floating outside history", "timeless dream era, era-less dreamscape, floating outside history", "psychedelic"),
        ("modern-decay", "Modern Decay", "Contemporary rot, present-day unease, digital grime", "modern decay era, contemporary rot, digital grime unease", "raw"),
        ("retro-futurist-era", "Retro Futurist", "Yesterday's tomorrow, vintage sci-fi optimism gone sour", "retro futurist era, vintage sci-fi optimism gone sour", "psychedelic"),
    ],
    "filmic-genre": [
        ("hitchcockian", "Hitchcockian", "Suspense architecture, elegant dread, formal precision", "Hitchcockian suspense, elegant dread, formal precision", "neo_noir"),
        ("1970s-thriller", "1970s Thriller", "New Hollywood tension, paranoid pacing, gritty thriller", "1970s thriller genre, New Hollywood tension, gritty pacing", "neo_noir"),
        ("1980s-action", "1980s Action", "High-energy eighties pulse, kinetic neon momentum", "1980s action genre, kinetic neon momentum, high energy", "vertical"),
        ("neo-noir-glitch", "Neo-Noir Glitch", "Digital corruption rupturing noir — electric datamosh", "glitch art neo-noir, datamosh accents, electric corruption", "neo_noir"),
        ("david-lynch-surreal", "David Lynch Surreal", "Uncanny Americana, subconscious dread, red-curtain logic", "David Lynch surreal, uncanny Americana, subconscious dread", "psychedelic"),
        ("french-new-wave", "French New Wave", "Jump-cut poetry, playful form, intellectual cool", "French New Wave reference, jump-cut poetry, intellectual cool", "raw"),
    ],
    "experimental-wildcard": [
        ("slow-cinema", "Slow Cinema", "Long holds, minimal cuts, meditative temporal stretch", "slow cinema, long holds, minimal cuts, meditative stretch", "raw"),
        ("hyper-edited-montage", "Hyper-Edited Montage", "Rapid associative cuts, rhythmic visual percussion", "hyper-edited montage, rapid associative cuts, visual percussion", "vertical"),
        ("music-video-logic", "Music Video Logic", "Beat-driven visuals, stylized performance energy", "music video logic, beat-driven visuals, stylized performance", "vertical"),
        ("documentary-intrusion", "Documentary Intrusion", "Raw factual texture breaking fiction's wall", "documentary intrusion, raw factual texture breaking fiction", "raw"),
        ("abstract-expression", "Abstract Expression", "Non-literal color-motion, pure visual emotion", "abstract expression, non-literal color-motion, pure visual emotion", "psychedelic"),
    ],
}

LEGACY = [
    ("dream-logic", "cinematic-tone", "Dream Logic", "Surreal jumps, symbolic doubles — classic pick", "dream logic, non-linear symbolism, subconscious neo-noir", "psychedelic", False),
    ("remix-anime", "filmic-genre", "Remix as Anime", "Cel shading, heightened motion — classic pick", "anime-inspired cel shading, dramatic motion lines, expressive eyes", "vertical", False),
    ("vhs-neo-noir", "era-influence", "VHS Neo-Noir", "Grain, scan lines, 80s Malibu decay — classic pick", "VHS aesthetic, analog noise, faded chroma, retro neo-noir", "neo_noir", False),
    ("mkultra-fever", "psychedelic-surreal", "MK-Ultra Fever", "CIA psychedelia, conspiracy texture — Decoder", "MK-Ultra psychedelic paranoia, period lab mood, conspiracy noir", "psychedelic", True),
    ("slow-burn-dread", "cinematic-tone", "Slow-Burn Dread", "Long tension, atmospheric hold — classic pick", "slow-burn dread, extended atmospheric hold, creeping suspense", "raw", False),
]


def main() -> None:
    layers = [
        {"id": "visual", "label": "Visual Layer", "order": 1},
        {"id": "atmosphere", "label": "Atmosphere Layer", "order": 2},
        {"id": "genre", "label": "Genre & Approach Layer", "order": 3},
    ]
    buckets = [
        {
            "id": bid,
            "layer_id": layer,
            "grid_row": row,
            "grid_col": col,
            "label": label,
            "short_label": short,
            "description": desc,
            "prompt_modifier": modifier,
        }
        for bid, layer, row, col, label, short, desc, modifier in BUCKETS
    ]
    presets = []
    seen: set[str] = set()
    for bucket_id, items in PRESETS_BY_BUCKET.items():
        for pid, label, desc, fragment, style in items:
            if pid in seen:
                continue
            seen.add(pid)
            presets.append(
                {
                    "id": pid,
                    "bucket_id": bucket_id,
                    "label": label,
                    "description": desc,
                    "prompt_fragment": fragment,
                    "style_id": style,
                    "default_scope": "short",
                    "decoder_only": False,
                }
            )
    for pid, bucket_id, label, desc, fragment, style, decoder in LEGACY:
        if pid in seen:
            continue
        seen.add(pid)
        presets.append(
            {
                "id": pid,
                "bucket_id": bucket_id,
                "label": label,
                "description": desc,
                "prompt_fragment": fragment,
                "style_id": style,
                "default_scope": "short",
                "decoder_only": decoder,
            }
        )
    scopes = [
        {"id": "short", "label": "Short clip (~6–10s)", "description": "A punchy reimagined moment — great for X and Stories.", "enabled": True},
        {"id": "longer", "label": "Longer scene (~30–60s)", "description": "Reimagine a scene, then add time for a slower burn.", "enabled": True},
        {"id": "whole_film", "label": "Whole movie remix", "description": "Async full-film remix — coming soon.", "enabled": False},
    ]
    doc = {"version": "2", "layers": layers, "buckets": buckets, "scopes": scopes, "presets": presets}
    out = Path(__file__).resolve().parents[1] / "data" / "guided-remix-presets.json"
    out.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {len(presets)} presets -> {out}")


if __name__ == "__main__":
    main()