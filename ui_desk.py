"""
ui_desk.py: "live newsroom desk" layer on top of ui_theme.py.

Animated, display-only parts (top bar, empty state, stepper, counters, card gallery) are small HTML documents
rendered with st.components.v1.html and animated with GSAP from cdnjs. Every action stays a Streamlit widget.

Safety: every web-sourced value goes through ui_theme.esc() / safe_url() on the server side; the JavaScript
only animates elements that are already in the page (no data is passed into script strings except numbers).
If GSAP cannot load (offline projector) or the viewer prefers reduced motion, everything is simply shown.
"""
from __future__ import annotations

import math

import streamlit as st
import streamlit.components.v1 as components

from ui_theme import SLATE, VERDICTS, esc, safe_url

GSAP = "https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.5/gsap.min.js"
FONTS = ("https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700"
         "&family=JetBrains+Mono:wght@400;500&family=Newsreader:opsz,wght@6..72,500;6..72,600&display=swap")
INK, PAPER, RULE, MUTED = SLATE["900"], "#FBFAF7", SLATE["200"], SLATE["500"]
LIVE_RED = "#B91C1C"

STAGES = [("Understand", "Reading the script"), ("Search", "6 sources"), ("Verify", "Dates, Lens, vision"),
          ("Rights", "Licence rules"), ("Ready", "Wire is up")]


def stage_of(step: str) -> int:
    """Pipeline trace step name -> stepper stage index (0..4)."""
    s = (step or "").lower()
    if s.startswith(("extract", "news gate", "input")):
        return 0
    if s.startswith(("source:", "pre-filter", "trap fixture", "inject")):
        return 1
    if s.startswith(("backdate", "vision", "quality", "seen-before", "story check")):
        return 2
    if s.startswith("rights"):
        return 3
    return 4 if s.startswith(("script-line", "total")) else -1


# ── page-level CSS (fonts, desk/wire columns, projector contrast) ──────────────
def apply_desk_theme() -> None:
    st.markdown(
        """
<style>
@import url('__FONTS__');
.stApp { background:__PAPER__; }
.block-container { padding-top:0.6rem !important; max-width:1680px; }
h1, h2, h3, .mr-serif { font-family:'Newsreader','Source Serif 4',Georgia,serif !important; font-weight:600 !important;
  letter-spacing:-0.01em; }
html, body, .stApp, p, li, label, .stMarkdown { font-family:'Inter',-apple-system,'Segoe UI',sans-serif; }
code, pre, .mr-mono { font-family:'JetBrains Mono',ui-monospace,monospace !important; }
p, li, .stMarkdown p { font-size:15px; }
.mr-desk-h { font-family:'Inter',sans-serif; font-size:11px; font-weight:700; letter-spacing:.14em;
  text-transform:uppercase; color:__MUTED__; border-bottom:2px solid __INK__; padding-bottom:4px; margin:4px 0 10px; }
.mr-incident { background:#fff; border:1px solid __RULE__; border-left:4px solid __INK__; padding:12px 16px;
  margin:8px 0 6px; }
.mr-incident .kicker { font-size:11px; font-weight:700; letter-spacing:.12em; text-transform:uppercase; color:__RED__; }
.mr-incident .hed { font-family:'Newsreader',Georgia,serif; font-size:26px; font-weight:600; line-height:1.2;
  color:__INK__; margin:2px 0 4px; }
.mr-incident .dek { font-size:15px; color:__S700__; }
.mr-incident .meta { font-size:13px; color:__MUTED__; margin-top:6px; }
.mr-incident .miss { font-size:13px; color:#92400E; margin-top:4px; }
div[data-testid="stButtonGroup"] button { font-size:13px !important; }
div[data-testid="stButtonGroup"] [role="radiogroup"] { flex-wrap:wrap !important; overflow:visible !important; row-gap:6px; }
iframe { border:0 !important; }
.mr-voice { background:#fff; border:2px solid #B91C1C; border-radius:6px; padding:10px 12px 4px; margin-bottom:10px; }
.mr-voice-h { font-weight:700; font-size:15px; color:__INK__; } .mr-voice-h span { color:#B91C1C; }
.mr-voice-s { font-size:12.5px; color:__MUTED__; margin:2px 0 6px; }
div[data-testid="stAudioInput"] { border:1px solid #FCA5A5; border-radius:8px; background:#FEF2F2; }
div[data-testid="stAudioInput"] button { transform:scale(1.25); }
</style>
""".replace("__FONTS__", FONTS).replace("__PAPER__", PAPER).replace("__INK__", INK).replace("__RULE__", RULE)
        .replace("__MUTED__", MUTED).replace("__RED__", LIVE_RED).replace("__S700__", SLATE["700"]),
        unsafe_allow_html=True,
    )


