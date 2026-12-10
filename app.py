"""MagicRoll · Internet Assets Agent (Phase 0 placeholder)."""
import streamlit as st

from pipeline.config import key_status, today_ist

st.set_page_config(page_title="MagicRoll · Internet Assets Agent", layout="wide")
st.title("MagicRoll · Internet Assets Agent")
st.caption("Paste today's script → verified, rights-labelled visuals in about a minute.")

with st.sidebar:
    st.subheader("Keys")
    for k, v in key_status().items():
        st.write(("✅ " if v else "❌ ") + k)
    st.info("Rights labels are indicative, not legal advice. A human editor reviews every visual before publishing.")

st.text_area("Script (any language)", height=150, placeholder=f"A story about an incident from today ({today_ist()})")
st.button("Find visuals", disabled=True, help="Pipeline arrives in Phase 1")
st.write("Phase 0: setup only. The pipeline is built in Phase 1.")
