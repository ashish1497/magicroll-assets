"""Deterministic rights engine. Labels come from license metadata + source rules, never from the LLM.
assign_label(c, incident) -> (label, reason, credit_line). label in green|blue|yellow|rejected."""
import re
from urllib.parse import urlparse

GREEN, BLUE, YELLOW, REJECTED = "green", "blue", "yellow", "rejected"

BLOCK_DOMAINS = ["gettyimages", "shutterstock", "alamy", "istockphoto", "adobestock", "stock.adobe",
                 "dreamstime", "depositphotos", "123rf", "reuters", "apnews", "afp", "aninews", "ani",
                 "ptinews", "pti", "ndtv", "timesofindia", "indiatimes", "hindustantimes", "thehindu",
                 "indianexpress", "news18", "aajtak", "indiatoday", "republicworld", "zeenews", "abplive",
                 "tv9", "deccanherald", "newindianexpress", "thequint", "scroll", "firstpost"]
# Credit text: case-insensitive phrases + case-sensitive agency acronyms on word boundaries.
BLOCK_CREDIT_CI = ["©", "all rights reserved", "getty", "reuters", "shutterstock", "alamy"]
BLOCK_CREDIT_CS = re.compile(r"\b(PTI|ANI|AFP|AP Photo)\b")

GODL_URL = "https://data.gov.in/sites/default/files/Gazette_Notification_OGDL.pdf"
SOCIAL_PLATFORMS = {"instagram", "x", "twitter", "facebook", "threads"}
SOCIAL_DOMAINS = ["instagram.com", "x.com", "twitter.com", "facebook.com", "fb.com", "threads.net"]
GOV_SUFFIXES = (".gov.in", ".nic.in")
GOV_HOSTS = {"pib.gov.in", "gov.in", "nic.in"}

NEWS_CHANNEL_WORDS = ["tv9", "ndtv", "aaj tak", "aajtak", "abp", "zee", "republic", "india today", "times now",
                      "news18", "news 18", "suvarna", "public tv", "asianet", "news nation", "india tv",
                      "wion", "cnn", "bbc", "dd news", "tv 9", "news24", "news 24", "etv", "sakshi", "ntv",
                      "polimer", "puthiya thalaimurai", "thanthi", "manorama", "mathrubhumi", "24 news", "live"]

REJECT_FLAG_REASONS = {
    "predates_incident": "Caught: old image reused.",
    "seen_before": "Seen before: this image appeared earlier elsewhere or on an agency site.",
    "ai_suspected": "Suspected AI-generated or manipulated image.",
    "watermark": "Watermark visible (agency, stock or channel logo).",
    "low_relevance": "Not related to this story (relevance below 5/10).",
}


def host(url: str) -> str:
    try:
        return (urlparse(url or "").hostname or "").lower().removeprefix("www.")
    except Exception:
        return ""


def _domain_blocked(url: str) -> str:
    h = host(url)
    if not h:
        return ""
    labels = h.split(".")
    for b in BLOCK_DOMAINS:
        if "." in b:
            if b in h:
                return b
        elif b in labels:
            return b
    return ""


def _credit_blocked(text: str) -> str:
    t = text or ""
    for w in BLOCK_CREDIT_CI:
        if w in t.lower():
            return w
    m = BLOCK_CREDIT_CS.search(t)
    return m.group(1) if m else ""


def is_gov(url: str) -> bool:
    h = host(url)
    return bool(h) and (h in GOV_HOSTS or h.endswith(GOV_SUFFIXES))


def is_social(c) -> bool:
    return c.kind == "social_post" or (c.platform or "").lower() in SOCIAL_PLATFORMS or \
        any(host(c.landing_url).endswith(d) for d in SOCIAL_DOMAINS)


def normalize_license(code: str, raw: str = "", url: str = "") -> str:
    """-> cc0 | pdm | godl | by | by-sa | by-nc | by-nd | cc-by-3.0 | arr | unknown"""
    s = " ".join([code or "", raw or "", url or ""]).lower().replace("_", "-")
    if not s.strip():
        return "unknown"
    if "all rights reserved" in s or s.strip() in ("youtube", "arr"):
        return "arr"
    if "-nc" in s or " nc" in s or "noncommercial" in s or "non-commercial" in s:
        return "by-nc"
    if "-nd" in s or " nd" in s or "noderiv" in s:
        return "by-nd"
    if "youtube" in s and ("cc-by-3.0" in s or "creative commons" in s):
        return "cc-by-3.0"
    if "godl" in s or "government open data licen" in s:
        return "godl"
    if "cc0" in s or "zero" in s:
        return "cc0"
    if "pdm" in s or "public domain" in s or "publicdomain" in s or re.search(r"\bpd\b", s):
        return "pdm"
    if "by-sa" in s or "by sa" in s:
        return "by-sa"
    if re.search(r"\bby\b", s) or "cc-by" in s or "attribution" in s:
        return "by"
    return "unknown"