def desk_heading(text: str) -> None:
    st.markdown(f'<div class="mr-desk-h">{esc(text)}</div>', unsafe_allow_html=True)


# ── shared iframe shell ────────────────────────────────────────────────────────
_BASE_CSS = """
*{box-sizing:border-box} html,body{margin:0;padding:0;background:transparent;color:__INK__;
font-family:'Inter',-apple-system,'Segoe UI',sans-serif;-webkit-font-smoothing:antialiased}
.serif{font-family:'Newsreader','Source Serif 4',Georgia,serif}.mono{font-family:'JetBrains Mono',ui-monospace,monospace}
a{color:#1D4ED8;text-decoration:none} a:hover{text-decoration:underline}
"""

_MOTION_JS = """
<script>
window.MR_MOTION = !(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
window.mrFit = function(){ try { var f = window.frameElement, h = document.documentElement.scrollHeight + 4;
  /* grow only: an iframe inside a hidden tab measures 0 and must keep its server-side height */
  if (f && h > 24 && h > f.clientHeight) { f.style.height = h + 'px'; } } catch (e) {} };
window.mrGo = function(fn){ var run = function(){ if (window.gsap && window.MR_MOTION) { try { fn(window.gsap); }
  catch (e) {} } window.mrFit(); }; if (document.readyState !== 'loading') run();
  else document.addEventListener('DOMContentLoaded', run); };
window.addEventListener('load', window.mrFit);
</script>
"""


def _doc(css: str, body: str, js: str = "") -> str:
    return (f'<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="{FONTS}">'
            f'<style>{(_BASE_CSS + css).replace("__INK__", INK)}</style>{_MOTION_JS}'
            f'<script src="{GSAP}"></script></head><body>{body}<script>{js}</script></body></html>')


# ── top bar ────────────────────────────────────────────────────────────────────
def top_bar(model_note: str, quota_used: int, quota_cap: int = 30, protected: bool = False) -> None:
    q_col = "#B45309" if protected else SLATE["600"]
    css = """
.bar{display:flex;flex-wrap:wrap;align-items:center;gap:8px 18px;padding:10px 16px;background:__INK__;color:#fff;border-radius:4px}
.brand{font-family:'Newsreader',Georgia,serif;font-size:22px;font-weight:600;letter-spacing:-.01em;white-space:nowrap}
.brand b{color:#FCA5A5;font-weight:600}
.live{display:flex;align-items:center;gap:7px;font-size:12px;font-weight:700;letter-spacing:.14em}
.dot{width:10px;height:10px;border-radius:50%;background:#EF4444;box-shadow:0 0 0 0 rgba(239,68,68,.7)}
.motion .dot{animation:pulse 1.6s ease-out infinite}
@keyframes pulse{0%{box-shadow:0 0 0 0 rgba(239,68,68,.7)}70%{box-shadow:0 0 0 9px rgba(239,68,68,0)}
100%{box-shadow:0 0 0 0 rgba(239,68,68,0)}}
.clock{font-family:'JetBrains Mono',monospace;font-size:15px;color:#E2E8F0;white-space:nowrap}
@media (max-width:640px){.brand{font-size:18px}.sp{display:none}}
.sp{flex:1}
.chip{font-size:12px;font-weight:600;padding:4px 9px;border-radius:3px;background:rgba(255,255,255,.1);
color:#F1F5F9;white-space:nowrap}
.chip.q{background:#fff;color:__QCOL__}
"""
    body = f"""
<div class="bar" id="bar">
  <div class="brand">MagicRoll <b>·</b> Assets desk</div>
  <div class="live"><span class="dot"></span>LIVE</div>
  <div class="clock" id="clk">--:--:-- IST</div>
  <div class="sp"></div>
  <span class="chip">{esc(model_note)}</span>
  <span class="chip q">Instagram {int(quota_used)}/{int(quota_cap)}{' · cached only' if protected else ''}</span>
</div>"""
    js = """
if (window.MR_MOTION) document.body.classList.add('motion');
var fmt = new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Kolkata',hour:'2-digit',minute:'2-digit',second:'2-digit',
  weekday:'short',day:'2-digit',month:'short',hour12:false});
function tick(){ document.getElementById('clk').textContent = fmt.format(new Date()).replace(',', '') + ' IST'; }
tick(); setInterval(tick, 1000);
mrGo(function(g){ g.from('#bar > *', {y:-8, opacity:0, duration:.5, stagger:.06, ease:'power2.out'}); });
"""
    components.html(_doc(css.replace("__QCOL__", q_col), body, js), height=62)  # mrFit grows it when the bar wraps


