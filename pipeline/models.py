"""Data models (BUILD_SPEC 5.1)."""
from dataclasses import asdict, dataclass, field
from typing import Optional


@dataclass
class Location:
    place: str = ""
    area: str = ""
    city: str = ""
    state: str = ""


@dataclass
class Incident:
    event_type: str = ""
    summary_en: str = ""
    language: str = "English"
    location: Location = field(default_factory=Location)
    incident_date: str = ""  # YYYY-MM-DD IST
    time_of_day: str = ""
    people: list = field(default_factory=list)
    places: list = field(default_factory=list)
    objects: list = field(default_factory=list)
    script_lines: list = field(default_factory=list)
    queries_context: list = field(default_factory=list)
    queries_incident: list = field(default_factory=list)
    hashtags: list = field(default_factory=list)
    is_news_incident: bool = True  # False → the run stops before any search (no visuals for non-news)

    @classmethod
    def from_dict(cls, d: dict) -> "Incident":
        d = dict(d or {})
        loc = d.pop("location", {}) or {}
        known = {k: v for k, v in d.items() if k in cls.__dataclass_fields__}
        return cls(location=Location(**{k: loc.get(k, "") for k in Location.__dataclass_fields__}), **known)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Candidate:
    id: str
    kind: str  # image | video | social_post | page
    category: str  # incident | context
    source: str  # commons | openverse | youtube | exa | instagram
    platform: str = ""
    title: str = ""
    preview_url: Optional[str] = None  # None for social
    landing_url: str = ""
    embed_html: Optional[str] = None
    owner: str = ""
    owner_url: str = ""
    license_raw: str = ""
    license_code: str = ""
    license_url: str = ""
    taken_at: Optional[str] = None
    posted_at: Optional[str] = None
    description: str = ""
    script_line_idx: Optional[int] = None
    relevance: Optional[float] = None
    flags: list = field(default_factory=list)
    label: str = ""  # green | blue | yellow | rejected
    label_reason: str = ""
    credit_line: str = ""
    trust_score: Optional[int] = None
    trust_note: str = ""  # one-line explanation of the trust score
    seen_before: dict = field(default_factory=dict)  # reverse-image evidence {domain, link, why}
    checks: list = field(default_factory=list)  # backdate/reuse checks that ran: metadata | lens | vision
    evidence: list = field(default_factory=list)  # dated evidence [{check, date, detail, link}]
    vision_note: str = ""  # vision hint "may be an older or different event" (reason only, never rejects)
    width: Optional[int] = None  # real pixel size of the best available version (original / maxres still)
    height: Optional[int] = None
    image_type: str = ""  # vision: photo | video_still | map | illustration | logo_or_icon | screenshot | ...
    clarity: Optional[float] = None  # vision 0-10
    crop_9x16_ok: Optional[bool] = None  # main subject survives a vertical 9:16 crop
    phash: str = ""  # perceptual hash of the in-memory thumbnail (hex)
    duplicate_of: str = ""  # title of the kept copy when this is a near-duplicate
    reject_reason: str = ""
    permission: dict = field(default_factory=dict)  # UGC permission record (social posts)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class RunResult:
    incident: Incident
    final: list = field(default_factory=list)
    rejected: list = field(default_factory=list)
    coverage: dict = field(default_factory=dict)
    trace: list = field(default_factory=list)  # {step, ms, count, note}
    started_at: str = ""
    duration_s: float = 0.0
    story_check: dict = field(default_factory=dict)  # news confirmation, links only
