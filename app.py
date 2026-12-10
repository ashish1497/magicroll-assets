"""MagicRoll · Internet Assets Agent: Streamlit UI (Phase 1: fetch)."""
import html

import pandas as pd
import streamlit as st

from pipeline import cache
from pipeline.config import FIXTURES_DIR, key_status, today_ist
from pipeline.net import time_tag
from pipeline.run import DEFAULT_SOURCES, run

DISCLAIMER = "Rights labels are indicative, not legal advice. A human editor reviews every visual before publishing."

st.set_page_config(page_title="MagicRoll · Internet Assets Agent", layout="wide")
st.markdown("""<style>
.card-title{font-weight:600;font-size:0.95rem;margin:4px 0 2px}
.card-meta{color:#666;font-size:0.8rem;line-height:1.35}
div[data-testid="stImage"] img{border-radius:6px;object-fit:cover;max-height:200px}
</style>""", unsafe_allow_html=True)

# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.subheader("Load a fixture")
    fixtures = sorted(p.name for p in FIXTURES_DIR.glob("*.txt"))
    pick = st.selectbox("Fixture", ["(none)"] + fixtures, label_visibility="collapsed")
    if st.button("Load fixture", disabled=pick == "(none)"):
        txt = (FIXTURES_DIR / pick).read_text(encoding="utf-8").strip()
        st.session_state["script"] = txt
        if not txt:
            st.warning(f"{pick} is empty. A teammate needs to paste today's script into it.")

    st.subheader("Sources")
    labels = {"commons": "Wikimedia Commons", "openverse": "Openverse", "youtube": "YouTube (CC, today)"}
    chosen = [k for k in DEFAULT_SOURCES if st.toggle(labels[k], value=True, key=f"src_{k}")]
    for later in ["Exa official", "Exa social", "Instagram", "Reverse image"]:
        st.toggle(later, value=False, disabled=True, help="Arrives in a later phase")

    st.subheader("Status")
    ks = key_status()
    st.caption("Keys: " + " · ".join(f"{k.split('_')[0].title()} {'✅' if v else '❌'}"
                                     for k, v in ks.items() if k.endswith(("_KEY", "TOKEN"))))
    st.caption(f"Instagram hashtags used this week: {len(cache.hashtag_quota_used())}/30")
    st.info(DISCLAIMER)

# ---------------------------------------------------------------- header + input
st.title("MagicRoll · Internet assets agent")
st.caption("Paste today's script → verified, rights-labelled visuals in about a minute.")

script = st.text_area("Script (any language)", key="script", height=130,
                      placeholder=f"A story about an incident from today ({today_ist()}).")
go = st.button("Find visuals", type="primary", disabled=not chosen)

if go:
    if not (script or "").strip():
        st.warning("Paste a script about today's incident first.")
    else:
        with st.status("Finding visuals…", expanded=True) as status:
            def on_step(e):
                st.write(f"**{e['step']}** · {e['ms'] / 1000:.1f}s · {e['count']} · {e['note']}")
            result = run(script, sources=chosen, on_step=on_step)
            status.update(label=f"Done in {result.duration_s:.1f}s", state="complete", expanded=False)
        st.session_state["result"] = result

res = st.session_state.get("result")
if not res:
    st.stop()

inc = res.incident
final = res.final
n_inc = sum(1 for c in final if c.category == "incident")
n_ctx = len(final) - n_inc

# ---------------------------------------------------------------- top strip
cols = st.columns(6)
cols[0].metric("Time", f"{res.duration_s:.0f}s")
cols[1].metric("Incident", n_inc)
cols[2].metric("Context", n_ctx)
cols[3].metric("Needs review", 0)
cols[4].metric("Rejected", len(res.rejected))
cov = res.coverage.get("status", "None")
cols[5].metric("Coverage", cov)

loc = inc.location
where = ", ".join(x for x in [loc.area or loc.place, loc.city, loc.state] if x) or "location not stated"
with st.container(border=True):
    st.markdown(f"**Incident understood:** {(inc.event_type or 'unknown').title()} · {where} · "
                f"{'today' if inc.incident_date == today_ist() else inc.incident_date} · {inc.language}")
    st.caption(inc.summary_en)
    st.caption(f"People: {', '.join(inc.people) or '—'} · Places: {', '.join(inc.places) or '—'} · "
               f"Objects: {', '.join(inc.objects) or '—'}")
    if not n_inc:
        st.caption(":orange[Missing: no incident visual found yet. Creative Commons uploads of today's events are rare; "
                   "official releases and social posts arrive in Phase 2.]")

# ---------------------------------------------------------------- tabs
tab_final, tab_how = st.tabs(["Final list", "How it works"])


def card(c):
    with st.container(border=True):
        if c.preview_url:
            st.image(c.preview_url, width="stretch")
        st.markdown(f"<div class='card-title'>{html.escape(c.title[:90] or 'Untitled')}</div>",
                    unsafe_allow_html=True)
        owner = html.escape(c.owner[:60] or "owner unknown")
        owner_html = f"<a href='{html.escape(c.owner_url)}' target='_blank'>{owner}</a>" if c.owner_url else owner
        st.markdown(
            f"<div class='card-meta'>{owner_html} · {time_tag(c.taken_at or c.posted_at)}<br>"
            f"{html.escape(c.platform)} · {html.escape(c.license_raw or 'license unknown')}<br>"
            f"<a href='{html.escape(c.landing_url)}' target='_blank'>Source ↗</a></div>",
            unsafe_allow_html=True)


def grid(items, empty_msg):
    if not items:
        st.info(empty_msg)
        return
    for i in range(0, len(items), 3):
        row = st.columns(3)
        for col, c in zip(row, items[i:i + 3]):
            with col:
                card(c)


with tab_final:
    st.subheader(f"Incident visuals ({n_inc})")
    grid([c for c in final if c.category == "incident"],
         "No incident visuals yet. Nothing rights-safe was posted today on the sources searched.")
    st.subheader(f"Context visuals ({n_ctx})")
    st.caption("Phase 1 shows raw search results. Rights labels, relevance filtering and rejections arrive in Phase 2.")
    grid([c for c in final if c.category == "context"][:30], "No context visuals found for this place.")

with tab_how:
    st.markdown("**Pipeline trace**")
    st.dataframe(pd.DataFrame([{k: e.get(k) for k in ("step", "ms", "count", "note")} for e in res.trace]),
                 hide_index=True, width="stretch")
    st.markdown("**Queries used**")
    st.write({"context": inc.queries_context, "incident": inc.queries_incident, "hashtags": inc.hashtags})
    st.caption("Level reached: L1 Fetch (script → details → live search → visual list).")
