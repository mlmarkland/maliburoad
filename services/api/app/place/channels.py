from enum import Enum

from pydantic import BaseModel


class ChannelTier(str, Enum):
    TIER_0 = "tier_0"
    TIER_1 = "tier_1"
    TIER_2 = "tier_2"
    TIER_3 = "tier_3"


class ChannelKind(str, Enum):
    SOCIAL = "social"
    PRIVATE = "private"
    MANUAL = "manual"


class Channel(BaseModel):
    id: str
    name: str
    kind: ChannelKind
    tier: ChannelTier
    priority: int
    api_available: bool
    phase: int
    notes: str


SOCIAL_CHANNELS: list[Channel] = [
    Channel(id="x", name="X", kind=ChannelKind.SOCIAL, tier=ChannelTier.TIER_0, priority=1, api_available=True, phase=1, notes="Primary — foremost"),
    Channel(id="instagram", name="Instagram", kind=ChannelKind.SOCIAL, tier=ChannelTier.TIER_0, priority=2, api_available=True, phase=1, notes="Reels, Stories, Feed"),
    Channel(id="tiktok", name="TikTok", kind=ChannelKind.SOCIAL, tier=ChannelTier.TIER_1, priority=3, api_available=True, phase=2, notes="Short-form cult discovery"),
    Channel(id="youtube", name="YouTube", kind=ChannelKind.SOCIAL, tier=ChannelTier.TIER_0, priority=4, api_available=True, phase=1, notes="@Maliburoadmovie Shorts + Community"),
    Channel(id="substack", name="Substack", kind=ChannelKind.SOCIAL, tier=ChannelTier.TIER_1, priority=5, api_available=True, phase=2, notes="Director essays, decode content"),
    Channel(id="threads", name="Threads", kind=ChannelKind.SOCIAL, tier=ChannelTier.TIER_1, priority=6, api_available=True, phase=2, notes="Meta-linked"),
    Channel(id="facebook", name="Facebook Page", kind=ChannelKind.SOCIAL, tier=ChannelTier.TIER_1, priority=7, api_available=True, phase=2, notes="Page posts"),
    Channel(id="bluesky", name="Bluesky", kind=ChannelKind.SOCIAL, tier=ChannelTier.TIER_1, priority=8, api_available=True, phase=2, notes="AT Protocol"),
    Channel(id="linkedin", name="LinkedIn", kind=ChannelKind.SOCIAL, tier=ChannelTier.TIER_2, priority=9, api_available=True, phase=3, notes="Director brand"),
    Channel(id="reddit", name="Reddit", kind=ChannelKind.SOCIAL, tier=ChannelTier.TIER_2, priority=10, api_available=True, phase=3, notes="HITL strict — segment subs only"),
    Channel(id="pinterest", name="Pinterest", kind=ChannelKind.SOCIAL, tier=ChannelTier.TIER_2, priority=11, api_available=True, phase=3, notes="Noir stills"),
    Channel(id="discord", name="Discord", kind=ChannelKind.SOCIAL, tier=ChannelTier.TIER_1, priority=12, api_available=True, phase=2, notes="Webhook / bot"),
    Channel(id="mastodon", name="Mastodon", kind=ChannelKind.SOCIAL, tier=ChannelTier.TIER_2, priority=13, api_available=True, phase=3, notes="Fediverse"),
    Channel(id="snapchat", name="Snapchat", kind=ChannelKind.SOCIAL, tier=ChannelTier.TIER_3, priority=14, api_available=True, phase=4, notes="Marketing API"),
    Channel(id="vimeo", name="Vimeo", kind=ChannelKind.SOCIAL, tier=ChannelTier.TIER_2, priority=15, api_available=True, phase=3, notes="Trailer mirror"),
    Channel(id="letterboxd", name="Letterboxd", kind=ChannelKind.MANUAL, tier=ChannelTier.TIER_1, priority=16, api_available=False, phase=1, notes="Link gateway only"),
    Channel(id="imdb", name="IMDb", kind=ChannelKind.MANUAL, tier=ChannelTier.TIER_2, priority=17, api_available=False, phase=3, notes="Manual updates"),
    Channel(id="twitch", name="Twitch", kind=ChannelKind.SOCIAL, tier=ChannelTier.TIER_3, priority=18, api_available=True, phase=4, notes="Watch parties"),
    Channel(id="medium", name="Medium", kind=ChannelKind.SOCIAL, tier=ChannelTier.TIER_2, priority=19, api_available=True, phase=3, notes="Essay cross-post"),
    Channel(id="triller", name="Triller", kind=ChannelKind.SOCIAL, tier=ChannelTier.TIER_3, priority=20, api_available=False, phase=4, notes="Partner API TBD"),
    Channel(id="tumblr", name="Tumblr", kind=ChannelKind.SOCIAL, tier=ChannelTier.TIER_3, priority=21, api_available=True, phase=4, notes="Neo-noir community"),
    Channel(id="patreon", name="Patreon", kind=ChannelKind.SOCIAL, tier=ChannelTier.TIER_3, priority=22, api_available=True, phase=4, notes="Superfan content"),
    Channel(id="xchat", name="XChat / X DMs", kind=ChannelKind.PRIVATE, tier=ChannelTier.TIER_3, priority=23, api_available=True, phase=4, notes="1:1 advocates"),
]

PRIVATE_CHANNELS: list[Channel] = [
    Channel(id="email", name="Email", kind=ChannelKind.PRIVATE, tier=ChannelTier.TIER_0, priority=1, api_available=True, phase=1, notes="Amazon SES"),
    Channel(id="sms", name="SMS", kind=ChannelKind.PRIVATE, tier=ChannelTier.TIER_1, priority=2, api_available=True, phase=2, notes="Pinpoint / SNS — opt-in"),
    Channel(id="telegram", name="Telegram", kind=ChannelKind.PRIVATE, tier=ChannelTier.TIER_0, priority=3, api_available=True, phase=1, notes="Bot API channel"),
    Channel(id="signal", name="Signal", kind=ChannelKind.MANUAL, tier=ChannelTier.TIER_1, priority=4, api_available=False, phase=1, notes="No API — copy/export"),
    Channel(id="whatsapp", name="WhatsApp", kind=ChannelKind.PRIVATE, tier=ChannelTier.TIER_1, priority=5, api_available=True, phase=2, notes="Cloud API Business"),
    Channel(id="imessage", name="iMessage", kind=ChannelKind.MANUAL, tier=ChannelTier.TIER_3, priority=6, api_available=False, phase=0, notes="Copy-to-clipboard only"),
]


def all_channels() -> list[Channel]:
    return SOCIAL_CHANNELS + PRIVATE_CHANNELS