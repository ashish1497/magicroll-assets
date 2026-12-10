"""
ui_theme.py: newsroom "traffic light + blue" design system for the MagicRoll Internet Assets agent.

Drop into pipeline/ (or app root) and call apply_editorial_theme() once at the top of app.py.
All card text comes from the open web, so EVERY value is HTML-escaped and every URL is
checked to be http(s) before it goes into the markup.
"""
from __future__ import annotations

import html
from urllib.parse import urlparse

import streamlit as st

# ── Design tokens ──────────────────────────────────────────────────────────────
SLATE = {
    "50": "#F8FAFC", "100": "#F1F5F9", "200": "#E2E8F0", "300": "#CBD5E1",
    "400": "#94A3B8", "500": "#64748B", "600": "#475569", "700": "#334155", "900": "#0F172A",
}

# Internal label codes come from pipeline/rights.py: green | blue | yellow | rejected
VERDICTS = {
    "green":    {"text": "Free to use",       "icon": "🟢", "bg": "#DCFCE7", "fg": "#166534", "bd": "#BBF7D0"},
    "blue":     {"text": "Free with credit",  "icon": "🔵", "bg": "#DBEAFE", "fg": "#1E40AF", "bd": "#BFDBFE"},
    "yellow":   {"text": "Needs review",      "icon": "🟡", "bg": "#FEF9C3", "fg": "#854D0E", "bd": "#FEF08A"},
    "rejected": {"text": "Rejected",          "icon": "❌", "bg": "#FEE2E2", "fg": "#991B1B", "bd": "#FECACA"},
    "caught":   {"text": "Caught: old image", "icon": "❌", "bg": "#FEE2E2", "fg": "#991B1B", "bd": "#FCA5A5"},
}


# ── Safety helpers ─────────────────────────────────────────────────────────────
def esc(value) -> str:
    """Escape any web-sourced text before it goes into HTML."""
    return html.escape("" if value is None else str(value), quote=True)


def safe_url(url) -> str:
    """Return the URL only if it is http(s); otherwise an empty string."""
    if not url:
        return ""
    try:
        p = urlparse(str(url))
    except ValueError:
        return ""
    return esc(url) if p.scheme in ("http", "https") and p.netloc else ""