# ── empty state ────────────────────────────────────────────────────────────────
def empty_state(news: list[dict]) -> None:
    """news: today's live headlines [{title, outlet, url, published_at}] (links only, never visuals)."""
    def _item(n):
        url, t = safe_url(n.get("url")), (n.get("published_at") or "")[11:16]
        head = esc(n.get("title"))
        head = f'<a href="{url}" target="_blank" rel="noopener">{head}</a>' if url else head
        return (f'<span class="it"><b>●</b><span class="mono tm">{esc(t)}</span>'
                f'<span class="src">{esc(n.get("outlet"))}</span> {head}</span>')
    items = "".join(_item(n) for n in news if n.get("title")) or \
        '<span class="it">Live feed unavailable right now. Paste or speak a script to begin.</span>'
    css = """
.wrap{padding:34px 8px 10px}
.kick{font-size:12px;font-weight:700;letter-spacing:.16em;text-transform:uppercase;color:#B91C1C}
h1{font-family:'Newsreader',Georgia,serif;font-weight:600;font-size:54px;line-height:1.04;margin:8px 0 12px;
letter-spacing:-.02em} h1 span{display:inline-block}
.dek{font-size:17px;color:#475569;max-width:640px;line-height:1.5}
.tick{margin-top:28px;border-top:2px solid __INK__;border-bottom:1px solid #E2E8F0;overflow:hidden;white-space:nowrap;
padding:9px 0;background:#fff}
.track{display:inline-block}
.motion .track{animation:crawl 70s linear infinite}
@keyframes crawl{from{transform:translateX(0)}to{transform:translateX(-50%)}}
.it{font-size:14px;margin-right:46px;color:#334155} .it b{color:#B91C1C;font-size:10px;vertical-align:2px;margin-right:6px}
.it a{color:#0F172A}.it .tm{color:#B91C1C;font-size:12px;margin-right:8px}
.it .src{font-size:11px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:#64748B;margin-right:6px}
.vp{overflow:hidden;white-space:nowrap}
.tick:hover .track{animation-play-state:paused}
.lbl{display:inline-block;font-size:11px;font-weight:700;letter-spacing:.12em;background:#B91C1C;color:#fff;
padding:3px 8px;margin-right:12px;position:relative;z-index:2}
.ld{display:inline-block;width:7px;height:7px;border-radius:50%;background:#fff;margin-right:6px;vertical-align:1px}
.motion .ld{animation:blink 1.4s ease-in-out infinite}@keyframes blink{50%{opacity:.25}}
"""
    words = "Breaking news. Real visuals. Zero strikes.".split()
    head = " ".join(f"<span>{esc(w)}</span>" for w in words)
    body = f"""
<div class="wrap">
  <div class="kick">The wire is quiet</div>
  <h1 id="h">{head}</h1>
  <div class="dek">Paste or speak today's script on the desk, or pick a story breaking right now. The agent finds visuals from six sources, checks every
  date and image, and labels the rights with rules, not guesses.</div>
  <div class="tick"><span class="lbl"><span class="ld"></span>LIVE · TODAY'S NEWS</span><div class="track">{items}{items}</div></div>
</div>"""
    js = """
if (window.MR_MOTION) document.body.classList.add('motion');
mrGo(function(g){ g.from('#h span', {y:28, opacity:0, duration:.7, stagger:.09, ease:'power3.out'});
  g.from('.dek, .tick', {opacity:0, y:10, duration:.6, delay:.55, stagger:.12}); });
"""
    components.html(_doc(css, body, js), height=360)


