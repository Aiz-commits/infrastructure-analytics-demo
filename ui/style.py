"""One small visual system for the whole site: cards, pills, stats, page headers. Fixed strings only (no user text)."""
import streamlit as st

from ui.lang import t

CSS = """
<style>
.block-container {max-width: 1120px; padding-top: 4.2rem; padding-bottom: 5rem;}
footer {visibility: hidden;}
h1, h2, h3 {letter-spacing: -0.015em;}
.stButton > button, .stDownloadButton > button {border-radius: 10px; font-weight: 600; padding: 0.55rem 1.1rem;}
[data-testid="stExpander"] details {border-radius: 12px; border-color: #E2E8F0;}
[data-testid="stSidebar"] {border-right: 1px solid #E2E8F0;}
[data-testid="stMain"] h2, [data-testid="stMain"] h3 {color: #0F172A; font-weight: 700; margin-top: 1.4rem;}
[data-testid="stDataFrame"] {border: 1px solid #E2E8F0; border-radius: 12px; overflow: hidden;}
[data-testid="stMetric"] {background: #F5F8FC; border: 1px solid #E2E8F0; border-radius: 14px; padding: 14px 16px;}
[data-testid="stAlert"] {border-radius: 12px;}
[data-testid="stFileUploaderDropzone"] {border-radius: 12px;}
.aic-pill {display: inline-block; margin-top: 0.4rem; background: #EFF6FF; color: #1D4ED8; border: 1px solid #DBEAFE;
  border-radius: 999px; padding: 3px 12px; font-size: 0.78rem; font-weight: 600; letter-spacing: 0.02em;}
.aic-eyebrow {color: #1D4ED8; font-size: 0.78rem; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase;
  margin: 2.4rem 0 0.3rem;}
.aic-h1 {font-size: clamp(2.1rem, 4.6vw, 3.4rem); font-weight: 750; line-height: 1.08; color: #0F172A;
  margin: 0.9rem 0 0.8rem;}
.aic-h1 span {color: #1D4ED8;}
.aic-h2 {font-size: clamp(1.5rem, 2.6vw, 2rem); font-weight: 700; color: #0F172A; margin: 0 0 0.4rem;}
.aic-sub {color: #475569; font-size: 1.12rem; line-height: 1.55; max-width: 680px; margin-bottom: 1.2rem;}
.aic-card {background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 14px; padding: 18px 20px;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04); height: 100%; margin-bottom: 0.8rem;}
.aic-card .icon {font-size: 1.4rem; line-height: 1; margin-bottom: 0.55rem;}
.aic-card .title {font-weight: 700; color: #0F172A; font-size: 1.02rem; margin-bottom: 0.25rem;}
.aic-card .body {color: #475569; font-size: 0.92rem; line-height: 1.45;}
.aic-where {color: #94A3B8; font-size: 0.78rem; margin-top: 0.45rem; font-weight: 600;}
.aic-stat {background: #F5F8FC; border: 1px solid #E2E8F0; border-radius: 14px; padding: 16px 18px; height: 100%;
  margin-bottom: 0.8rem;}
.aic-stat .value {font-size: 1.9rem; font-weight: 750; color: #1D4ED8; line-height: 1.1;}
.aic-stat .label {color: #64748B; font-size: 0.86rem; margin-top: 0.2rem;}
.aic-page-title {font-size: 1.9rem; font-weight: 700; color: #0F172A; margin: 0;}
.aic-page-sub {color: #64748B; font-size: 0.98rem; margin: 0.2rem 0 1.2rem;}
.aic-footer {color: #64748B; font-size: 0.86rem; border-top: 1px solid #E2E8F0; padding-top: 1rem; margin-top: 2.5rem;}
.aic-footer a {color: #1D4ED8; text-decoration: none; margin-right: 1.1rem; font-weight: 600;}
.aic-brand {font-weight: 750; font-size: 1.15rem; color: #0F172A; margin-bottom: 0.1rem;}
.aic-brand-sub {color: #64748B; font-size: 0.82rem; margin-bottom: 0.9rem;}
.aic-summary {background: #FFF7ED; border: 1px solid #FED7AA; border-radius: 12px; padding: 14px 16px; color: #7C2D12;
  margin: 0.6rem 0 0.4rem; font-size: 0.95rem;}
.aic-summary.ok {background: #F0FDF4; border-color: #BBF7D0; color: #14532D;}
.aic-summary ul {margin: 0.5rem 0 0; padding-left: 1.1rem;}
.aic-summary li {margin-bottom: 0.25rem; line-height: 1.4;}
.aic-phone {display: none;}
.aic-row {border: 1px solid #E2E8F0; border-radius: 10px; padding: 10px 12px; margin-bottom: 8px; font-size: 0.88rem;
  color: #334155; overflow-wrap: anywhere;}
.aic-row.flag {border-left: 4px solid #F59E0B; background: #FFFBEB;}
.aic-row-title {font-weight: 700; color: #0F172A; margin-bottom: 2px;}
.aic-row span {color: #94A3B8; font-size: 0.78rem; margin-right: 4px;}
@media (max-width: 640px) {
  .block-container {padding-top: 4.2rem; padding-bottom: 7rem;}  /* room to scroll the last row above the badge */
  .aic-phone {display: block;}
  [class*="st-key-aicwide_"] {display: none;}
  .aic-sub {font-size: 1rem;}
  .stButton > button {width: 100%;}
}
</style>
"""


def apply_style():
    st.markdown(CSS, unsafe_allow_html=True)


def pill(text):
    return f'<span class="aic-pill">{text}</span>'


def card(title, body, icon=''):
    icon_html = f'<div class="icon">{icon}</div>' if icon else ''
    return f'<div class="aic-card">{icon_html}<div class="title">{title}</div><div class="body">{body}</div></div>'


def stat(value, label):
    return f'<div class="aic-stat"><div class="value">{value}</div><div class="label">{label}</div></div>'


def html(markup):
    st.markdown(markup, unsafe_allow_html=True)


def page_header(title, subtitle):
    html(f'<div class="aic-page-title">{title}</div><div class="aic-page-sub">{subtitle} &nbsp;{pill(t("Synthetic data"))}</div>')
