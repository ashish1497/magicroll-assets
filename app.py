"""MagicRoll · Internet Assets Agent: Streamlit UI (Phase 2: filter + rights labels)."""
import hashlib
import html
import json

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from pipeline import cache, export, llm, permissions, rights, storyboard
from pipeline.config import FIXTURES_DIR, ROOT, key_status, today_ist
from pipeline.net import time_tag
from pipeline.run import DEFAULT_SOURCES, SOURCE_LABELS, load_good_run, relabel, run, save_good_run
from pipeline.sources import instagram

DISCLAIMER = "Rights labels are indicative, not legal advice. A human editor reviews every visual before publishing."
PILL = {"green": ":green-background[🟢 Free to use]", "blue": ":blue-background[🔵 Free with credit]",
        "yellow": ":orange-background[🟡 Needs review]", "rejected": ":red-background[❌ Rejected]"}

st.set_page_config(page_title="MagicRoll · Internet Assets Agent", layout="wide")
st.markdown("""<style>
.card-meta{color:#666;font-size:0.8rem;line-height:1.4}
div[data-testid="stImage"] img{border-radius:6px;object-fit:cover;max-height:200px}
.linkcard{border:1px solid #ddd;border-radius:6px;padding:10px;background:#fafafa;font-size:0.85rem}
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
    chosen = [k for k in DEFAULT_SOURCES if st.toggle(SOURCE_LABELS[k], value=True, key=f"src_{k}")]
    st.toggle("Reverse image", value=False, disabled=True, help="Arrives in Phase 4")

    st.subheader("Newsroom")
    newsroom = st.text_input("Newsroom name", value=permissions.DEFAULT_NEWSROOM, key="newsroom",
                             help="Used in every permission request, in every language.")
    editor_name = st.text_input("Editor name", key="editor_name",
                                help="Recorded with every approval, rejection and permission decision.")

    st.subheader("Status")
    ks = key_status()
    st.caption("Keys: " + " · ".join(f"{k.split('_')[0].title()} {'✅' if v else '❌'}"
                                     for k, v in ks.items() if k.endswith(("_KEY", "TOKEN"))))
    used = instagram.quota_used()
    model_slot = st.empty()  # filled at the end of the script, after any run may have switched provider
    st.caption(f"Hashtags used: {used}/30 this week (max {instagram.MAX_NEW_PER_RUN} new per run)")
    if instagram.quota_protected():
        st.caption(":orange[Instagram quota protected: cached hashtags only.]")
    demo_safe = st.toggle("DEMO_SAFE", value=True,
                          help="If live sources return nothing, replay the last good run for the same script.")
    st.info(DISCLAIMER)

# ---------------------------------------------------------------- header + input
st.title("MagicRoll · Internet assets agent")
st.caption("Paste today's script → verified, rights-labelled visuals in about a minute.")

script = st.text_area("Script (any language)", key="script", height=130,
                      placeholder=f"A story about an incident from today ({today_ist()}).")
with st.expander("Debug: inject image URL (plant an old photo to test verification)"):
    trap = FIXTURES_DIR / "trap_image_url.txt"
    if trap.exists() and st.button("Use the trap image"):
        st.session_state["inject"] = trap.read_text(encoding="utf-8").strip()
    inject = st.text_input("Wikimedia Commons file URL", key="inject",
                           help="Planted as an incident visual. An old photo must land in Rejected.")
go = st.button("Find visuals", type="primary", disabled=not chosen)
force = bool(st.session_state.pop("force_run", False))
if force:
    go = True

if go:
    if not (script or "").strip():
        st.warning("Paste a script about today's incident first.")
    else:
        with st.status("Finding visuals…", expanded=True) as status:
            def on_step(e):
                st.write(f"**{e['step']}** · {e['ms'] / 1000:.1f}s · {e['count']} · {e['note']}")
            result = run(script, sources=chosen, on_step=on_step,
                         inject_urls=[inject] if (inject or "").strip() else None, force=force)
            replayed = False
            if result.final:
                save_good_run(script, result)
            elif demo_safe:
                old = load_good_run(script)
                if old:
                    result, replayed = relabel(old), True
            status.update(label=f"Done in {result.duration_s:.1f}s" + (" (DEMO_SAFE replay)" if replayed else ""),
                          state="complete", expanded=False)
        st.session_state["result"] = result
        st.session_state["replayed"] = replayed
        st.session_state["sb_overrides"] = {}
        st.session_state.pop("sb_payload", None)

def render_metrics():
    """Eval scoreboard from eval/results.json (written by python eval/run_eval.py)."""
    f = ROOT / "eval" / "results.json"
    if not f.exists():
        st.info("No eval yet. Run `python eval/run_eval.py`.")
        return
    d = json.loads(f.read_text(encoding="utf-8"))
    s, rows = d["summary"], d["rows"]
    st.success(f"**{s['headline']}**")
    st.caption(f"Eval run {s['run_at']} IST · {s['model']} · Instagram cached-only · 3 cases in parallel")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Latency p50", f"{s['p50_s']:.0f} s")
    m2.metric("Latency p95", f"{s['p95_s']:.0f} s")
    m3.metric("False greens", s["false_greens"])
    m4.metric("Rejection reasons", f"{s['rejection_reason_pct']}%")
    left, right = st.columns([2, 3])
    with left:
        st.markdown("**Must-pass**")
        for k, ok in s["must_pass"].items():
            st.markdown(f"{'✅' if ok else '❌'} {k}")
    with right:
        st.markdown("**Extraction accuracy by language** (city, area, event, date)")
        acc = pd.DataFrame({"language": list(s["extraction_acc_by_language"]),
                            "accuracy %": list(s["extraction_acc_by_language"].values())})
        st.bar_chart(acc, x="language", y="accuracy %", height=220)
    st.markdown("**Scoreboard**")
    df = pd.DataFrame(rows)
    show = [c for c in ["case", "time_s", "city", "area", "extraction_acc", "cleared", "yellow", "rejected",
                        "false_greens", "rejection_reason_pct", "trap_caught", "fake_visuals", "crashed"]
            if c in df.columns]
    st.dataframe(df[show].rename(columns={"time_s": "time s", "extraction_acc": "extraction %",
                                          "rejection_reason_pct": "reasons %", "false_greens": "false 🟢",
                                          "yellow": "🟡", "rejected": "❌"}),
                 hide_index=True, use_container_width=True)
    with st.expander("Latency per case"):
        lat = df[df["kind"] != "edge"][["case", "time_s"]]
        st.bar_chart(lat, x="case", y="time_s", height=220)


res = st.session_state.get("result")
if res and (res.coverage or {}).get("gated"):
    st.warning("This doesn't look like a news incident, so nothing was searched. "
               "If it is news, run the full pipeline anyway.")
    if st.button("Run anyway", type="primary"):
        st.session_state["force_run"] = True
        st.rerun()
    st.caption(DISCLAIMER)
    st.stop()
if not res:
    with st.expander("Eval metrics (last eval run)"):
        render_metrics()
    st.caption(DISCLAIMER)
    st.stop()

inc, final, rejected, cov = res.incident, res.final, res.rejected, res.coverage
from pipeline import score as _score
for _c in final + rejected:  # older saved runs (DEMO_SAFE) may predate the trust score
    if getattr(_c, "trust_score", None) is None or not getattr(_c, "trust_note", ""):
        _score.apply(_c)
by_trust = lambda items: sorted(items, key=lambda c: -(c.trust_score or 0))  # noqa: E731
inc_items = by_trust([c for c in final if c.category == "incident"])
ctx_items = by_trust([c for c in final if c.category == "context"])
review = by_trust([c for c in final if c.label == "yellow"
                   and (getattr(c, "permission", None) or {}).get("status") != "approved"])

# ---------------------------------------------------------------- top strip
if st.session_state.get("replayed"):
    st.warning(f"Live sources returned nothing. DEMO_SAFE is showing the last good run for this script "
               f"(from {res.started_at[:16].replace('T', ' ')} IST).")
cols = st.columns(6)
cols[0].metric("Time", f"{res.duration_s:.0f}s")
cols[1].metric("🟢 Free", sum(1 for c in final if c.label == "green"))
cols[2].metric("🔵 Credit", sum(1 for c in final if c.label == "blue"))
cols[3].metric("🟡 Review", len(review))
cols[4].metric("❌ Rejected", len(rejected))
status_txt = cov.get("status", "None")
cols[5].metric("Coverage", status_txt, help=f"Incident {len(inc_items)} · Context {len(ctx_items)} · "
               f"script lines covered {cov.get('lines_covered', 0)}/{cov.get('lines_total', 0)}")

loc = inc.location
where = ", ".join(x for x in [loc.area or loc.place, loc.city, loc.state] if x) or "location not stated"
with st.container(border=True):
    st.markdown(f"**Incident understood:** {(inc.event_type or 'unknown').title()} · {where} · "
                f"{'today' if inc.incident_date == today_ist() else inc.incident_date} · {inc.language}")
    st.caption(("English summary: " if inc.language.lower() != "english" else "") + inc.summary_en)
    st.caption(f"People: {', '.join(inc.people) or '—'} · Places: {', '.join(inc.places) or '—'} · "
               f"Objects: {', '.join(inc.objects) or '—'}")
    if cov.get("missing"):
        color = "orange" if status_txt == "Partial" else ("red" if status_txt == "None" else "gray")
        st.markdown(f":{color}[Missing: {cov['missing']}]")

sc = getattr(res, "story_check", None) or {}
if sc:  # story verification: links only, never used as visuals
    with st.container(border=True):
        if sc.get("confirmed"):
            st.markdown(f":green[**✓ {html.escape(sc['headline'])}**]")
            for l in sc.get("links", []):
                when = time_tag(l.get("published_at")) if l.get("published_at") else "time not given"
                st.markdown(f"- [{l['title']}]({l['url']}) · {l['outlet']} · {when}")
            st.caption("Links for checking the story only. They are never used as visuals.")
        else:
            st.markdown(f":orange[**{html.escape(sc.get('headline') or 'Not yet confirmed by news outlets. Verify before publishing.')}**]")


# ---------------------------------------------------------------- cards
def link_card(c):
    st.markdown(f"<div class='linkcard'><b>{html.escape(c.platform.title())} post</b> · "
                f"{time_tag(c.posted_at)}<br>{html.escape(c.title[:120] or 'see post')}<br>"
                f"<a href='{html.escape(c.landing_url)}' target='_blank'>Open post ↗</a></div>",
                unsafe_allow_html=True)


def card(c, key):
    with st.container(border=True):
        st.markdown(PILL.get(c.label, ""))
        if c.source == "instagram" and c.embed_html:
            components.html(c.embed_html, height=480, scrolling=True)
        elif c.kind == "social_post" or not c.preview_url:
            link_card(c)
        elif c.kind == "video" and c.embed_html:
            components.html(c.embed_html, height=210)
        else:
            st.image(c.preview_url, width="stretch")
        st.markdown(f"**{html.escape(c.description or c.title)[:120]}**")
        owner = html.escape((c.owner or "owner unknown")[:60])
        owner_html = f"<a href='{html.escape(c.owner_url)}' target='_blank'>{owner}</a>" if c.owner_url else owner
        rel = f" · relevance {c.relevance:.0f}/10" if c.relevance is not None else ""
        st.markdown(
            f"<div class='card-meta'>{owner_html} · {time_tag(c.taken_at or c.posted_at)}{rel}<br>"
            f"{html.escape(c.label_reason)}<br>"
            f"{html.escape(c.platform)} · <a href='{html.escape(c.landing_url)}' target='_blank'>Source ↗</a></div>",
            unsafe_allow_html=True)
        if c.trust_score is not None:
            st.caption(f"**Trust {c.trust_score}/100** · {getattr(c, 'trust_note', '')}",
                       help="Spec 5.7: 35% relevance + 25% recency + 20% authenticity + 20% rights confidence. "
                            "Ranks visuals; never changes the rights label.")
        if c.script_line_idx is not None and c.script_line_idx < len(inc.script_lines):
            st.caption(f"Supports line {c.script_line_idx + 1}: “{inc.script_lines[c.script_line_idx][:90]}”")
        if c.credit_line:
            st.code(c.credit_line, language=None, wrap_lines=True)


def grid(items, empty_msg, prefix):
    if not items:
        st.info(empty_msg)
        return
    for i in range(0, len(items), 3):
        row = st.columns(3)
        for j, (col, c) in enumerate(zip(row, items[i:i + 3])):
            with col:
                card(c, f"{prefix}{i + j}")


# ---------------------------------------------------------------- tabs
t_story, t_final, t_review, t_rej, t_receipt, t_how, t_metrics = st.tabs(
    ["Storyboard", "Final list", f"Needs review ({len(review)})", f"Rejected ({len(rejected)})", "Rights receipt",
     "How it works", "Metrics"])

with t_metrics:
    render_metrics()

with t_final:
    st.markdown("These are the visuals I will use to create the video for this story.")
    st.subheader(f"Incident visuals ({len(inc_items)})")
    grid(inc_items, "No incident visuals passed the checks yet. Nothing rights-safe of the event itself was "
                    "found on the sources searched. Re-check in an hour; official releases often lag.", "i")
    st.subheader(f"Context visuals ({len(ctx_items)})")
    grid(ctx_items, "No context visuals passed relevance and rights checks for this place.", "c")
    st.caption(DISCLAIMER)

def _decide(fn, c, msg, **kw):
    fn(c, editor_name, **kw)
    st.session_state["result"] = relabel(st.session_state["result"])
    st.toast(msg)
    st.rerun()


def permission_panel(c, prefix=""):
    """Draft a permission request (never sent automatically), then record the owner's answer."""
    k = prefix + hashlib.sha1(c.landing_url.encode("utf-8")).hexdigest()[:10]
    with st.expander("Request permission", expanded=bool(prefix)):
        credit_name = st.text_input("Creator name or handle, as it should appear in the credit", key=f"pc_{k}",
                                    placeholder="@handle")
        sig = (newsroom.strip(), credit_name.strip(), inc.summary_en, inc.language)
        if st.button("Draft permission request", key=f"pd_{k}"):
            with st.spinner("Drafting…"):
                st.session_state[f"draft_{k}"] = (sig, permissions.draft_request(c, inc, credit_name, newsroom))
        saved = st.session_state.get(f"draft_{k}")
        if saved and saved[0] != sig:
            st.caption(":orange[Newsroom, creator name or story changed since the last draft. Draft again.]")
        elif saved:
            d = saved[1]
            if d.get("local"):
                st.caption(d["language"])
                st.code(d["local"], language=None, wrap_lines=True)
            st.caption("English")
            st.code(d["english"], language=None, wrap_lines=True)
            st.caption("Copy it and send it yourself from the newsroom account. Nothing is sent automatically.")
        proof = st.text_input("Proof (link to the creator's reply, or a short note)", key=f"pp_{k}")
        if not editor_name.strip():
            st.caption("Enter your editor name in the sidebar to record a decision.")
        a, b = st.columns(2)
        if a.button("Permission granted", key=f"pg_{k}", disabled=not (editor_name.strip() and credit_name.strip()),
                    help="Needs the editor name (sidebar) and the creator name for the credit."):
            _decide(permissions.grant, c, "Permission recorded. Moved to Free with credit.",
                    credit_name=credit_name, proof=proof)
        if b.button("Declined", key=f"px_{k}", disabled=not editor_name.strip()):
            _decide(permissions.decline, c, "Decline recorded. Moved to Rejected.", note=proof)


def approval_panel(c):
    """Non-social 🟡 item: editor approves (confirms relevance / accepts limited news use) or rejects."""
    k = hashlib.sha1((c.landing_url or c.id).encode("utf-8")).hexdigest()[:10]
    note = st.text_input("Note (optional)", key=f"an_{k}", placeholder="e.g. shows the same market lane")
    if not editor_name.strip():
        st.caption("Enter your editor name in the sidebar to record a decision.")
    a, b = st.columns(2)
    if a.button("Approve", key=f"ap_{k}", type="primary", disabled=not editor_name.strip()):
        _decide(permissions.approve, c, "Approved. Added to the rights receipt.", note=note)
    if b.button("Reject", key=f"ar_{k}", disabled=not editor_name.strip()):
        _decide(permissions.reject, c, "Rejected. Moved to the Rejected tab.", note=note)


with t_review:
    st.caption("Social posts and borderline items. Shown as embed or link only; an editor must decide before use. "
               "For a social post, draft a permission request, send it yourself, then record the answer.")
    if not review:
        st.info("Nothing needs review.")
    for i in range(0, len(review), 3):
        row = st.columns(3)
        for col, c in zip(row, review[i:i + 3]):
            with col:
                card(c, f"r{i}")
                if c.kind == "social_post":
                    permission_panel(c)
                else:
                    approval_panel(c)
    plog = permissions.read_log()
    if plog:
        st.markdown("**Decision log**")
        st.dataframe(pd.DataFrame(plog[::-1]), hide_index=True, width="stretch")

with t_receipt:
    rows = export.receipt_rows(res)
    st.caption("Every visual cleared for use: 🟢 / 🔵 by license or permission, and 🟡 items an editor approved. "
               "Download and keep it with the published video.")
    if not rows:
        st.info("Nothing is cleared for use yet. Approve items in Needs review, or wait for rights-safe visuals.")
    else:
        st.dataframe(pd.DataFrame(rows, columns=export.COLUMNS), hide_index=True, width="stretch")
        stamp = (res.started_at or "")[:16].replace(":", "").replace("T", "_")
        a, b = st.columns(2)
        a.download_button("Export receipt (CSV)", export.to_csv(rows), file_name=f"rights_receipt_{stamp}.csv",
                          mime="text/csv")
        b.download_button("Export receipt (JSON)", export.to_json(rows, res),
                          file_name=f"rights_receipt_{stamp}.json", mime="application/json")
    st.caption(DISCLAIMER)

with t_rej:
    if not rejected:
        st.info("Nothing was rejected in this run.")
    else:
        st.caption("Everything the agent evaluated and refused, with the reason. Lower-ranked search results that "
                   "were never evaluated are not listed.")
        for c in rejected:
            caught = "predates_incident" in c.flags or "seen_before" in c.flags
            with st.container(border=True):
                a, b = st.columns([1, 4])
                with a:
                    if c.preview_url and c.kind != "social_post":
                        st.image(c.preview_url, width="stretch")
                with b:
                    badge = ":red-background[Caught: old image reused]" if caught else PILL["rejected"]
                    st.markdown(f"{badge} **{html.escape(c.reject_reason)}**")
                    st.markdown(
                        f"<div class='card-meta'>{html.escape((c.description or c.title)[:120])}<br>"
                        f"{html.escape(c.source)} · {html.escape(c.license_raw or 'no license')} · "
                        f"{html.escape((c.owner or 'no owner')[:50])} · {time_tag(c.taken_at or c.posted_at)}"
                        + (f" · relevance {c.relevance:.0f}/10" if c.relevance is not None else "")
                        + f"<br><a href='{html.escape(c.landing_url)}' target='_blank'>Evidence ↗</a></div>",
                        unsafe_allow_html=True)

with t_how:
    st.markdown("**Pipeline trace**")
    st.dataframe(pd.DataFrame([{k: e.get(k) for k in ("step", "ms", "count", "note")} for e in res.trace]),
                 hide_index=True, width="stretch")
    st.markdown("**How rights are decided**: deterministic rules in `pipeline/rights.py`, never the LLM. "
                "CC0 / public domain / official gov release → 🟢; CC BY, BY-SA, YouTube CC, GODL-India → 🔵; "
                "social posts and news-channel uploads → 🟡 (embed only); NC, ND, all-rights-reserved, unknown "
                "license, agency/stock/news domains, watermark, AI-suspected, predates the incident, or relevance "
                "below 6/10 → ❌.")
    st.markdown("**Queries used**")
    st.write({"context": inc.queries_context, "incident": inc.queries_incident, "hashtags": inc.hashtags})
    st.caption("Level reached: L3 Verify (date check catches old/planted images, AI-suspected flag, "
               "regional-language scripts, script-line matching, coverage meter).")


# ---------------------------------------------------------------- storyboard
def sb_visual(c, small=False):
    if c.kind == "social_post" or not c.preview_url:
        link_card(c)
    else:
        st.image(c.preview_url, width="stretch")
        if c.kind == "video":
            st.caption("▶ video (embed)")


with t_story:
    ov = st.session_state.setdefault("sb_overrides", {})
    lines = storyboard.build(res, ov)
    cleared_ctx = [c for c in final if rights.is_cleared(c) and c.category == "context"]
    pending_social = [c for c in final if c.kind == "social_post" and c.label == "yellow" and not rights.is_cleared(c)]
    gaps = sum(1 for ln in lines if ln["best"] is None)
    total = sum(ln["duration_s"] for ln in lines)
    st.caption(f"{len(lines)} script lines · about {total:.0f} s of video · {gaps} line(s) without a cleared visual. "
               "Only cleared visuals are used: 🟢, 🔵, or 🟡 approved by an editor or with permission.")
    if not lines:
        st.info("No script lines to storyboard.")
    for ln in lines:
        i = ln["idx"]
        with st.container(border=True):
            left, right = st.columns([2, 3])
            with left:
                st.markdown(f"**Line {i + 1}** · about {ln['duration_s']:.1f} s")
                st.write(ln["text"])
                if ln["override"]:
                    if st.button("Reset to automatic pick", key=f"sbreset_{i}"):
                        ov.pop(i, None)
                        st.rerun()
            with right:
                b = ln["best"]
                if b:
                    v1, v2 = st.columns([2, 3])
                    with v1:
                        sb_visual(b)
                    with v2:
                        st.markdown(PILL.get(b.label, "") + f" · {b.category}")
                        if ln.get("context_fill"):
                            st.caption("Context fill: no incident visual for this line, so the best unused "
                                       "🟢/🔵 context image is used. Replace it if you get something better.")
                        st.caption((b.description or b.title)[:110])
                        st.code(b.credit_line, language=None, wrap_lines=True)
                    for j, a in enumerate(ln["alternates"]):
                        c1, c2 = st.columns([4, 1])
                        c1.caption(f"Alternate {j + 1}: {PILL.get(a.label, '')} {(a.description or a.title)[:80]}")
                        if c2.button("Use", key=f"sbalt_{i}_{j}"):
                            ov[i] = a.id
                            st.rerun()
                else:
                    st.warning("No cleared visual for this line yet. "
                               f"Suggested fill: {storyboard.suggested_fill(ln['text'], inc)}.")
                    if cleared_ctx:
                        opts = {f"{PILL.get(c.label, '')} {(c.description or c.title)[:70]}": c.id for c in cleared_ctx}
                        pick = st.selectbox("Use a context visual", list(opts), key=f"sbctx_{i}")
                        if st.button("Use this context visual", key=f"sbuse_{i}"):
                            ov[i] = opts[pick]
                            st.rerun()
                    else:
                        st.caption("No cleared context visual is available either.")
                    if pending_social:
                        popts = {f"{p.platform.title()} · {(p.title or p.landing_url)[:60]}": p for p in pending_social}
                        ppick = st.selectbox("Or request permission on a 🟡 post", list(popts), key=f"sbsoc_{i}")
                        permission_panel(popts[ppick], prefix=f"sb{i}_")
    problems = storyboard.validate(lines, res)
    if problems:
        st.error("Sending is blocked: " + " ".join(problems))
    if gaps and not problems:
        st.caption(f":orange[{gaps} line(s) have no visual; they will be sent as gaps for the editor to fill.]")
    if st.button("Send to MagicRoll editor", type="primary", disabled=bool(problems) or not lines):
        st.session_state["sb_payload"] = storyboard.payload(lines, res, newsroom)
        st.toast("Sent to MagicRoll editor (mock). Nothing left this machine.")
    if st.session_state.get("sb_payload"):
        with st.expander("Payload sent to MagicRoll editor (mock)", expanded=True):
            st.json(st.session_state["sb_payload"])

# last: the provider may have switched to Gemini during this run
model_slot.caption(llm.model_note())