# ── stepper ────────────────────────────────────────────────────────────────────
def stepper(active: int, notes: dict, sources_done: int = 0, sources_total: int = 6) -> str:
    """HTML for the run stepper. active = index of the stage now running (5 = all done)."""
    cells = []
    for i, (name, sub) in enumerate(STAGES):
        state = "done" if i < active else ("now" if i == active else "todo")
        if i == 1:
            sub = f"{min(sources_done, sources_total)}/{sources_total} sources" if active >= 1 else f"{sources_total} sources"
        note = notes.get(i, "")
        cells.append(f'<div class="st {state}" data-i="{i}"><div class="n">{"✓" if state == "done" else i + 1}</div>'
                     f'<div class="t">{esc(name)}</div><div class="s">{esc(sub)}</div>'
                     f'<div class="nt mono">{esc(note)}</div></div>')
    css = """
.row{display:flex;gap:0;align-items:stretch;padding:6px 0 4px}
.st{flex:1 1 0;min-width:0;position:relative;padding:12px 12px 10px;border-top:3px solid #E2E8F0;background:#fff;margin-right:6px}
.st .n{width:26px;height:26px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:13px;
font-weight:700;background:#F1F5F9;color:#64748B;margin-bottom:8px}
.st .t{font-family:'Newsreader',Georgia,serif;font-size:20px;font-weight:600}
.st .s{font-size:13px;color:#64748B;margin-top:2px}
.st .nt{font-size:11px;color:#475569;margin-top:6px;min-height:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.st.done{border-top-color:#16A34A}.st.done .n{background:#16A34A;color:#fff}
.st.now{border-top-color:#B91C1C}.st.now .n{background:#B91C1C;color:#fff}
.st.todo .t{color:#94A3B8}
.bar{height:3px;background:#E2E8F0;margin-top:8px;overflow:hidden}.bar i{display:block;height:100%;background:#B91C1C;
width:__PCT__%;transition:width .6s ease}
"""
    pct = int(100 * min(active, 5) / 5)
    body = f'<div class="row">{"".join(cells)}</div><div class="bar"><i></i></div>'
    js = """
mrGo(function(g){ var now = document.querySelector('.st.now');
  if (now) { g.fromTo(now, {backgroundColor:'#FEF2F2'}, {backgroundColor:'#ffffff', duration:1.1, repeat:-1,
    yoyo:true, ease:'sine.inOut'}); g.from(now.querySelector('.n'), {scale:.4, duration:.45, ease:'back.out(2)'}); }
  g.from('.st.done .n', {scale:.85, duration:.3}); });
"""
    return _doc(css.replace("__PCT__", str(pct)), body, js)


def render_stepper(slot, active: int, notes: dict, sources_done: int = 0, sources_total: int = 6) -> None:
    with slot.container():
        components.html(stepper(active, notes, sources_done, sources_total), height=150)