def _src_name(c) -> str:
    return c.platform or c.source or host(c.landing_url) or "source"


def _when(d: dict) -> str:
    return (d.get("at") or "")[:16].replace("T", " ")


def assign_label(c, incident=None):
    label, reason, credit = _assign(c, incident)
    dec = getattr(c, "permission", None) or {}
    status = dec.get("status")
    who = dec.get("editor") or "editor"
    if label == REJECTED:  # hard rejects (license, flags, blocklist) can never be overridden by an editor
        return label, reason, credit
    if status == "rejected":
        note = f" Note: {dec['note']}." if dec.get("note") else ""
        return REJECTED, f"Rejected by editor ({who}, {_when(dec)}).{note}", ""
    borderline = "borderline_relevance" in (c.flags or [])
    if status == "approved":
        if borderline and label in (GREEN, BLUE):
            return label, f"Editor confirmed relevance ({who}, {_when(dec)}). {reason}", credit
        if label == YELLOW:
            return YELLOW, f"Approved for limited news use by {who} ({_when(dec)}). {reason}", credit
    if borderline and label in (GREEN, BLUE):
        return YELLOW, f"Borderline relevance ({c.relevance:.0f}/10), editor check. License: {reason}", credit
    return label, reason, credit


def is_cleared(c) -> bool:
    """Cleared for use = 🟢/🔵, or 🟡 explicitly approved by an editor."""
    dec = getattr(c, "permission", None) or {}
    return c.label in (GREEN, BLUE) or (c.label == YELLOW and dec.get("status") == "approved")