# ── Global theme ───────────────────────────────────────────────────────────────
def apply_editorial_theme() -> None:
    """Inject the newsroom theme. Uses stable data-testid selectors only
    (never .st-emotion-cache-* classes, which change between Streamlit releases)."""
    st.markdown(
        f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap');

.stApp {{ background:{SLATE['50']}; color:{SLATE['900']};
         font-family:'Inter',-apple-system,'Segoe UI',sans-serif; }}
h1,h2,h3 {{ font-family:'Inter',-apple-system,sans-serif !important; font-weight:600 !important;
            color:{SLATE['900']} !important; letter-spacing:-0.01em; }}

/* Metric tiles */
div[data-testid="stMetric"] {{ background:#fff; border:1px solid {SLATE['200']}; border-radius:8px;
                               padding:10px 14px; }}
div[data-testid="stMetricLabel"] p {{ font-size:12px !important; font-weight:500 !important;
                                      color:{SLATE['500']} !important; }}
div[data-testid="stMetricValue"] {{ font-size:24px !important; font-weight:600 !important;
                                    color:{SLATE['900']} !important; }}

/* Expanders */
div[data-testid="stExpander"] details {{ background:#fff; border:1px solid {SLATE['200']};
                                         border-radius:8px; }}

/* Tabs */
.stTabs [data-baseweb="tab-list"] {{ gap:4px; border-bottom:1px solid {SLATE['200']}; }}
.stTabs [data-baseweb="tab"] {{ height:40px; padding:0 14px; color:{SLATE['500']};
                                font-weight:500; font-size:14px; border-radius:6px 6px 0 0; }}
.stTabs [aria-selected="true"] {{ color:#1D4ED8 !important; background:#EFF6FF !important; }}

/* Script box */
.stTextArea textarea {{ background:#fff; border:1px solid {SLATE['300']} !important; border-radius:8px !important;
                        font-size:15px; line-height:1.6; padding:12px; }}
.stTextArea textarea:focus {{ border-color:#2563EB !important; box-shadow:0 0 0 3px #DBEAFE !important; }}

/* Buttons: neutral by default, one dark primary per view */
.stButton button, .stDownloadButton button {{ background:#fff !important; color:{SLATE['900']} !important;
    border:1px solid {SLATE['300']} !important; border-radius:6px !important; font-weight:500 !important;
    font-size:13px !important; }}
.stButton button:hover, .stDownloadButton button:hover {{ background:{SLATE['50']} !important;
    border-color:{SLATE['400']} !important; }}
.stButton button[kind="primary"] {{ background:{SLATE['900']} !important; color:#fff !important; border:none !important; }}
.stButton button[kind="primary"]:hover {{ background:#1E293B !important; }}

/* Code / credit lines */
code {{ font-family:'JetBrains Mono',ui-monospace,monospace !important; font-size:12px !important; }}

/* Our components */
.mr-pill {{ display:inline-flex; align-items:center; gap:4px; padding:2px 8px; border-radius:4px;
           font-size:12px; font-weight:600; border:1px solid; white-space:nowrap; }}
.mr-badge {{ display:inline-block; padding:1px 6px; border-radius:4px; font-size:11px; font-weight:600;
            background:#EEF2FF; color:#3730A3; margin-left:6px; }}
.mr-card {{ background:#fff; border:1px solid {SLATE['200']}; border-radius:10px; overflow:hidden; margin-bottom:6px; }}
.mr-card.is-rejected {{ opacity:.92; }}
.mr-card.is-rejected .mr-thumb {{ filter:grayscale(.6); }}
.mr-head {{ display:flex; justify-content:space-between; align-items:center; gap:8px;
           padding:8px 12px; background:{SLATE['50']}; border-bottom:1px solid {SLATE['100']}; }}
.mr-trust {{ font-family:'JetBrains Mono',monospace; font-size:11px; font-weight:500; color:{SLATE['600']}; }}
.mr-body {{ display:flex; gap:12px; padding:12px; }}
.mr-thumb {{ flex:0 0 128px; height:88px; border-radius:6px; border:1px solid {SLATE['200']};
            background:{SLATE['100']}; overflow:hidden; display:flex; align-items:center; justify-content:center;
            color:{SLATE['500']}; font-size:11px; text-align:center; }}
.mr-thumb img {{ width:100%; height:100%; object-fit:cover; }}
.mr-meta {{ flex:1; min-width:0; }}
.mr-title {{ font-weight:600; font-size:14px; color:{SLATE['900']}; margin-bottom:6px;
            overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }}
.mr-grid {{ display:grid; grid-template-columns:auto 1fr; gap:2px 10px; font-size:12px; line-height:1.5; }}
.mr-k {{ color:{SLATE['500']}; }}
.mr-v {{ color:{SLATE['700']}; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }}
.mr-v a {{ color:#1D4ED8; text-decoration:none; }}
.mr-foot {{ padding:8px 12px 10px; border-top:1px solid {SLATE['100']}; font-size:12px; color:{SLATE['600']}; }}
.mr-reason {{ margin-bottom:4px; }}
.mr-line {{ font-style:italic; color:{SLATE['600']}; }}
.mr-strip {{ border-left:3px solid; padding:6px 10px; border-radius:0; background:#fff; margin:6px 0; font-size:13px; }}
</style>
""",
        unsafe_allow_html=True,
    )


# ── Components ─────────────────────────────────────────────────────────────────
def verdict_pill(label: str, text: str | None = None) -> str:
    v = VERDICTS.get(label, VERDICTS["yellow"])
    return (f'<span class="mr-pill" style="background:{v["bg"]};color:{v["fg"]};border-color:{v["bd"]}">'
            f'{v["icon"]} {esc(text or v["text"])}</span>')


def render_visual_card(item: dict) -> None:
    """Render one visual card, then let the caller add Streamlit widgets below it
    (st.code(credit_line) for one-click copy, Approve/Request-permission buttons).

    Expected keys (map from Candidate in app.py):
      label (green|blue|yellow|rejected|caught), title, description, owner, owner_url,
      time_tag, source_name, landing_url, preview_url, is_social (bool), platform,
      line_no, line_text, label_reason, trust_score, trust_note, is_new (bool)
    """
    label = item.get("label", "yellow")
    is_rejected = label in ("rejected", "caught")

    # Social posts: NEVER render their media. Show a link card instead (brief: link with credit only).
    if item.get("is_social"):
        platform = esc(item.get("platform") or "Social post")
        link = safe_url(item.get("landing_url"))
        thumb = (f'<div class="mr-thumb">{platform}<br>embed only<br>'
                 + (f'<a href="{link}" target="_blank" rel="noopener">open post ↗</a>' if link else "")
                 + "</div>")
    else:
        img = safe_url(item.get("preview_url"))
        thumb = (f'<div class="mr-thumb"><img src="{img}" alt="{esc(item.get("description") or item.get("title"))}" '
                 f'loading="lazy"></div>') if img else '<div class="mr-thumb">No preview</div>'

    owner = esc(item.get("owner") or "Unknown owner")
    owner_link = safe_url(item.get("owner_url"))
    owner_html = f'<a href="{owner_link}" target="_blank" rel="noopener">{owner}</a>' if owner_link else owner
    src_link = safe_url(item.get("landing_url"))
    src_name = esc(item.get("source_name") or "Source")
    src_html = f'<a href="{src_link}" target="_blank" rel="noopener">{src_name} ↗</a>' if src_link else src_name

    trust = item.get("trust_score")
    trust_html = (f'<span class="mr-trust" title="{esc(item.get("trust_note"))}">Trust {int(trust)}/100</span>'
                  if trust is not None else "")
    new_badge = '<span class="mr-badge">New</span>' if item.get("is_new") else ""

    line_html = ""
    if item.get("line_no"):
        line_html = (f'<div class="mr-line">Supports line {esc(item.get("line_no"))}: '
                     f'"{esc(item.get("line_text"))}"</div>')

    quality = item.get("quality_line") or ""
    quality_html = (f'<div class="mr-k">Quality</div><div class="mr-v">{esc(quality)}</div>' if quality else "")

    st.markdown(
        f"""
<div class="mr-card{' is-rejected' if is_rejected else ''}">
  <div class="mr-head"><span>{verdict_pill(label)}{new_badge}</span>{trust_html}</div>
  <div class="mr-body">
    {thumb}
    <div class="mr-meta">
      <div class="mr-title" title="{esc(item.get('title'))}">{esc(item.get('description') or item.get('title'))}</div>
      <div class="mr-grid">
        <div class="mr-k">Owner</div><div class="mr-v">{owner_html}</div>
        <div class="mr-k">Posted</div><div class="mr-v">{esc(item.get('time_tag'))}</div>
        <div class="mr-k">Source</div><div class="mr-v">{src_html}</div>
        {quality_html}
      </div>
    </div>
  </div>
  <div class="mr-foot">
    <div class="mr-reason"><b>Why:</b> {esc(item.get('label_reason'))}</div>
    {line_html}
  </div>
</div>
""",
        unsafe_allow_html=True,
    )


def coverage_strip(status: str, message: str) -> None:
    """One-line coverage banner under the metric tiles. status: full | partial | none"""
    color = {"full": "#16A34A", "partial": "#CA8A04", "none": "#DC2626"}.get(status, "#CA8A04")
    label = {"full": "Coverage full", "partial": "Coverage partial", "none": "No safe visuals yet"}.get(status, "Coverage")
    st.markdown(f'<div class="mr-strip" style="border-color:{color}"><b>{esc(label)}.</b> {esc(message)}</div>',
                unsafe_allow_html=True)