# ── results header: tiles (count up), coverage strip, story ticker ─────────────
def results_header(tiles: list[tuple[str, int | str, str]], coverage: tuple[str, str], story: dict,
                   animate: bool) -> None:
    """tiles: (label, value, colour). coverage: (status full|partial|none, message). story: run story_check."""
    tile_html = "".join(
        f'<div class="tile" style="border-top-color:{c}"><div class="v mono" data-to="{v if isinstance(v, int) else ""}">'
        f'{esc(v)}</div><div class="l">{esc(lbl)}</div></div>' for lbl, v, c in tiles)
    status, msg = coverage
    ccol = {"full": "#16A34A", "partial": "#CA8A04", "none": "#DC2626"}.get(status, "#CA8A04")
    clbl = {"full": "Coverage full", "partial": "Coverage partial", "none": "No safe visuals yet"}.get(status, "Coverage")
    if story.get("confirmed"):
        heads = "".join(f'<a class="it" href="{safe_url(l.get("url"))}" target="_blank" rel="noopener">'
                        f'<b>{esc(l.get("outlet"))}</b> {esc(l.get("title"))}</a>' for l in story.get("links", []))
        strip = (f'<div class="news ok"><span class="lbl">✓ {esc(story.get("headline"))}</span>'
                 f'<div class="vp"><div class="track">{heads}{heads}</div></div></div>')
    elif story:
        strip = (f'<div class="news warn"><span class="lbl">UNCONFIRMED</span><span class="msg">'
                 f'{esc(story.get("headline") or "Not yet confirmed by news outlets. Verify before publishing.")}'
                 f'</span></div>')
    else:
        strip = ""
    css = """
.tiles{display:grid;grid-template-columns:repeat(__N__,1fr);gap:8px}
.tile{background:#fff;border:1px solid #E2E8F0;border-top:4px solid #0F172A;padding:10px 14px}
.tile .v{font-size:34px;font-weight:500;line-height:1.1}.tile .l{font-size:13px;color:#64748B;margin-top:2px}
.cov{margin-top:8px;background:#fff;border-left:4px solid __CCOL__;padding:8px 12px;font-size:14px;color:#334155}
.news{margin-top:8px;display:flex;align-items:center;gap:12px;background:#fff;border:1px solid #E2E8F0;
padding:7px 10px;overflow:hidden}
.news .lbl{flex:0 0 auto;font-size:12px;font-weight:700;letter-spacing:.06em;padding:3px 8px;color:#fff}
.news.ok .lbl{background:#166534}.news.warn .lbl{background:#B45309}
.news .msg{font-size:14px;color:#92400E;font-weight:600}
.vp{flex:1;overflow:hidden;white-space:nowrap}.track{display:inline-block}
.motion .track{animation:crawl 45s linear infinite}
@keyframes crawl{from{transform:translateX(0)}to{transform:translateX(-50%)}}
.it{font-size:14px;margin-right:40px;color:#334155}.it b{color:#0F172A;margin-right:6px}
"""
    body = (f'<div class="tiles">{tile_html}</div>'
            f'<div class="cov"><b>{esc(clbl)}.</b> {esc(msg)}</div>{strip}')
    js = ("if (window.MR_MOTION) document.body.classList.add('motion');" + ("""
mrGo(function(g){ g.from('.tile', {y:14, opacity:0, duration:.45, stagger:.07, ease:'power2.out'});
  document.querySelectorAll('.v[data-to]').forEach(function(el){ var to = parseInt(el.dataset.to, 10);
    if (isNaN(to)) return; var o = {n:0}; el.textContent = '0';
    g.to(o, {n:to, duration:1.1, delay:.2, ease:'power1.out', onUpdate:function(){ el.textContent = Math.round(o.n); }}); });
  g.from('.cov, .news', {opacity:0, y:8, duration:.5, delay:.5, stagger:.12}); });""" if animate else "mrFit();"))
    components.html(_doc(css.replace("__N__", str(len(tiles))).replace("__CCOL__", ccol), body, js),
                    height=200 if strip else 150)


# ── card gallery ───────────────────────────────────────────────────────────────
CARD_H = 262