def _assign(c, incident=None):
    """Returns (label, reason, credit_line). Pure function of candidate fields."""
    src = _src_name(c)
    owner = (c.owner or "").strip()

    # 1. hard rejects from verification flags
    for f in ["predates_incident", "seen_before", "ai_suspected", "watermark", "low_relevance"]:
        if f == "ai_suspected":  # caught-old-image first, then the specific quality/type reason
            from . import quality
            q = quality.reject_reason(c)
            if q:
                return REJECTED, q, ""
        if f in (c.flags or []):
            reason = REJECT_FLAG_REASONS[f]
            inc_date = getattr(incident, "incident_date", "") or "today"
            ev = [e for e in (getattr(c, "evidence", None) or []) if e.get("date")]
            first = min(ev, key=lambda e: e["date"]) if ev else {}
            sb = getattr(c, "seen_before", None) or {}
            if f == "predates_incident":
                if first:
                    reason += (f" Earliest evidence: {first['date']} ({first.get('detail') or first['check']}), "
                               f"the incident is {inc_date}.")
                elif c.taken_at or c.posted_at:
                    reason += f" Dated {(c.taken_at or c.posted_at)[:10]}, the incident is {inc_date}."
            if f == "seen_before" and sb.get("domain"):
                if sb.get("date"):
                    reason = (f"Caught: old image reused. Earliest evidence: {sb['date']} (exact match at "
                              f"{sb['domain']}), the incident is {inc_date}. Evidence: {sb.get('link', '')}")
                else:
                    reason = (f"Seen before: appeared earlier at {sb['domain']} ({sb.get('why', '')}). "
                              f"Evidence: {sb.get('link', '')}")
            if f == "ai_suspected" and c.label_reason:
                reason += f" ({c.label_reason})"
            return REJECTED, reason, ""

    # 1b. quality and type (resolution, logo/screenshot/..., clarity, duplicates)
    from . import quality
    q = quality.reject_reason(c)
    if q:
        return REJECTED, q, ""

    # 2. blocklist (domain of landing page / image, and credit text)
    for u in (c.landing_url, c.preview_url):
        b = _domain_blocked(u)
        if b and not is_gov(u):
            return REJECTED, f"Agency, stock or news-site source ({b}); not cleared for reuse.", ""
    b = _credit_blocked(" ".join([owner, c.license_raw or ""]))
    if b:
        return REJECTED, f"Credit shows a rights holder that does not allow reuse ('{b}').", ""

    # 3. social posts: needs review unless the editor recorded the owner's permission
    perm = getattr(c, "permission", None) or {}
    if is_social(c) and perm.get("status") == "declined":
        return REJECTED, (f"Owner declined permission (recorded by {perm.get('editor') or 'editor'}, "
                          f"{perm.get('at', '')[:16].replace('T', ' ')})."), ""
    if is_social(c) and perm.get("status") == "granted":
        from .permissions import permission_credit
        return BLUE, (f"Free with credit (permission on file: granted to {perm.get('editor') or 'editor'}, "
                      f"{perm.get('at', '')[:16].replace('T', ' ')})."), permission_credit(c, perm.get("credit_name", ""))
    if is_social(c):
        plat = (c.platform or host(c.landing_url) or "social").title()
        who = owner if owner and owner.lower() != "see post" and "see post" not in owner.lower() else "see post"
        reason = f"{plat} post: copyrighted by the poster, embed with credit only; editor must review."
        if who == "see post":
            reason += " Owner visible in post, editor must confirm."
        return YELLOW, reason, f"Via {plat}: {who} ({c.landing_url}). Embed only, do not download."

    lic = normalize_license(c.license_code, c.license_raw, c.license_url)

    # 4. NC / ND / ARR
    if lic == "by-nc":
        return REJECTED, "NonCommercial license (NC); newsrooms are commercial use.", ""
    if lic == "by-nd":
        return REJECTED, "NoDerivatives license (ND); video use needs crops and edits.", ""
    if lic == "arr":
        return REJECTED, "All rights reserved; no reuse license.", ""

    # 5. official government release, image hosted on the official domain
    if c.source == "exa_official" or is_gov(c.landing_url):
        if c.preview_url and is_gov(c.preview_url) and is_gov(c.landing_url):
            who = owner or host(c.landing_url)
            return GREEN, "Official government release; image hosted on the official domain.", \
                f"Photo: {who}, official release ({c.landing_url}), via {host(c.landing_url)}"
        return YELLOW, "Official page, but the image is not hosted on the official domain; link only, needs review.", \
            f"Via {host(c.landing_url)}: {owner or 'official release'} ({c.landing_url}). Link only."

    # 6. owner required from here on
    if not owner:
        return REJECTED, "No clear owner or creator; cannot credit.", ""

    if lic in ("cc0", "pdm"):
        lname = "CC0" if lic == "cc0" else "Public domain"
        return GREEN, f"{lname}: no rights reserved.", f"Photo: {owner}, {lname}, via {src}"

    if c.source == "youtube" and lic in ("cc-by-3.0", "by"):
        if any(w in owner.lower() for w in NEWS_CHANNEL_WORDS):
            return YELLOW, "News-channel upload, may contain third-party footage; needs review.", \
                f"Via YouTube: {owner} ({c.landing_url}). Embed only, do not download."
        return BLUE, "YouTube Creative Commons (CC BY 3.0); credit the channel.", \
            f"Video: {owner}, CC BY 3.0 (https://creativecommons.org/licenses/by/3.0/), via YouTube"

    if lic == "godl":
        lurl = c.license_url or GODL_URL
        return BLUE, "GODL-India (Government Open Data License): free to use with attribution.", \
            f"Photo: {owner}, GODL-India ({lurl}), via {src}"

    if lic in ("by", "by-sa"):
        name = (c.license_raw or ("CC " + lic.upper())).strip()
        lurl = c.license_url or f"https://creativecommons.org/licenses/{lic}/4.0/"
        return BLUE, f"{name}: free to use with credit to the creator.", \
            f"Photo: {owner}, {name} ({lurl}), via {src}"

    return REJECTED, f"Unknown or missing license ('{(c.license_raw or 'none')[:40]}').", ""


def apply(c, incident=None):
    """Mutates candidate with label/reason/credit and reject_reason."""
    label, reason, credit = assign_label(c, incident)
    c.label, c.label_reason, c.credit_line = label, reason, credit
    note = getattr(c, "vision_note", "") or ""
    if note and c.category == "incident":  # context visuals are archival by design  # supporting signal only: never the reason a visual is rejected
        caught = any(f in (c.flags or []) for f in ("predates_incident", "seen_before"))
        c.label_reason += f" {'Vision agrees' if caught else 'Vision note'}: may show an older or different event ({note})."
    c.reject_reason = c.label_reason if label == REJECTED else ""
    from . import score  # trust depends on the label (rights confidence), so recompute with every label
    score.apply(c)
    return c