def _card(item: dict) -> str:
    label = item.get("label", "yellow")
    v = VERDICTS.get(label, VERDICTS["yellow"])
    caught = label == "caught"
    if item.get("is_social"):  # never render social media: a link card only
        link = safe_url(item.get("landing_url"))
        thumb = (f'<div class="th soc"><div>{esc(item.get("platform") or "Social post")}<br>'
                 + (f'<a href="{link}" target="_blank" rel="noopener">Open post ↗</a>' if link else "") + "</div></div>")
    else:
        img = safe_url(item.get("preview_url"))
        thumb = (f'<div class="th"><img loading="lazy" src="{img}" alt="{esc(item.get("description") or item.get("title"))}">'
                 f'</div>' if img else '<div class="th soc">No preview</div>')
    src = safe_url(item.get("landing_url"))
    src_html = (f'<a href="{src}" target="_blank" rel="noopener">{esc(item.get("source_name"))} ↗</a>' if src
                else esc(item.get("source_name")))
    trust = item.get("trust_score")
    q = item.get("quality_line") or ""
    line = (f'<div class="ln">Supports line {esc(item.get("line_no"))}: “{esc(item.get("line_text"))}”</div>'
            if item.get("line_no") else "")
    stamp = '<div class="stamp">CAUGHT<small>old image reused</small></div>' if caught else ""
    return f"""
<div class="card{' rej' if label in ('rejected', 'caught') else ''}{' caught' if caught else ''}">
  <div class="hd"><span class="pill" style="background:{v['bg']};color:{v['fg']};border-color:{v['bd']}">{v['icon']} {esc(v['text'])}</span>
    {f'<span class="tr mono" title="{esc(item.get("trust_note"))}">Trust {int(trust)}/100</span>' if trust is not None else ''}</div>
  <div class="bd">{thumb}
    <div class="mt"><div class="ti" title="{esc(item.get('title'))}">{esc(item.get('description') or item.get('title'))}</div>
      <div class="kv"><span>Owner</span><b>{esc(item.get('owner') or 'Unknown owner')}</b>
        <span>Posted</span><b class="mono">{esc(item.get('time_tag'))}</b>
        <span>Source</span><b>{src_html}</b>
        {f'<span>Quality</span><b class="mono">{esc(q)}</b>' if q else ''}</div></div></div>
  <div class="ft"><div class="why"><b>Why:</b> {esc(item.get('label_reason'))}</div>{line}</div>
  {stamp}
</div>"""


def gallery(items: list[dict], animate: bool, cols: int = 2) -> None:
    if not items:
        return
    css = """
.g{display:grid;grid-template-columns:repeat(__C__,minmax(0,1fr));gap:10px;padding:2px}
.card{position:relative;background:#fff;border:1px solid #E2E8F0;height:__H__px;display:flex;flex-direction:column;
overflow:hidden}
.card.rej .th{filter:grayscale(.55)}
.hd{display:flex;justify-content:space-between;align-items:center;padding:8px 12px;border-bottom:1px solid #F1F5F9;
background:#FBFAF7}
.pill{font-size:13px;font-weight:600;padding:2px 8px;border:1px solid;border-radius:3px;white-space:nowrap}
.tr{font-size:12px;color:#475569}
.bd{display:flex;gap:12px;padding:10px 12px;flex:0 0 auto}
.th{flex:0 0 140px;height:96px;background:#F1F5F9;border:1px solid #E2E8F0;overflow:hidden;display:flex;
align-items:center;justify-content:center;font-size:12px;color:#64748B;text-align:center}
.th img{width:100%;height:100%;object-fit:cover}
.mt{flex:1;min-width:0}
.ti{font-family:'Newsreader',Georgia,serif;font-size:17px;font-weight:600;line-height:1.25;margin-bottom:6px;
display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.kv{display:grid;grid-template-columns:auto 1fr;gap:1px 10px;font-size:12.5px}
.kv span{color:#64748B}.kv b{font-weight:500;color:#334155;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ft{padding:6px 12px 10px;border-top:1px solid #F1F5F9;font-size:13px;color:#475569;flex:1;overflow:hidden}
.why{display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.ln{font-style:italic;margin-top:3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.stamp{position:absolute;left:18px;top:62px;transform:rotate(-12deg);border:3px solid #B91C1C;color:#B91C1C;
font-weight:800;font-size:20px;letter-spacing:.14em;padding:2px 12px 4px;text-align:center;background:rgba(255,255,255,.86);
line-height:1.05;pointer-events:none}
.stamp small{display:block;font-size:10px;letter-spacing:.12em;font-weight:700}
"""
    rows = math.ceil(len(items) / cols)
    body = f'<div class="g">{"".join(_card(i) for i in items)}</div>'
    js = ("""
mrGo(function(g){ g.from('.card', {y:18, opacity:0, duration:.45, stagger:.06, ease:'power2.out'});
  g.from('.stamp', {scale:2.6, opacity:0, rotation:-30, duration:.42, delay:.35, stagger:.15, ease:'back.out(1.6)'}); });"""
          if animate else "mrFit();")
    components.html(_doc(css.replace("__C__", str(cols)).replace("__H__", str(CARD_H)), body, js),
                    height=rows * (CARD_H + 10) + 8)
