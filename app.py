# Torre de Controle da Marca — step 1: projects, collaborators, files & chat
# A project behaves like a mix of a Drive folder (Arquivos) and a Slack server
# (Canais). Azul-inspired design system. UI in PT-BR; code in English.

import hashlib
import html
import json
import os
import random
import re
import string
import time
import unicodedata
from datetime import datetime, time as dtime, timedelta

import streamlit as st

CLAUDE_MODEL = os.environ.get("TORRE_MODEL", "claude-opus-4-8")

# ─────────────────────────────────────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────────────────────────────────────

NAVY = "#0B2A5B"
BLUE = "#1B6FE0"
SKY = "#4EA3FF"
BODY = "#47546B"
MUTED = "#6A7A93"

CURRENT_USER = "Fernanda Rocha"  # signed-in team lead (login/roles come later)

PEOPLE = {
    "Fernanda Rocha":  {"area": "Azul Viagens",           "title": "Líder de Vertical"},
    "Carlos Menezes":  {"area": "Azul Logística",         "title": "Líder de Vertical"},
    "Beatriz Nunes":   {"area": "Azul Fidelidade",        "title": "Líder de Vertical"},
    "Otávio Ramos":    {"area": "Malha & Rotas",          "title": "Líder de Vertical"},
    "Renata Farias":   {"area": "Experiência do Cliente", "title": "Líder de Vertical"},
    "Tiago Alves":     {"area": "TI & Digital",           "title": "Líder de Vertical"},
    "Marina Costa":    {"area": "Marketing",              "title": "Assessora de Marketing"},
    "Rafael Lima":     {"area": "Marketing",              "title": "Assessor de Marketing"},
    "Juliana Prado":   {"area": "Marketing",              "title": "Assessora de Marketing"},
    "Pedro Sanches":   {"area": "Marketing",              "title": "Assessor de Marketing"},
    "Camila Duarte":   {"area": "Marketing",              "title": "Diretora de Marketing"},
    "Lucas Ferreira":  {"area": "TI & Digital",           "title": "Desenvolvedor"},
}

AVATAR_COLORS = ["#0B2A5B", "#1B6FE0", "#155ABF", "#3D6FB8", "#2A4E8F", "#4A7BD0"]

FILE_ICONS = {
    "pdf": "📕", "doc": "📘", "docx": "📘", "xls": "📗", "xlsx": "📗",
    "ppt": "📙", "pptx": "📙", "png": "🖼️", "jpg": "🖼️", "jpeg": "🖼️",
    "fig": "🎨", "csv": "📗", "txt": "📄", "md": "📄", "zip": "🗂️",
}

# (id, icon, name, what it syncs, connect-field placeholder)
CONNECTORS = [
    ("slack", "💬", "Slack",
     "Espelha os canais do projeto em um workspace do Slack.", "azul-viagens.slack.com"),
    ("gcal", "📅", "Google Agenda + Meet",
     "Envia convites reais e cria as chamadas da aba Reuniões.", "conta@empresa.com.br"),
    ("gdrive", "📁", "Google Drive",
     "Sincroniza a aba Arquivos com uma pasta compartilhada.", "Pasta • Pacotes Verão"),
    ("sharepoint", "🗂️", "SharePoint",
     "Importa documentos das verticais para a Torre ler.", "empresa.sharepoint.com/site"),
    ("jira", "🧩", "Jira",
     "Traz épicos e tarefas para o checklist de objetivos.", "empresa.atlassian.net"),
    ("github", "🐙", "GitHub",
     "Conecta repositórios e PRs aos projetos de tecnologia.", "org/repositorio"),
    ("figma", "🎨", "Figma",
     "Arquivos de design aparecem direto na aba Arquivos.", "Time de design"),
]


def default_connectors():
    return {cid: {"connected": False, "detail": ""} for cid, *_ in CONNECTORS}


def esc(s):
    return html.escape(str(s or ""))


def H(markup):
    st.markdown(markup, unsafe_allow_html=True)


def avatar(name, size=34, font=13):
    """Round initials avatar with a stable brand-family color."""
    parts = [p for p in name.split() if p]
    initials = (parts[0][0] + (parts[-1][0] if len(parts) > 1 else "")).upper()
    hue = AVATAR_COLORS[int(hashlib.md5(name.encode()).hexdigest(), 16) % len(AVATAR_COLORS)]
    return (f'<span class="avt" style="width:{size}px;height:{size}px;font-size:{font}px;'
            f'background:{hue};" title="{esc(name)}">{esc(initials)}</span>')


def file_icon(filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    return FILE_ICONS.get(ext, "📎")


def fmt_size(nbytes):
    if nbytes is None:
        return "—"
    if nbytes >= 1_000_000:
        return f"{nbytes / 1_000_000:.1f} MB"
    return f"{max(1, nbytes // 1000)} KB"


MONTHS_PT = ["jan", "fev", "mar", "abr", "mai", "jun",
             "jul", "ago", "set", "out", "nov", "dez"]


def day_label(dt):
    today = datetime.now().date()
    if dt.date() == today:
        return "Hoje"
    if dt.date() == today - timedelta(days=1):
        return "Ontem"
    if dt.date() == today + timedelta(days=1):
        return "Amanhã"
    return f"{dt.day:02d} {MONTHS_PT[dt.month - 1]}"


def strip_accents(s):
    return "".join(c for c in unicodedata.normalize("NFD", s)
                   if unicodedata.category(c) != "Mn")


def norm(s):
    return strip_accents(str(s).lower())


def meet_link():
    seg = lambda k: "".join(random.choices(string.ascii_lowercase, k=k))
    return f"meet.google.com/{seg(3)}-{seg(4)}-{seg(3)}"


def slugify(name):
    s = re.sub(r"[^\wÀ-ÿ\s-]", "", name.lower()).strip()
    return re.sub(r"[\s_]+", "-", s)[:28] or "novo-canal"


# ─────────────────────────────────────────────────────────────────────────────
# CSS — Azul design system
# ─────────────────────────────────────────────────────────────────────────────

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;700&family=Inter:wght@400;500;600;700&display=swap');

#MainMenu, footer {visibility: hidden;}
header[data-testid="stHeader"] {background: transparent; height: 0;}
[data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stStatusWidget"],
.stDeployButton, [data-testid="stAppDeployButton"] {display: none !important;}
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"] {display: none;}

.block-container {max-width: 1150px; padding-top: 1.1rem; padding-bottom: 5rem;
  animation: fadeUp .3s ease;}
@keyframes fadeUp {from {opacity: 0; transform: translateY(7px);} to {opacity: 1; transform: none;}}

[data-testid="stAppViewContainer"] {background: #FBFDFF;}
[data-testid="stAppViewContainer"] p, [data-testid="stAppViewContainer"] li,
[data-testid="stAppViewContainer"] label, [data-testid="stAppViewContainer"] div {
  font-family: 'Inter', -apple-system, 'Segoe UI', sans-serif;
}

::-webkit-scrollbar {width: 9px; height: 9px;}
::-webkit-scrollbar-thumb {background: #C9D8EE; border-radius: 99px;}
::-webkit-scrollbar-track {background: transparent;}

/* ── buttons ─────────────────────────────────────────────────────────── */
.stButton > button, div[data-testid="stFormSubmitButton"] > button {
  border-radius: 11px; border: 1px solid #DCE7F5; color: #0B2A5B; background: #fff;
  font-weight: 600; font-family: 'Inter', sans-serif; transition: all .15s ease;
  box-shadow: 0 1px 3px rgba(11,42,91,.05);
}
.stButton > button:hover, div[data-testid="stFormSubmitButton"] > button:hover {
  border-color: #1B6FE0; color: #1B6FE0; transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(27,111,224,.16);
}
.stButton > button[kind="primary"], div[data-testid="stFormSubmitButton"] > button[kind="primary"],
div[data-testid="stFormSubmitButton"] > button[kind="primaryFormSubmit"] {
  background: linear-gradient(135deg, #1B6FE0 0%, #3B8AF0 100%);
  border: none; color: #fff; box-shadow: 0 3px 10px rgba(27,111,224,.30);
}
.stButton > button[kind="primary"]:hover,
div[data-testid="stFormSubmitButton"] > button[kind="primary"]:hover,
div[data-testid="stFormSubmitButton"] > button[kind="primaryFormSubmit"]:hover {
  background: linear-gradient(135deg, #0B2A5B 0%, #155ABF 100%); color: #fff;
  box-shadow: 0 5px 16px rgba(11,42,91,.32);
}

/* ── typography ──────────────────────────────────────────────────────── */
.kicker {font-family: 'Space Grotesk', sans-serif; text-transform: uppercase;
  letter-spacing: 2.6px; font-size: 11.5px; color: #1B6FE0; font-weight: 500;}
.h1 {font-family: 'Space Grotesk', sans-serif; font-weight: 700; letter-spacing: -0.5px;
  color: #0B2A5B; font-size: 34px; line-height: 1.15; margin: 2px 0 4px 0;}
.h2 {font-family: 'Space Grotesk', sans-serif; font-weight: 700; letter-spacing: -0.4px;
  color: #0B2A5B; font-size: 22px; margin: 2px 0 2px 0;}
.h3 {font-family: 'Space Grotesk', sans-serif; font-weight: 700; letter-spacing: -0.3px;
  color: #0B2A5B; font-size: 16.5px;}
.sub {color: #6A7A93; font-size: 14.5px;}
.note {color: #6A7A93; font-size: 12.5px;}

/* ── top bar ─────────────────────────────────────────────────────────── */
.topbar {display: flex; justify-content: space-between; align-items: center;
  padding: 4px 2px 16px 2px;}
.brand {display: flex; align-items: center; gap: 11px;}
.brand-logo {width: 40px; height: 40px; border-radius: 12px; display: flex;
  align-items: center; justify-content: center; font-size: 20px; color: #fff;
  background: linear-gradient(135deg, #0B2A5B 0%, #1B6FE0 85%);
  box-shadow: 0 4px 12px rgba(11,42,91,.25);}
.brand-name {font-family: 'Space Grotesk', sans-serif; font-weight: 700;
  letter-spacing: -0.3px; color: #0B2A5B; font-size: 16px; line-height: 1.15;}
.brand-sub {color: #6A7A93; font-size: 11.5px; letter-spacing: .4px;}
.userchip {display: flex; align-items: center; gap: 10px; background: #fff;
  border: 1px solid #E3ECF8; border-radius: 999px; padding: 5px 14px 5px 6px;
  box-shadow: 0 2px 8px rgba(11,42,91,.06);}
.userchip .uname {color: #0B2A5B; font-weight: 600; font-size: 13px; line-height: 1.2;}
.userchip .urole {color: #6A7A93; font-size: 11px;}

.avt {border-radius: 50%; display: inline-flex; align-items: center;
  justify-content: center; color: #fff; font-weight: 700; flex: none;
  font-family: 'Inter', sans-serif; letter-spacing: .3px;}
.avt-stack {display: inline-flex; align-items: center;}
.avt-stack .avt {margin-left: -8px; border: 2px solid #fff;}
.avt-stack .avt:first-child {margin-left: 0;}
.avt-more {margin-left: -8px; width: 30px; height: 30px; border-radius: 50%;
  background: #EEF3FB; color: #47546B; font-size: 11px; font-weight: 700;
  display: inline-flex; align-items: center; justify-content: center; border: 2px solid #fff;}

/* ── hero ────────────────────────────────────────────────────────────── */
.hero {position: relative; overflow: hidden; border-radius: 22px; color: #fff;
  background: linear-gradient(120deg, #0B2A5B 0%, #1B6FE0 78%, #4EA3FF 100%);
  padding: 30px 36px 28px 36px; margin-bottom: 22px;
  box-shadow: 0 14px 40px rgba(11,42,91,.22);}
.hero .plane {position: absolute; right: -14px; top: -46px; font-size: 190px;
  opacity: .12; transform: rotate(-12deg); pointer-events: none;}
.hero .kicker {color: #BFDBFF;}
.hero h1 {font-family: 'Space Grotesk', sans-serif; font-weight: 700;
  letter-spacing: -0.5px; font-size: 30px; margin: 4px 0 6px 0; color: #fff;}
.hero p {color: #DCEAFF; font-size: 14.5px; max-width: 620px; margin: 0;}

/* ── project cards (boarding pass) ───────────────────────────────────── */
.card {background: #fff; border: 1px solid #E3ECF8; border-radius: 18px; overflow: hidden;
  box-shadow: 0 6px 22px rgba(11,42,91,.07); margin-bottom: 6px;
  transition: transform .16s ease, box-shadow .16s ease;}
.card:hover {transform: translateY(-3px); box-shadow: 0 14px 34px rgba(11,42,91,.13);}
.card-strip {background: linear-gradient(90deg, #EEF5FE 0%, #F7FAFF 100%);
  padding: 10px 18px; display: flex; justify-content: space-between; align-items: center;}
.card-code {font-family: 'Space Grotesk', sans-serif; font-weight: 700;
  letter-spacing: 2px; color: #0B2A5B; font-size: 12.5px;}
.badge {background: #fff; border: 1px solid #DCE7F5; color: #1B6FE0; border-radius: 999px;
  font-size: 11px; font-weight: 600; padding: 3px 11px; letter-spacing: .2px;}
.card-body {padding: 15px 18px 13px 18px;}
.card-title {font-family: 'Space Grotesk', sans-serif; font-weight: 700;
  letter-spacing: -0.3px; color: #0B2A5B; font-size: 18px; margin-bottom: 5px;}
.card-desc {color: #47546B; font-size: 13.5px; line-height: 1.55; margin-bottom: 12px;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;}
.card-meta {display: flex; align-items: center; gap: 14px; color: #6A7A93; font-size: 12.5px;}
.card-foot {border-top: 2px dashed #DCE7F5; padding: 10px 18px; display: flex;
  justify-content: space-between; align-items: center;}
.card-lead {color: #47546B; font-size: 12.5px; font-weight: 600;}
.barcode {width: 68px; height: 20px; opacity: .25; border-radius: 2px;
  background: repeating-linear-gradient(90deg, #0B2A5B 0 2px, transparent 2px 4px,
    #0B2A5B 4px 7px, transparent 7px 9px, #0B2A5B 9px 10px, transparent 10px 13px);}

/* ── workspace ───────────────────────────────────────────────────────── */
.ws-head {background: #fff; border: 1px solid #E3ECF8; border-radius: 18px;
  padding: 18px 22px; margin-bottom: 14px; box-shadow: 0 6px 22px rgba(11,42,91,.07);}
.ws-title {font-family: 'Space Grotesk', sans-serif; font-weight: 700;
  letter-spacing: -0.4px; color: #0B2A5B; font-size: 24px;}
.ws-desc {color: #47546B; font-size: 13.5px; margin-top: 4px; line-height: 1.55;}

/* tabs */
div[data-baseweb="tab-list"] {gap: 10px; border-bottom: 1px solid #E3ECF8;}
button[data-baseweb="tab"] {padding: 9px 6px !important; background: transparent !important;}
button[data-baseweb="tab"] p {font-family: 'Inter', sans-serif !important;
  font-weight: 600 !important; font-size: 14.5px !important; color: #6A7A93;}
button[data-baseweb="tab"][aria-selected="true"] p {color: #0B2A5B;}
div[data-baseweb="tab-highlight"] {background: #1B6FE0; height: 3px; border-radius: 3px 3px 0 0;}
div[data-baseweb="tab-border"] {background: #E3ECF8;}

/* channel pills (styled radio) */
div[role="radiogroup"] {gap: 6px;}
div[role="radiogroup"] label {background: #F2F7FE; border: 1px solid #E3ECF8;
  border-radius: 999px; padding: 5px 14px; margin: 0 !important; transition: all .14s ease;}
div[role="radiogroup"] label:hover {border-color: #1B6FE0;}
div[role="radiogroup"] label > div > div > div:first-child {display: none;}
div[role="radiogroup"] label p {font-weight: 600; font-size: 13px; color: #47546B;}
div[role="radiogroup"] label[data-selected="true"] {background: #0B2A5B; border-color: #0B2A5B;
  box-shadow: 0 3px 10px rgba(11,42,91,.25);}
div[role="radiogroup"] label[data-selected="true"] p {color: #fff;}

/* chat */
.feed {background: #fff; border: 1px solid #E3ECF8; border-radius: 16px;
  padding: 8px 6px; margin-top: 10px; box-shadow: 0 4px 16px rgba(11,42,91,.05);}
.daysep {display: flex; align-items: center; gap: 12px; margin: 10px 8px;}
.daysep hr {flex: 1; border: none; border-top: 1px solid #EAF1FA; margin: 0;}
.daysep span {color: #6A7A93; font-size: 11px; font-weight: 700; letter-spacing: 1.2px;
  text-transform: uppercase;}
.msg {display: flex; gap: 11px; padding: 9px 12px; border-radius: 12px;
  transition: background .12s ease;}
.msg:hover {background: #F7FAFE;}
.msg .mhead {display: flex; align-items: baseline; gap: 8px;}
.msg .mname {color: #0B2A5B; font-weight: 700; font-size: 13.5px;}
.msg .myou {color: #1B6FE0; font-size: 11px; font-weight: 600;}
.msg .mtime {color: #98A5BB; font-size: 11.5px;}
.msg .mtext {color: #47546B; font-size: 14px; line-height: 1.5; margin-top: 1px;}

/* files */
.frow {display: flex; align-items: center; gap: 13px; background: #fff;
  border: 1px solid #E3ECF8; border-radius: 14px; padding: 11px 16px; margin-bottom: 7px;
  transition: transform .14s ease, box-shadow .14s ease;}
.frow:hover {transform: translateY(-1px); box-shadow: 0 6px 16px rgba(11,42,91,.09);}
.frow .ficon {font-size: 22px;}
.frow .fname {color: #0B2A5B; font-weight: 600; font-size: 14px;}
.frow .fmeta {color: #6A7A93; font-size: 12px; margin-top: 1px;}

/* people */
.prow {display: flex; align-items: center; gap: 12px; background: #fff;
  border: 1px solid #E3ECF8; border-radius: 14px; padding: 11px 16px; margin-bottom: 7px;}
.prow .pname {color: #0B2A5B; font-weight: 600; font-size: 14px;}
.prow .pmeta {color: #6A7A93; font-size: 12px;}
.tag-owner {background: #EAF2FE; color: #155ABF; border-radius: 999px; font-size: 10.5px;
  font-weight: 700; padding: 2px 9px; letter-spacing: .3px;}

/* torre (AI) */
.torre-hero {background: linear-gradient(135deg, #F3F8FF 0%, #EAF2FE 100%);
  border: 1px solid #D8E6F9; border-radius: 18px; padding: 18px 22px; margin-bottom: 14px;}
.torre-chip {display: inline-flex; align-items: center; gap: 6px;
  background: linear-gradient(135deg, #0B2A5B, #1B6FE0); color: #fff; border-radius: 999px;
  font-size: 11px; font-weight: 700; padding: 4px 12px; letter-spacing: .5px;}
.torre-sum {color: #33415C; font-size: 14.5px; line-height: 1.7; margin-top: 10px;}
.stat {background: #fff; border: 1px solid #E3ECF8; border-radius: 14px; padding: 13px 16px;
  box-shadow: 0 4px 14px rgba(11,42,91,.05); height: 100%;}
.stat .sl {color: #6A7A93; font-size: 12px; margin-bottom: 3px;}
.stat .sv {color: #0B2A5B; font-weight: 700; font-size: 19px;
  font-family: 'Space Grotesk', sans-serif; letter-spacing: -0.3px;}
.stat .sn {color: #98A5BB; font-size: 11.5px; margin-top: 2px;}
.insight {display: flex; gap: 10px; align-items: flex-start; background: #fff;
  border: 1px solid #E3ECF8; border-radius: 12px; padding: 10px 14px; margin-bottom: 7px;
  color: #47546B; font-size: 13.5px; line-height: 1.5;}
.avt-torre {background: linear-gradient(135deg, #0B2A5B, #1B6FE0) !important;}

/* objectives checklist */
.pbar {background: #E3EDFB; border-radius: 999px; height: 10px; overflow: hidden;}
.pbar .pfill {height: 10px; background: linear-gradient(90deg, #1B6FE0, #4EA3FF);
  border-radius: 999px; transition: width .3s ease;}
.obj {display: flex; align-items: center; gap: 10px; background: #fff;
  border: 1px solid #E3ECF8; border-radius: 12px; padding: 9px 14px;}
.obj .otitle {color: #0B2A5B; font-weight: 600; font-size: 14px;}
.obj.done {background: #FAFCFE;}
.obj.done .otitle {color: #98A5BB; text-decoration: line-through; font-weight: 500;}
.opill {border-radius: 999px; font-size: 10.5px; font-weight: 700; padding: 2px 9px;
  letter-spacing: .3px;}
.op-pendente {background: #F1F3F7; color: #6A7A93;}
.op-andamento {background: #EAF2FE; color: #155ABF;}
.op-concluido {background: #E8F3EC; color: #1E7A46;}

/* meetings */
.meet-card {display: flex; gap: 16px; align-items: center; background: #fff;
  border: 1px solid #E3ECF8; border-radius: 16px; padding: 13px 17px;
  box-shadow: 0 4px 16px rgba(11,42,91,.06);
  transition: transform .14s ease, box-shadow .14s ease;}
.meet-card:hover {transform: translateY(-1px); box-shadow: 0 8px 22px rgba(11,42,91,.10);}
.meet-card.past {opacity: .62;}
.mdate {width: 58px; min-width: 58px; text-align: center; background: #F2F7FE;
  border: 1px solid #E3ECF8; border-radius: 12px; padding: 8px 0 6px 0;}
.mdate .md {font-family: 'Space Grotesk', sans-serif; font-weight: 700; font-size: 21px;
  color: #0B2A5B; line-height: 1;}
.mdate .mm {font-size: 10.5px; color: #1B6FE0; font-weight: 700; text-transform: uppercase;
  letter-spacing: 1.2px; margin-top: 2px;}
.meetlink {display: inline-block; background: #EAF2FE; color: #155ABF; border-radius: 999px;
  font-size: 12px; font-weight: 700; padding: 4px 13px; text-decoration: none;
  transition: all .14s ease;}
.meetlink:hover {background: #1B6FE0; color: #fff;}
.torre-tag {display: inline-block; background: #F1EEFB; color: #5B4AA7; border-radius: 999px;
  font-size: 11px; font-weight: 700; padding: 3px 10px;}

/* connectors */
.conn {background: #fff; border: 1px solid #E3ECF8; border-radius: 16px; padding: 16px 18px;
  box-shadow: 0 5px 18px rgba(11,42,91,.06); height: 100%;
  transition: transform .15s ease, box-shadow .15s ease;}
.conn:hover {transform: translateY(-2px); box-shadow: 0 10px 26px rgba(11,42,91,.11);}
.conn .chead {display: flex; align-items: center; gap: 12px; margin-bottom: 8px;}
.conn .cicon {width: 44px; height: 44px; min-width: 44px; border-radius: 12px;
  background: #F2F7FE; border: 1px solid #E3ECF8; display: flex; align-items: center;
  justify-content: center; font-size: 21px;}
.conn .cname {color: #0B2A5B; font-weight: 700; font-size: 15px;
  font-family: 'Space Grotesk', sans-serif; letter-spacing: -0.2px;}
.conn .cdesc {color: #6A7A93; font-size: 12.5px; line-height: 1.5; margin-bottom: 4px;}
.cstat {border-radius: 999px; font-size: 10.5px; font-weight: 700; padding: 3px 10px;
  letter-spacing: .3px; white-space: nowrap;}
.cs-on {background: #E8F3EC; color: #1E7A46;}
.cs-off {background: #F1F3F7; color: #6A7A93;}
.cs-warn {background: #FFF3CE; color: #6B5400;}
.cs-ready {background: #EAF2FE; color: #155ABF;}

/* ata (meeting minutes) */
.ata {background: linear-gradient(135deg, #F7FAFF 0%, #F0F6FE 100%);
  border: 1px solid #DCE7F5; border-radius: 14px; padding: 14px 18px; margin-top: 4px;}
.ata .atitle {color: #0B2A5B; font-weight: 700; font-size: 13px;
  font-family: 'Space Grotesk', sans-serif; letter-spacing: .8px; text-transform: uppercase;
  margin: 10px 0 4px 0;}
.ata .atitle:first-child {margin-top: 0;}
.ata p, .ata li {color: #47546B; font-size: 13.5px; line-height: 1.55; margin: 2px 0;}
.ata ul {margin: 2px 0 4px 0; padding-left: 20px;}

/* connectors */
.conn {background: #fff; border: 1px solid #E3ECF8; border-radius: 16px; padding: 16px 18px;
  box-shadow: 0 5px 18px rgba(11,42,91,.06); margin-bottom: 6px;
  transition: transform .15s ease, box-shadow .15s ease;}
.conn:hover {transform: translateY(-2px); box-shadow: 0 10px 26px rgba(11,42,91,.11);}
.conn .chead {display: flex; align-items: center; gap: 12px;}
.cicon {width: 44px; height: 44px; min-width: 44px; border-radius: 12px; background: #F2F7FE;
  border: 1px solid #E3ECF8; display: flex; align-items: center; justify-content: center;
  font-size: 22px;}
.cicon.hero {background: linear-gradient(135deg, #0B2A5B, #1B6FE0); border: none;}
.cname {font-family: 'Space Grotesk', sans-serif; font-weight: 700; color: #0B2A5B;
  font-size: 15.5px;}
.cdesc {color: #6A7A93; font-size: 12.5px; line-height: 1.5; margin-top: 8px;}
.cdetail {color: #155ABF; font-size: 12px; font-weight: 600; margin-top: 6px;}
.cstat {border-radius: 999px; font-size: 10.5px; font-weight: 700; padding: 3px 10px;
  letter-spacing: .3px; white-space: nowrap;}
.cs-on {background: #E8F3EC; color: #1E7A46;}
.cs-off {background: #F1F3F7; color: #6A7A93;}
.cs-warn {background: #FFF3CE; color: #6B5400;}
.cs-ready {background: #EAF2FE; color: #155ABF;}

/* misc */
.empty {border: 2px dashed #DCE7F5; border-radius: 18px; padding: 40px; text-align: center;
  color: #6A7A93; font-size: 14px; margin: 10px 0; background: #FDFEFF;}
.empty .big {font-size: 36px; margin-bottom: 8px;}
.panel {background: #fff; border: 1px solid #E3ECF8; border-radius: 18px;
  padding: 18px 20px; box-shadow: 0 6px 22px rgba(11,42,91,.07);}
hr {border-color: #EAF1FA;}
div[data-testid="stExpander"] {border: 1px solid #E3ECF8; border-radius: 14px;
  background: #fff; box-shadow: 0 3px 12px rgba(11,42,91,.05);}
div[data-testid="stExpander"] summary p {font-weight: 600; color: #0B2A5B;}
</style>
"""

# ─────────────────────────────────────────────────────────────────────────────
# Seed data (fictional)
# ─────────────────────────────────────────────────────────────────────────────

def _msg(author, text, hours_ago):
    return {"author": author, "text": text,
            "ts": datetime.now() - timedelta(hours=hours_ago)}




def seed_state():
    ss = st.session_state
    ss.pcounter = 3
    ss.view = "home"
    ss.projects = [
        {
            "id": "AZ-001",
            "title": "Pacotes Nordeste Verão 2027",
            "vertical": "Azul Viagens",
            "desc": ("Negociação de tarifas e bloqueio de quartos com a rede Mar Azul "
                     "Hotéis & Resorts para os pacotes de verão. Tudo do projeto vive aqui: "
                     "arquivos, conversas e decisões."),
            "created_by": "Fernanda Rocha",
            "created_at": datetime.now() - timedelta(days=5),
            "collaborators": ["Fernanda Rocha", "Marina Costa", "Carlos Menezes", "Pedro Sanches"],
            "channels": {
                "geral": [
                    _msg("Fernanda Rocha",
                         "Bem-vindos ao projeto! 🛫 Aqui vamos concentrar a negociação com a "
                         "rede Mar Azul e o desenho dos pacotes de verão.", 52),
                    _msg("Marina Costa",
                         "Cheguei! Puxei os aprendizados das campanhas de verão passadas — "
                         "subo a análise ainda hoje aqui no projeto.", 49),
                    _msg("Carlos Menezes",
                         "Atenção: a Logística também está conversando com o grupo Mar Azul "
                         "(armazenagem no litoral). Vale unificarmos a frente de negociação.", 26),
                    _msg("Fernanda Rocha",
                         "Boa, Carlos! Vamos alinhar antes de qualquer assinatura. Marina, "
                         "consegue trazer os dados de elasticidade pra essa conversa?", 25),
                    _msg("Marina Costa",
                         "Consigo sim — e sugiro incluirmos cláusula de co-marketing no "
                         "contrato. Rascunho na planilha de tarifas, aba 3. 📊", 3),
                ],
                "decisões": [
                    _msg("Fernanda Rocha",
                         "✅ Decidido: nenhuma assinatura com o grupo Mar Azul antes do "
                         "alinhamento entre Viagens e Logística.", 24),
                ],
            },
            "files": [
                {"name": "briefing-pacotes-nordeste-2027.pdf", "size": 2_400_000,
                 "by": "Fernanda Rocha", "ts": datetime.now() - timedelta(days=5)},
                {"name": "planilha-tarifas-v3.xlsx", "size": 830_000,
                 "by": "Marina Costa", "ts": datetime.now() - timedelta(days=1)},
                {"name": "benchmark-campanhas-verao.pptx", "size": 5_100_000,
                 "by": "Pedro Sanches", "ts": datetime.now() - timedelta(hours=20)},
            ],
            "objectives": [
                {"id": 1, "title": "Levantar aprendizados das campanhas de verão passadas",
                 "owner": "Marina Costa", "status": "concluído"},
                {"id": 2, "title": "Unificar a frente de negociação com a Logística",
                 "owner": "Fernanda Rocha", "status": "em andamento"},
                {"id": 3, "title": "Incluir cláusula de co-marketing na minuta do contrato",
                 "owner": "Marina Costa", "status": "em andamento"},
                {"id": 4, "title": "Fechar tarifas e bloqueio de quartos com a Mar Azul",
                 "owner": "Fernanda Rocha", "status": "pendente"},
                {"id": 5, "title": "Definir metas de ocupação por praça",
                 "owner": "Carlos Menezes", "status": "pendente"},
            ],
            "meetings": [
                {"id": "M-01", "title": "Kickoff com a rede Mar Azul Hotéis",
                 "when": (datetime.now() - timedelta(days=2)).replace(hour=10, minute=0,
                                                                      second=0, microsecond=0),
                 "attendees": ["Fernanda Rocha", "Marina Costa", "Carlos Menezes"],
                 "link": "meet.google.com/kck-mrzl-001", "ai": True,
                 "created_by": "Fernanda Rocha"},
                {"id": "M-02", "title": "Frente única Mar Azul — alinhamento Viagens × Logística",
                 "when": (datetime.now() + timedelta(days=2)).replace(hour=14, minute=0,
                                                                      second=0, microsecond=0),
                 "attendees": ["Fernanda Rocha", "Carlos Menezes", "Marina Costa"],
                 "link": "meet.google.com/azu-mrzl-027", "ai": True,
                 "created_by": "Fernanda Rocha"},
            ],
            "torre_chat": [],
            "connectors": {
                **default_connectors(),
                "slack": {"connected": True, "detail": "azul-viagens.slack.com"},
                "gdrive": {"connected": True, "detail": "Pasta • Pacotes Verão 2027"},
            },
        },
        {
            "id": "AZ-002",
            "title": "Clube Azul Agências Parceiras",
            "vertical": "Azul Viagens",
            "desc": ("Clube de vantagens para agências parceiras: pontos por venda, tiers "
                     "de benefícios e mídia cooperada."),
            "created_by": "Fernanda Rocha",
            "created_at": datetime.now() - timedelta(days=2),
            "collaborators": ["Fernanda Rocha", "Juliana Prado"],
            "channels": {
                "geral": [
                    _msg("Fernanda Rocha",
                         "Projeto no ar! Primeira missão: mapear o que as agências mais "
                         "valorizam além de comissão. 🎯", 30),
                    _msg("Juliana Prado",
                         "Tenho a pesquisa de trade do ano passado — resumo os top 5 "
                         "benefícios pedidos e posto aqui.", 6),
                ],
            },
            "files": [
                {"name": "proposta-clube-agencias.pptx", "size": 3_700_000,
                 "by": "Fernanda Rocha", "ts": datetime.now() - timedelta(days=2)},
            ],
            "objectives": [
                {"id": 1, "title": "Mapear os benefícios mais valorizados pelas agências",
                 "owner": "Juliana Prado", "status": "em andamento"},
                {"id": 2, "title": "Definir tiers e mecânica de pontos do clube",
                 "owner": "Fernanda Rocha", "status": "pendente"},
            ],
            "meetings": [],
            "torre_chat": [],
            "connectors": default_connectors(),
        },
    ]
    # Seed one Torre exchange so the assistant's value shows at first glance
    p0 = ss.projects[0]
    q0 = "O que já foi falado sobre co-marketing?"
    t0 = datetime.now() - timedelta(hours=1)
    p0["torre_chat"] = [
        {"who": "user", "author": "Fernanda Rocha", "text": q0, "ts": t0},
        {"who": "torre", "text": torre_answer(p0, q0), "ts": t0},
    ]


def get_project(pid):
    return next((p for p in st.session_state.projects if p["id"] == pid), None)


# ─────────────────────────────────────────────────────────────────────────────
# Torre engine — deterministic, reads real project state. (Generative AI will
# replace the answer composer later; the data plumbing stays the same.)
# ─────────────────────────────────────────────────────────────────────────────

OBJ_STATUS = ["pendente", "em andamento", "concluído"]
OBJ_GLYPH = {"pendente": "○", "em andamento": "◐", "concluído": "✓"}
STOPWORDS_Q = set(norm(w) for w in """que quem qual quais como onde quando por para com
sobre este esta isso aquele aquela voce tem esta estao foi ser mais menos muito alguma
algum projeto torre pode consegue mostra mostre fala diga liste lista todos todas ja
aqui esse essa nesse nessa deste desta""".split())


def all_messages(p):
    for ch, msgs in p["channels"].items():
        for m in msgs:
            yield ch, m


def last_message(p):
    items = sorted(all_messages(p), key=lambda x: x[1]["ts"])
    return items[-1] if items else None


def next_meeting(p):
    future = [m for m in p.get("meetings", []) if m["when"] >= datetime.now()]
    return min(future, key=lambda m: m["when"]) if future else None


def obj_progress(p):
    objs = p.get("objectives", [])
    done = [o for o in objs if o["status"] == "concluído"]
    pct = round(100 * len(done) / len(objs)) if objs else 0
    return objs, done, pct


def project_digest(p):
    """One-paragraph overview composed from live project state."""
    msgs = sum(len(v) for v in p["channels"].values())
    objs, done, pct = obj_progress(p)
    parts = [f"O {p['title']} está com {len(p['collaborators'])} "
             f"pessoa{'s' if len(p['collaborators']) != 1 else ''} a bordo, "
             f"{msgs} mensagens em {len(p['channels'])} "
             f"cana{'is' if len(p['channels']) != 1 else 'l'} e "
             f"{len(p['files'])} arquivo{'s' if len(p['files']) != 1 else ''}."]
    if objs:
        andamento = sum(1 for o in objs if o["status"] == "em andamento")
        parts.append(f"O checklist está {pct}% concluído ({len(done)} de {len(objs)} "
                     f"objetivos{f', {andamento} em andamento' if andamento else ''}).")
    else:
        parts.append("O checklist ainda não tem objetivos definidos.")
    nm = next_meeting(p)
    if nm:
        parts.append(f"Próxima reunião: “{nm['title']}” {day_label(nm['when']).lower()} "
                     f"às {nm['when'].strftime('%H:%M')}, no Google Meet.")
    else:
        parts.append("Não há reunião agendada no momento.")
    lm = last_message(p)
    if lm:
        ch, m = lm
        parts.append(f"Última conversa ({day_label(m['ts']).lower()}, #{ch}): "
                     f"{m['author']}: “{m['text'][:110]}{'…' if len(m['text']) > 110 else ''}”")
    return " ".join(parts)


def torre_insights(p):
    """Rule-based observations shown in the overview. Max 3."""
    out = []
    objs, done, pct = obj_progress(p)
    decisions = p["channels"].get("decisões", [])
    if objs and pct == 100:
        out.append(("🏁", "Checklist 100% concluído — hora de registrar os aprendizados e celebrar com o time."))
    if not next_meeting(p) and objs and pct < 100:
        out.append(("📅", "Há objetivos em aberto e nenhuma reunião marcada — considere agendar um checkpoint na aba Reuniões."))
    if not objs:
        out.append(("🎯", "Defina os primeiros objetivos na aba Objetivos para o time enxergar o rumo do projeto."))
    pend = [o for o in objs if o["status"] == "pendente"]
    if len(pend) >= 3:
        out.append(("⚠️", f"{len(pend)} objetivos ainda não começaram — vale priorizar ou redistribuir."))
    if not decisions:
        out.append(("📌", "Nenhuma decisão registrada em #decisões — decisões escritas evitam retrabalho."))
    if not p["files"]:
        out.append(("📁", "O projeto ainda não tem arquivos — suba o briefing para dar contexto a quem chega."))
    lm = last_message(p)
    if lm and (datetime.now() - lm[1]["ts"]) > timedelta(days=2):
        out.append(("💤", f"Sem novas mensagens desde {day_label(lm[1]['ts']).lower()} — que tal um update no #geral?"))
    return out[:3]


def _fmt_msg_hit(ch, m):
    return (f"— {m['author']}, em #{ch} ({day_label(m['ts']).lower()} "
            f"{m['ts'].strftime('%H:%M')}): “{m['text']}”")


def torre_answer(p, q):
    """Deterministic answer composer over live project data."""
    n = norm(q)
    toks = set(re.findall(r"[a-z0-9]{2,}", n))

    def has(*subs):
        return any(s in n for s in subs)

    # greetings / help
    if toks & {"oi", "ola", "ajuda", "help"} or has("bom dia", "boa tarde", "boa noite",
                                                    "o que voce faz", "quem e voce"):
        return ("Olá! Sou a Torre deste projeto. 🛰 Acompanho tudo o que acontece por aqui e "
                "posso responder, por exemplo:\n"
                "• “Me dá um resumo do projeto”\n"
                "• “O que está pendente no checklist?”\n"
                "• “Quando é a próxima reunião?”\n"
                "• “O que já foi falado sobre tarifas?”\n"
                "• “Quais arquivos temos?”")

    # summary
    if has("resum", "status", "acontecendo", "novidade", "visao geral", "overview", "situacao"):
        return project_digest(p)

    # files
    if has("arquiv", "documento", "planilha", "apresentac", "briefing", "anexo"):
        if not p["files"]:
            return "Ainda não há arquivos no projeto. Você pode subir na aba Arquivos. 📁"
        rows = "\n".join(f"• {file_icon(f['name'])} {f['name']} — {f['by']}, "
                         f"{day_label(f['ts']).lower()}" for f in p["files"][:6])
        return f"O projeto tem {len(p['files'])} arquivo(s):\n{rows}"

    # people
    if (has("pessoa", "colaborador", "equipe", "a bordo", "quem criou", "quem faz parte")
            or ("time" in toks and not has("timeline"))
            or ("quem" in toks and not has("falou", "disse", "mencionou", "escreveu"))):
        rows = "\n".join(
            f"• {name} — {PEOPLE.get(name, {'title': 'Convidado(a) externo(a)', 'area': ''})['title']}"
            + (f" · {PEOPLE[name]['area']}" if name in PEOPLE else "")
            for name in p["collaborators"])
        return (f"{len(p['collaborators'])} pessoa(s) a bordo (criado por {p['created_by']}):\n{rows}")

    # objectives / checklist
    if has("objetivo", "checklist", "pendente", "progresso", "meta", "tarefa", "andamento",
           "concluid", "falta"):
        objs, done, pct = obj_progress(p)
        if not objs:
            return ("O checklist ainda está vazio. Adicione os primeiros objetivos na aba "
                    "Objetivos. 🎯")
        open_rows = "\n".join(f"• {OBJ_GLYPH[o['status']]} {o['title']} "
                              f"({o['status']}{' · ' + o['owner'] if o.get('owner') else ''})"
                              for o in objs if o["status"] != "concluído")
        done_n = len(done)
        txt = f"O checklist está {pct}% concluído — {done_n} de {len(objs)} objetivos. "
        txt += f"Em aberto:\n{open_rows}" if open_rows else "Tudo concluído! 🏁"
        return txt

    # meetings
    if has("reuni", "meet", "agenda", "marcad", "call", "encontro"):
        meets = sorted(p.get("meetings", []), key=lambda m: m["when"])
        nm = next_meeting(p)
        if nm:
            att = ", ".join(nm["attendees"][:4]) + ("…" if len(nm["attendees"]) > 4 else "")
            extra = "\n🤖 A Torre estará na chamada para resumir (em breve)." if nm.get("ai") else ""
            return (f"A próxima reunião é “{nm['title']}”, {day_label(nm['when']).lower()} às "
                    f"{nm['when'].strftime('%H:%M')} — {nm['link']}\nParticipantes: {att}.{extra}")
        if meets:
            return "Não há reuniões futuras — a última já aconteceu. Que tal agendar a próxima na aba Reuniões? 📹"
        return "Nenhuma reunião agendada ainda. Crie a primeira na aba Reuniões. 📹"

    # decisions
    if has("decis"):
        dec = p["channels"].get("decisões", [])
        if not dec:
            return "Nenhuma decisão registrada em #decisões por enquanto."
        rows = "\n".join(_fmt_msg_hit("decisões", m) for m in dec[-3:])
        return f"Últimas decisões registradas:\n{rows}"

    # integrations
    if has("conectad", "conexo", "conexao", "integra", "workspace") or "slack" in toks:
        names = {cid: name for cid, _i, name, *_ in CONNECTORS}
        tools = [(names[cid], c["detail"]) for cid, c in p.get("connectors", {}).items()
                 if c["connected"]]
        if tools:
            rows = "\n".join(f"• {n} — {d}" for n, d in tools)
            return (f"Este projeto tem {len(tools)} ferramenta(s) conectada(s):\n{rows}\n"
                    "Você gerencia tudo na aba Conexões. 🔌")
        return ("Nenhuma ferramenta conectada a este projeto ainda — dá para ligar Slack, "
                "Drive, Agenda e mais na aba Conexões. 🔌")

    # content search across messages, files and objectives
    terms = [t for t in toks if len(t) >= 4 and t not in STOPWORDS_Q]
    if terms:
        msg_hits = [(ch, m) for ch, m in all_messages(p)
                    if any(t in norm(m["text"]) for t in terms)]
        file_hits = [f for f in p["files"] if any(t in norm(f["name"]) for t in terms)]
        obj_hits = [o for o in p.get("objectives", [])
                    if any(t in norm(o["title"]) for t in terms)]
        if msg_hits or file_hits or obj_hits:
            parts = []
            if msg_hits:
                shown = "\n".join(_fmt_msg_hit(ch, m) for ch, m in msg_hits[-3:])
                parts.append(f"Encontrei isto nas conversas:\n{shown}")
            if file_hits:
                parts.append("Arquivos relacionados: " +
                             ", ".join(f["name"] for f in file_hits[:3]))
            if obj_hits:
                parts.append("No checklist: " +
                             "; ".join(f"{OBJ_GLYPH[o['status']]} {o['title']} ({o['status']})"
                                       for o in obj_hits[:3]))
            return "\n\n".join(parts)

    return ("Ainda não sei responder isso — nesta etapa eu leio as conversas, arquivos, "
            "objetivos e reuniões do projeto. Experimente:\n"
            "• “Resumo do projeto”\n• “O que está pendente?”\n"
            "• “Próxima reunião?”\n• “O que falaram sobre <assunto>?”")


# ─────────────────────────────────────────────────────────────────────────────
# Claude (real AI) — used when a key is available; deterministic engine above
# is the automatic fallback, so the product never breaks without it.
# ─────────────────────────────────────────────────────────────────────────────

def get_api_key():
    k = st.session_state.get("claude_key")
    if k:
        return k
    try:
        if "ANTHROPIC_API_KEY" in st.secrets:
            return st.secrets["ANTHROPIC_API_KEY"]
    except Exception:
        pass
    return os.environ.get("ANTHROPIC_API_KEY")


def claude_status():
    """(state, label) → off | ready | on | warn."""
    if not get_api_key():
        return "off", "não conectado"
    ok = st.session_state.get("claude_ok")
    if ok is True:
        return "on", "ativo"
    if ok is False:
        return "warn", "falha na última chamada — regras locais em uso"
    return "ready", "chave configurada"


def _client():
    import anthropic
    return anthropic.Anthropic(api_key=get_api_key(), timeout=30.0, max_retries=1)


def build_context(p):
    """Compact, capped text snapshot of the whole project for prompting."""
    L = [f"PROJETO {p['id']} — {p['title']} (vertical {p['vertical']})",
         f"Hoje é {datetime.now().strftime('%d/%m/%Y %H:%M')}.",
         f"Descrição: {p['desc'][:400]}",
         f"Criado por {p['created_by']}. Pessoas a bordo: " + ", ".join(
             f"{n} ({PEOPLE[n]['title']})" if n in PEOPLE else f"{n} (convidado externo)"
             for n in p["collaborators"])]
    for ch, msgs in p["channels"].items():
        L.append(f"\nCANAL #{ch} ({len(msgs)} mensagens, mais recentes):")
        for m in msgs[-20:]:
            L.append(f"- [{day_label(m['ts'])} {m['ts'].strftime('%H:%M')}] "
                     f"{m['author']}: {m['text'][:240]}")
    L.append(f"\nARQUIVOS ({len(p['files'])}):")
    for f in p["files"][:12]:
        L.append(f"- {f['name']} ({fmt_size(f['size'])}, por {f['by']}, {day_label(f['ts'])})")
    objs, done, pct = obj_progress(p)
    L.append(f"\nCHECKLIST DE OBJETIVOS ({pct}% concluído):")
    for o in objs:
        L.append(f"- [{o['status']}] {o['title']}"
                 + (f" (dono: {o['owner']})" if o.get("owner") else " (sem dono)"))
    L.append(f"\nREUNIÕES:")
    for m in sorted(p.get("meetings", []), key=lambda x: x["when"])[-8:]:
        mstate = "já realizada" if m["when"] < datetime.now() else "agendada"
        L.append(f"- {m['title']} — {m['when'].strftime('%d/%m %H:%M')} ({mstate}), "
                 f"participantes: {', '.join(m['attendees'])}")
    names = {cid: name for cid, _i, name, *_ in CONNECTORS}
    tools = [f"{names[cid]} ({c['detail']})" for cid, c in p.get("connectors", {}).items()
             if c["connected"]]
    L.append("\nFERRAMENTAS CONECTADAS AO PROJETO: "
             + (", ".join(tools) if tools else "nenhuma ainda (aba Conexões)"))
    return "\n".join(L)[:9000]


TORRE_SYSTEM = (
    "Você é a Torre, a assistente de IA de um espaço de projetos chamado 'Torre de Controle "
    "da Marca' (protótipo acadêmico inspirado na Azul; todos os dados são fictícios). Você "
    "vive dentro de UM projeto e conhece tudo o que acontece nele pelo contexto abaixo.\n"
    "Regras: responda sempre em português do Brasil, tom caloroso e direto, no máximo ~120 "
    "palavras, use • para listas. Baseie-se EXCLUSIVAMENTE no contexto; se a informação não "
    "estiver lá, diga isso com naturalidade e sugira onde registrá-la no projeto. Nunca "
    "invente pessoas, decisões, datas ou arquivos.\n\n<contexto_do_projeto>\n{ctx}\n"
    "</contexto_do_projeto>")


def claude_chat(p, question):
    history = [{"role": "assistant" if m["who"] == "torre" else "user",
                "content": m["text"]} for m in p["torre_chat"][-10:]]
    history.append({"role": "user", "content": question})
    msg = _client().messages.create(
        model=CLAUDE_MODEL, max_tokens=700,
        system=TORRE_SYSTEM.format(ctx=build_context(p)),
        messages=history)
    out = "".join(b.text for b in msg.content if b.type == "text").strip()
    if not out:
        raise ValueError("empty completion")
    return out


OVERVIEW_SCHEMA = {
    "type": "object",
    "properties": {
        "resumo": {"type": "string"},
        "observacoes": {"type": "array", "items": {"type": "string"}},
        "proximo_passo": {"type": "string"},
    },
    "required": ["resumo", "observacoes", "proximo_passo"],
    "additionalProperties": False,
}


def claude_overview(p):
    msg = _client().messages.create(
        model=CLAUDE_MODEL, max_tokens=1000,
        system=TORRE_SYSTEM.format(ctx=build_context(p)),
        output_config={"format": {"type": "json_schema", "schema": OVERVIEW_SCHEMA}},
        messages=[{"role": "user", "content":
                   "Gere a visão executiva deste projeto: 'resumo' (3 a 4 frases sobre "
                   "andamento e clima do projeto), 'observacoes' (exatamente 3 apontamentos "
                   "acionáveis e específicos, citando pessoas/itens reais do contexto) e "
                   "'proximo_passo' (a única coisa mais importante a fazer agora)."}])
    data = json.loads(next(b.text for b in msg.content if b.type == "text"))
    return {"resumo": data["resumo"], "observacoes": data["observacoes"][:3],
            "proximo_passo": data["proximo_passo"],
            "via": "claude", "ts": datetime.now()}


ATA_SCHEMA = {
    "type": "object",
    "properties": {
        "resumo": {"type": "string"},
        "decisoes": {"type": "array", "items": {"type": "string"}},
        "proximos_passos": {"type": "array", "items": {
            "type": "object",
            "properties": {"titulo": {"type": "string"},
                           "dono": {"type": ["string", "null"]}},
            "required": ["titulo", "dono"], "additionalProperties": False}},
    },
    "required": ["resumo", "decisoes", "proximos_passos"],
    "additionalProperties": False,
}


def claude_ata(p, meeting):
    msg = _client().messages.create(
        model=CLAUDE_MODEL, max_tokens=1100,
        system=TORRE_SYSTEM.format(ctx=build_context(p)),
        output_config={"format": {"type": "json_schema", "schema": ATA_SCHEMA}},
        messages=[{"role": "user", "content":
                   f"A reunião “{meeting['title']}” aconteceu em "
                   f"{meeting['when'].strftime('%d/%m às %H:%M')} com "
                   f"{', '.join(meeting['attendees'])}. Não há transcrição neste protótipo: "
                   "gere uma ATA PLAUSÍVEL e totalmente coerente com o contexto do projeto — "
                   "'resumo' (2-3 frases), 'decisoes' (2-3, alinhadas ao que o contexto "
                   "sugere) e 'proximos_passos' (2-4, com 'dono' escolhido entre os "
                   "participantes quando fizer sentido, senão null). Não invente fatos que "
                   "contradigam o contexto."}])
    data = json.loads(next(b.text for b in msg.content if b.type == "text"))
    return {"resumo": data["resumo"], "decisoes": data["decisoes"],
            "proximos_passos": data["proximos_passos"],
            "via": "claude", "ts": datetime.now()}


def fallback_ata(p, meeting):
    """Deterministic ata from live project state."""
    objs = [o for o in p.get("objectives", []) if o["status"] != "concluído"]
    dec = [m["text"] for m in p["channels"].get("decisões", [])][-3:]
    return {
        "resumo": (f"A reunião “{meeting['title']}” reuniu {len(meeting['attendees'])} "
                   f"participante(s) para revisar o andamento do {p['title']}. O grupo revisou "
                   "o checklist do projeto e os pontos em aberto das conversas recentes."),
        "decisoes": dec or ["Seguir com o plano atual e revisar o avanço no próximo checkpoint."],
        "proximos_passos": [{"titulo": o["title"], "dono": o.get("owner")} for o in objs[:4]],
        "via": "local", "ts": datetime.now(),
    }


def ask_torre(p, q):
    now = datetime.now()
    p["torre_chat"].append({"who": "user", "author": CURRENT_USER, "text": q, "ts": now})
    ans, via = None, "local"
    if get_api_key():
        try:
            ans, via = claude_chat(p, q), "claude"
            st.session_state.claude_ok = True
        except Exception:
            st.session_state.claude_ok = False
    if ans is None:
        ans = torre_answer(p, q)
    p["torre_chat"].append({"who": "torre", "text": ans, "ts": now, "via": via})


# ─────────────────────────────────────────────────────────────────────────────
# Shared UI
# ─────────────────────────────────────────────────────────────────────────────

def topbar():
    me = PEOPLE[CURRENT_USER]
    H(f'<div class="topbar">'
      f'<div class="brand"><div class="brand-logo">✈</div>'
      f'<div><div class="brand-name">Torre de Controle da Marca</div>'
      f'<div class="brand-sub">espaço de projetos</div></div></div>'
      f'<div class="userchip">{avatar(CURRENT_USER, 32, 12)}'
      f'<div><div class="uname">{esc(CURRENT_USER)}</div>'
      f'<div class="urole">{esc(me["title"])} · {esc(me["area"])}</div></div></div>'
      f'</div>')


def avatar_stack(names, max_show=5):
    shown = names[:max_show]
    extra = len(names) - len(shown)
    inner = "".join(avatar(n, 30, 11) for n in shown)
    if extra > 0:
        inner += f'<span class="avt-more">+{extra}</span>'
    return f'<span class="avt-stack">{inner}</span>'


# ─────────────────────────────────────────────────────────────────────────────
# Home — project grid + creation
# ─────────────────────────────────────────────────────────────────────────────

def view_home():
    me = PEOPLE[CURRENT_USER]
    H('<div class="hero"><div class="plane">✈</div>'
      '<div class="kicker">Área de projetos</div>'
      '<h1>Um lugar só para cada projeto — arquivos, conversas e pessoas.</h1>'
      '<p>Crie o projeto, embarque os colaboradores e concentre tudo aqui: como uma pasta '
      'de Drive e um servidor de Slack que nasceram juntos.</p></div>')

    with st.expander("➕  Embarcar novo projeto", expanded=not st.session_state.projects):
        with st.form("new_project", clear_on_submit=True):
            c1, c2 = st.columns([2.2, 1])
            title = c1.text_input("Nome do projeto *",
                                  placeholder="ex.: Parceria de milhas com varejo")
            c2.text_input("Vertical", value=me["area"], disabled=True)
            desc = st.text_area("Descrição", height=90,
                                placeholder="Sobre o que é este projeto? (objetivo, parceiros, prazos…)")
            collabs = st.multiselect(
                "Colaboradores", [n for n in PEOPLE if n != CURRENT_USER],
                placeholder="Quem embarca com você?",
                format_func=lambda n: f"{n} — {PEOPLE[n]['area']}")
            ok = st.form_submit_button("Embarcar projeto 🛫", type="primary")
        if ok:
            if not title.strip():
                st.error("Dê um nome ao projeto para embarcar.")
            else:
                pid = f"AZ-{st.session_state.pcounter:03d}"
                st.session_state.pcounter += 1
                st.session_state.projects.insert(0, {
                    "id": pid, "title": title.strip(), "vertical": me["area"],
                    "desc": desc.strip() or "Sem descrição por enquanto.",
                    "created_by": CURRENT_USER, "created_at": datetime.now(),
                    "collaborators": [CURRENT_USER] + collabs,
                    "channels": {"geral": [_msg(
                        CURRENT_USER,
                        f"Bem-vindos ao {title.strip()}! 🛫 Este é o canal geral do projeto.", 0)]},
                    "files": [], "objectives": [], "meetings": [], "torre_chat": [],
                    "connectors": default_connectors(),
                })
                st.toast(f"Projeto {pid} embarcado! 🛫", icon="✈️")
                st.session_state.view = pid
                st.rerun()

    st.write("")
    n = len(st.session_state.projects)
    H(f'<div style="display:flex;justify-content:space-between;align-items:baseline;">'
      f'<span class="h2">Projetos embarcados 🎫</span>'
      f'<span class="note">{n} projeto{"s" if n != 1 else ""} · {esc(me["area"])}</span></div>')
    st.write("")

    if not st.session_state.projects:
        H('<div class="empty"><div class="big">✈️</div>Nenhum projeto ainda.<br>'
          'Crie o primeiro acima — leva menos de um minuto.</div>')
        return

    cols = st.columns(2)
    for i, p in enumerate(st.session_state.projects):
        msgs = sum(len(v) for v in p["channels"].values())
        objs, done, _ = obj_progress(p)
        obj_meta = f'<span>✅ {len(done)}/{len(objs)}</span>' if objs else ""
        conn_n = sum(1 for c in p.get("connectors", {}).values() if c["connected"])
        obj_meta += f'<span>🔌 {conn_n}</span>' if conn_n else ""
        with cols[i % 2]:
            H(f'<div class="card">'
              f'<div class="card-strip"><span class="card-code">✈ {esc(p["id"])}</span>'
              f'<span class="badge">{esc(p["vertical"])}</span></div>'
              f'<div class="card-body">'
              f'<div class="card-title">{esc(p["title"])}</div>'
              f'<div class="card-desc">{esc(p["desc"])}</div>'
              f'<div class="card-meta">{avatar_stack(p["collaborators"])}'
              f'<span>💬 {msgs}</span><span>📎 {len(p["files"])}</span>{obj_meta}</div></div>'
              f'<div class="card-foot"><span class="card-lead">🧭 {esc(p["created_by"])}'
              f' · desde {day_label(p["created_at"]).lower()}</span>'
              f'<span class="barcode"></span></div></div>')
            if st.button("Abrir projeto  →", key=f"open_{p['id']}", use_container_width=True):
                st.session_state.view = p["id"]
                st.rerun()
            st.write("")


# ─────────────────────────────────────────────────────────────────────────────
# Project workspace — chat + files + people
# ─────────────────────────────────────────────────────────────────────────────

def view_project(p):
    c_back, c_head = st.columns([0.6, 5])
    if c_back.button("←  Projetos", key="back"):
        st.session_state.view = "home"
        st.rerun()

    H(f'<div class="ws-head"><div style="display:flex;justify-content:space-between;'
      f'align-items:flex-start;flex-wrap:wrap;gap:10px;">'
      f'<div><span class="kicker">✈ {esc(p["id"])} · {esc(p["vertical"])}</span>'
      f'<div class="ws-title">{esc(p["title"])}</div>'
      f'<div class="ws-desc">{esc(p["desc"])}</div></div>'
      f'<div style="text-align:right;">{avatar_stack(p["collaborators"], 6)}'
      f'<div class="note" style="margin-top:5px;">{len(p["collaborators"])} '
      f'pessoa{"s" if len(p["collaborators"]) != 1 else ""} a bordo · '
      f'criado por {esc(p["created_by"])}</div></div></div></div>')

    for key in ("objectives", "meetings", "torre_chat"):
        p.setdefault(key, [])
    p.setdefault("connectors", default_connectors())

    tab_torre, tab_chat, tab_obj, tab_meet, tab_files, tab_people, tab_conn = st.tabs(
        ["✨  Torre", "💬  Conversas", "✅  Objetivos", "📹  Reuniões",
         "📁  Arquivos", "👥  Pessoas", "🔌  Conexões"])

    # ── Torre (AI overview + project chatbot) ─────────────────────────────
    with tab_torre:
        ov = p.get("ai_overview")
        if ov:
            H(f'<div class="torre-hero">'
              f'<span class="torre-chip">✨ VISÃO DA TORRE · por Claude · '
              f'{ov["ts"].strftime("%H:%M")}</span>'
              f'<div class="torre-sum">{esc(ov["resumo"])}</div>'
              f'<div class="torre-sum" style="margin-top:8px;"><b>🧭 Próximo passo:</b> '
              f'{esc(ov["proximo_passo"])}</div></div>')
        else:
            H(f'<div class="torre-hero">'
              f'<span class="torre-chip">✨ VISÃO DA TORRE · atualizada agora</span>'
              f'<div class="torre-sum">{esc(project_digest(p))}</div></div>')

        objs, done, pct = obj_progress(p)
        msgs_n = sum(len(v) for v in p["channels"].values())
        nm = next_meeting(p)
        s1, s2, s3, s4 = st.columns(4)
        with s1:
            H(f'<div class="stat"><div class="sl">💬 Conversas</div>'
              f'<div class="sv">{msgs_n}</div>'
              f'<div class="sn">{len(p["channels"])} canais</div></div>')
        with s2:
            H(f'<div class="stat"><div class="sl">✅ Checklist</div>'
              f'<div class="sv">{pct}%</div>'
              f'<div class="sn">{len(done)} de {len(objs)} objetivos</div></div>')
        with s3:
            H(f'<div class="stat"><div class="sl">📁 Arquivos</div>'
              f'<div class="sv">{len(p["files"])}</div>'
              f'<div class="sn">no projeto</div></div>')
        with s4:
            when = (f"{day_label(nm['when'])} · {nm['when'].strftime('%H:%M')}"
                    if nm else "—")
            H(f'<div class="stat"><div class="sl">📹 Próxima reunião</div>'
              f'<div class="sv" style="font-size:15px;">{esc(when)}</div>'
              f'<div class="sn">{esc(nm["title"][:34]) + "…" if nm and len(nm["title"]) > 34 else esc(nm["title"]) if nm else "nada agendado"}</div></div>')
        st.write("")

        if ov:
            H('<div class="h3" style="margin-bottom:8px;">Observações da Torre</div>')
            for text in ov["observacoes"]:
                H(f'<div class="insight"><span style="font-size:16px;">✨</span>'
                  f'<span>{esc(text)}</span></div>')
        else:
            insights = torre_insights(p)
            if insights:
                H('<div class="h3" style="margin-bottom:8px;">Observações da Torre</div>')
                for icon, text in insights:
                    H(f'<div class="insight"><span style="font-size:16px;">{icon}</span>'
                      f'<span>{esc(text)}</span></div>')

        if get_api_key():
            ov_lbl = "🔄 Atualizar visão com Claude" if ov else "✨ Gerar visão com Claude"
            bcol, _ = st.columns([2, 4])
            if bcol.button(ov_lbl, key=f"ovbtn_{p['id']}", type="primary",
                           use_container_width=True):
                with st.spinner("Claude está lendo tudo o que aconteceu no projeto…"):
                    try:
                        p["ai_overview"] = claude_overview(p)
                        st.session_state.claude_ok = True
                    except Exception:
                        st.session_state.claude_ok = False
                        st.toast("Não consegui falar com o Claude agora — mantive a visão local.",
                                 icon="⚠️")
                st.rerun()
        else:
            st.caption("✨ Conecte o Claude na página **✨ IA da Torre** para gerar a visão executiva "
                       "e as respostas com IA de verdade.")

        st.divider()
        chat_note = (f"Respostas por **Claude** ({CLAUDE_MODEL}) com base em tudo que acontece "
                     "no projeto — com fallback local automático se a chamada falhar."
                     if get_api_key() else
                     "Sem chave da API nesta sessão: respostas por regras locais sobre os dados "
                     "reais do projeto. Conecte o Claude na página **✨ IA da Torre**.")
        H('<div class="h3">Pergunte à Torre 🛰</div>')
        st.caption(chat_note)

        if p["torre_chat"]:
            feed = ""
            for m in p["torre_chat"]:
                if m["who"] == "torre":
                    src = ("✨ Claude" if m.get("via") == "claude" else "regras locais")
                    who = ('<span class="mname">Torre</span>'
                           f'<span class="myou">{src}</span>')
                    avt = ('<span class="avt avt-torre" style="width:34px;height:34px;'
                           'font-size:14px;">✈</span>')
                else:
                    who = (f'<span class="mname">{esc(m["author"])}</span>'
                           + ('<span class="myou">(você)</span>'
                              if m["author"] == CURRENT_USER else ""))
                    avt = avatar(m["author"], 34, 12)
                body = esc(m["text"]).replace("\n", "<br>")
                feed += (f'<div class="msg">{avt}<div>'
                         f'<div class="mhead">{who}'
                         f'<span class="mtime">{m["ts"].strftime("%H:%M")}</span></div>'
                         f'<div class="mtext">{body}</div></div></div>')
            H(f'<div class="feed">{feed}</div>')
        st.write("")

        q1, q2, q3, q4 = st.columns(4)
        quick = None
        if q1.button("📋 Resumo do projeto", key=f"tq1_{p['id']}", use_container_width=True):
            quick = "Me dá um resumo do projeto"
        if q2.button("✅ O que está pendente?", key=f"tq2_{p['id']}", use_container_width=True):
            quick = "O que está pendente no checklist?"
        if q3.button("📹 Próxima reunião", key=f"tq3_{p['id']}", use_container_width=True):
            quick = "Quando é a próxima reunião?"
        if q4.button("📁 Quais arquivos temos?", key=f"tq4_{p['id']}", use_container_width=True):
            quick = "Quais arquivos temos no projeto?"

        with st.form(f"torreq_{p['id']}", clear_on_submit=True, border=False):
            c1, c2 = st.columns([6, 1])
            tq = c1.text_input("Pergunta", placeholder="Pergunte qualquer coisa sobre o projeto…",
                               label_visibility="collapsed")
            tsent = c2.form_submit_button("Perguntar ✨", type="primary",
                                          use_container_width=True)
        question = quick or (tq.strip() if tsent and tq.strip() else None)
        if question:
            think = ("Claude está pensando… ✨" if get_api_key()
                     else "A Torre está analisando o projeto…")
            with st.spinner(think):
                if not get_api_key():
                    time.sleep(0.5)
                ask_torre(p, question)
            st.rerun()

    # ── Objetivos (checklist estilo cowork) ───────────────────────────────
    with tab_obj:
        objs, done, pct = obj_progress(p)
        H(f'<div style="display:flex;justify-content:space-between;align-items:baseline;'
          f'margin-bottom:6px;"><span class="h3">Objetivos do projeto</span>'
          f'<span class="note">{len(done)} de {len(objs)} concluídos · {pct}%</span></div>'
          f'<div class="pbar"><div class="pfill" style="width:{pct}%;"></div></div>')
        st.write("")
        st.caption("Clique no círculo para avançar o status: ○ pendente → ◐ em andamento → ✓ concluído.")

        for o in sorted(objs, key=lambda o: o["status"] == "concluído"):
            c1, c2, c3 = st.columns([0.55, 8, 0.55])
            if c1.button(OBJ_GLYPH[o["status"]], key=f"ost_{p['id']}_{o['id']}",
                         help=f"Status: {o['status']} — clique para avançar",
                         use_container_width=True):
                nxt = OBJ_STATUS[(OBJ_STATUS.index(o["status"]) + 1) % len(OBJ_STATUS)]
                o["status"] = nxt
                st.toast(f"“{o['title'][:40]}” → {nxt}",
                         icon="✅" if nxt == "concluído" else "🔄")
                st.rerun()
            css = "obj done" if o["status"] == "concluído" else "obj"
            pill_key = {"pendente": "op-pendente", "em andamento": "op-andamento",
                        "concluído": "op-concluido"}[o["status"]]
            owner = (f'<span class="chip">👤 {esc(o["owner"])}</span>'
                     if o.get("owner") else "")
            with c2:
                H(f'<div class="{css}"><div style="flex:1;">'
                  f'<span class="otitle">{esc(o["title"])}</span></div>{owner}'
                  f'<span class="opill {pill_key}">{o["status"].upper()}</span></div>')
            if c3.button("🗑", key=f"odel_{p['id']}_{o['id']}", help="Remover objetivo"):
                p["objectives"].remove(o)
                st.rerun()

        if not objs:
            H('<div class="empty"><div class="big">🎯</div>Nenhum objetivo ainda.<br>'
              'Defina abaixo o que o projeto precisa alcançar.</div>')

        st.write("")
        with st.form(f"newobj_{p['id']}", clear_on_submit=True, border=False):
            c1, c2, c3 = st.columns([4, 2, 1.2])
            ot = c1.text_input("Novo objetivo", placeholder="ex.: Assinar o contrato com a rede",
                               label_visibility="collapsed")
            oo = c2.selectbox("Responsável", ["— sem dono —"] + p["collaborators"],
                              label_visibility="collapsed")
            ok_obj = c3.form_submit_button("Adicionar 🎯", type="primary",
                                           use_container_width=True)
        if ok_obj and ot.strip():
            new_id = max((o["id"] for o in p["objectives"]), default=0) + 1
            p["objectives"].append({"id": new_id, "title": ot.strip(),
                                    "owner": None if oo == "— sem dono —" else oo,
                                    "status": "pendente"})
            st.toast("Objetivo adicionado. 🎯", icon="✅")
            st.rerun()

    # ── Reuniões (Google Meet simulado) ───────────────────────────────────
    with tab_meet:
        H('<div class="h3" style="margin-bottom:4px;">Agendar no Google Meet</div>')
        st.caption("O link é gerado na hora. Em produção, o convite sai pela API do "
                   "Google Agenda — e a Torre entrará na chamada para resumir tudo.")
        with st.form(f"newmeet_{p['id']}", clear_on_submit=True, border=False):
            c1, c2, c3 = st.columns([3, 1.2, 1])
            mt = c1.text_input("Título *", placeholder="ex.: Checkpoint semanal do projeto")
            md = c2.date_input("Data", value=(datetime.now() + timedelta(days=1)).date(),
                               min_value=datetime.now().date())
            mh = c3.time_input("Hora", value=dtime(10, 0))
            matt = st.multiselect("Participantes", p["collaborators"],
                                  default=p["collaborators"])
            mai = st.toggle("🤖 Torre na chamada para resumir (disponível em breve)", value=True)
            mok = st.form_submit_button("Criar reunião no Meet 📹", type="primary")
        if mok:
            if not mt.strip():
                st.error("Dê um título à reunião.")
            elif not mh:
                st.error("Escolha um horário.")
            else:
                nums = [int(m["id"].split("-")[1]) for m in p["meetings"]]
                mid = f"M-{(max(nums) + 1 if nums else 1):02d}"
                p["meetings"].append({
                    "id": mid, "title": mt.strip(),
                    "when": datetime.combine(md, mh),
                    "attendees": matt or [CURRENT_USER],
                    "link": meet_link(), "ai": mai, "created_by": CURRENT_USER,
                })
                via_gcal = (" pelo Google Agenda ✓" if
                            p["connectors"]["gcal"]["connected"] else " (simulado)")
                st.toast(f"Reunião criada — convite enviado a "
                         f"{len(matt or [CURRENT_USER])} pessoa(s){via_gcal}. 📹", icon="📅")
                st.rerun()

        st.write("")
        meets = sorted(p["meetings"], key=lambda m: m["when"])
        upcoming = [m for m in meets if m["when"] >= datetime.now()]
        past = [m for m in meets if m["when"] < datetime.now()]
        if not meets:
            H('<div class="empty"><div class="big">📹</div>Nenhuma reunião agendada.<br>'
              'Crie a primeira acima — o link do Meet sai na hora.</div>')
        for m in upcoming + past:
            is_past = m["when"] < datetime.now()
            ai_tag = ('<span class="torre-tag">🤖 resumo pela Torre · em breve</span>'
                      if m.get("ai") and not is_past else "")
            status_tag = '<span class="opill op-concluido">REALIZADA</span>' if is_past else ""
            c1, c2 = st.columns([6, 0.55])
            with c1:
                H(f'<div class="meet-card{" past" if is_past else ""}">'
                  f'<div class="mdate"><div class="md">{m["when"].day}</div>'
                  f'<div class="mm">{MONTHS_PT[m["when"].month - 1]}</div></div>'
                  f'<div style="flex:1;">'
                  f'<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">'
                  f'<span class="h3">{esc(m["title"])}</span>{status_tag}{ai_tag}</div>'
                  f'<div class="note" style="margin:3px 0 6px 0;">'
                  f'{day_label(m["when"])} às {m["when"].strftime("%H:%M")} · '
                  f'marcada por {esc(m["created_by"])}</div>'
                  f'<div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;">'
                  f'{avatar_stack(m["attendees"], 5)}'
                  f'<a class="meetlink" href="https://{esc(m["link"])}" target="_blank">'
                  f'📹 {esc(m["link"])}</a></div></div></div>')
            if c2.button("🗑", key=f"mdel_{p['id']}_{m['id']}", help="Cancelar reunião"):
                p["meetings"].remove(m)
                st.toast("Reunião cancelada.", icon="🗑")
                st.rerun()

            if is_past:
                ata = m.get("ata")
                if not ata:
                    ba, _sp = st.columns([2.2, 4])
                    if ba.button("📝 Gerar ata da Torre ✨", key=f"ata_{p['id']}_{m['id']}",
                                 use_container_width=True,
                                 help="Em produção, a ata viria da transcrição real do Meet."):
                        with st.spinner("A Torre está redigindo a ata da reunião…"):
                            result = None
                            if get_api_key():
                                try:
                                    result = claude_ata(p, m)
                                    st.session_state.claude_ok = True
                                except Exception:
                                    st.session_state.claude_ok = False
                            m["ata"] = result or fallback_ata(p, m)
                        st.rerun()
                else:
                    src = "por Claude ✨" if ata["via"] == "claude" else "por regras locais"
                    dec = "".join(f"<li>{esc(d)}</li>" for d in ata["decisoes"]) or "<li>—</li>"
                    steps = "".join(
                        f"<li>{esc(s['titulo'])} — " +
                        (f"<b>{esc(s['dono'])}</b>" if s.get("dono") else "sem dono 🚩") + "</li>"
                        for s in ata["proximos_passos"]) or "<li>—</li>"
                    H(f'<div class="ata">'
                      f'<div class="atitle">📝 Ata da reunião · {src} · demonstração '
                      f'(sem transcrição real nesta etapa)</div>'
                      f'<p>{esc(ata["resumo"])}</p>'
                      f'<div class="atitle">Decisões</div><ul>{dec}</ul>'
                      f'<div class="atitle">Próximos passos</div><ul>{steps}</ul></div>')
                    ca, cb, _ = st.columns([2.4, 1.2, 2.4])
                    if ata["proximos_passos"]:
                        if ca.button("➕ Levar passos para o checklist",
                                     key=f"ataobj_{p['id']}_{m['id']}",
                                     use_container_width=True):
                            existing = {norm(o["title"]) for o in p["objectives"]}
                            added = 0
                            for s in ata["proximos_passos"]:
                                if norm(s["titulo"]) not in existing:
                                    nid = max((o["id"] for o in p["objectives"]), default=0) + 1
                                    owner = (s["dono"] if s.get("dono") in p["collaborators"]
                                             else None)
                                    p["objectives"].append({"id": nid, "title": s["titulo"],
                                                            "owner": owner,
                                                            "status": "pendente"})
                                    existing.add(norm(s["titulo"]))
                                    added += 1
                            st.toast(f"{added} objetivo(s) enviados ao checklist. 🎯",
                                     icon="✅" if added else "ℹ️")
                            st.rerun()
                    if cb.button("🔄 Regerar", key=f"atare_{p['id']}_{m['id']}",
                                 use_container_width=True):
                        m["ata"] = None
                        st.rerun()
            st.write("")

    # ── Conversas (Slack-like) ────────────────────────────────────────────
    with tab_chat:
        ch_col, new_col = st.columns([4, 1.1])
        channels = list(p["channels"].keys())
        with ch_col:
            channel = st.radio("canais", channels, horizontal=True,
                               format_func=lambda c: f"#  {c}",
                               key=f"ch_{p['id']}", label_visibility="collapsed")
        with new_col:
            with st.popover("＋ canal", use_container_width=True):
                with st.form(f"newch_{p['id']}", clear_on_submit=True, border=False):
                    cname = st.text_input("Nome do canal", placeholder="ex.: contratos")
                    ch_ok = st.form_submit_button("Criar canal", type="primary")
                if ch_ok:
                    slug = slugify(cname)
                    if slug and slug not in p["channels"]:
                        p["channels"][slug] = []
                        st.toast(f"Canal #{slug} criado.", icon="💬")
                        st.rerun()

        if p["connectors"]["slack"]["connected"]:
            st.caption(f"💬 Canais espelhados no Slack do time "
                       f"({p['connectors']['slack']['detail']}) — sincronização simulada.")

        msgs = p["channels"][channel]
        if not msgs:
            H('<div class="empty"><div class="big">💬</div>Canal novinho em folha.<br>'
              'Dê o pontapé inicial abaixo. ✈️</div>')
        else:
            feed = ""
            last_day = None
            for m in msgs:
                d = day_label(m["ts"])
                if d != last_day:
                    feed += f'<div class="daysep"><hr><span>{esc(d)}</span><hr></div>'
                    last_day = d
                you = '<span class="myou">(você)</span>' if m["author"] == CURRENT_USER else ""
                feed += (f'<div class="msg">{avatar(m["author"], 34, 12)}<div>'
                         f'<div class="mhead"><span class="mname">{esc(m["author"])}</span>{you}'
                         f'<span class="mtime">{m["ts"].strftime("%H:%M")}</span></div>'
                         f'<div class="mtext">{esc(m["text"])}</div></div></div>')
            H(f'<div class="feed">{feed}</div>')

        with st.form(f"send_{p['id']}_{channel}", clear_on_submit=True, border=False):
            c1, c2 = st.columns([6, 1])
            txt = c1.text_input("Mensagem", key=f"msg_{p['id']}_{channel}",
                                placeholder=f"Mensagem para #{channel}",
                                label_visibility="collapsed")
            sent = c2.form_submit_button("Enviar ➤", type="primary", use_container_width=True)
        if sent and txt.strip():
            msgs.append(_msg(CURRENT_USER, txt.strip(), 0))
            st.rerun()

    # ── Arquivos (Drive-like) ─────────────────────────────────────────────
    with tab_files:
        up = st.file_uploader("Enviar arquivos para o projeto", accept_multiple_files=True,
                              key=f"up_{p['id']}")
        if up:
            existing = {f["name"] for f in p["files"]}
            added = 0
            for f in up:
                if f.name not in existing:
                    p["files"].insert(0, {"name": f.name, "size": f.size,
                                          "by": CURRENT_USER, "ts": datetime.now()})
                    added += 1
            if added:
                st.toast(f"{added} arquivo(s) a bordo. 📎", icon="📁")
        gdrive_note = (f" · sincronizado com o Google Drive: "
                       f"{p['connectors']['gdrive']['detail']} (simulado)"
                       if p["connectors"]["gdrive"]["connected"] else "")
        st.caption(f"Os arquivos ficam disponíveis para todos os colaboradores do projeto{gdrive_note}.")
        st.write("")
        if not p["files"]:
            H('<div class="empty"><div class="big">📁</div>Nenhum arquivo ainda.<br>'
              'Arraste briefings, planilhas e contratos aqui em cima.</div>')
        for i, f in enumerate(p["files"]):
            c1, c2 = st.columns([6, 0.7])
            with c1:
                H(f'<div class="frow"><span class="ficon">{file_icon(f["name"])}</span>'
                  f'<div style="flex:1;"><div class="fname">{esc(f["name"])}</div>'
                  f'<div class="fmeta">{fmt_size(f["size"])} · enviado por {esc(f["by"])} · '
                  f'{day_label(f["ts"]).lower()} às {f["ts"].strftime("%H:%M")}</div></div></div>')
            if c2.button("🗑", key=f"delf_{p['id']}_{i}", help="Remover arquivo"):
                p["files"].remove(f)
                st.toast("Arquivo removido.", icon="🗑")
                st.rerun()

    # ── Pessoas ───────────────────────────────────────────────────────────
    with tab_people:
        c1, c2 = st.columns([2.4, 1])
        with c1:
            for name in p["collaborators"]:
                info = PEOPLE.get(name, {"area": "Convidado(a)", "title": "Externo"})
                owner = ('<span class="tag-owner">CRIADOR(A)</span>'
                         if name == p["created_by"] else "")
                cc1, cc2 = st.columns([6, 0.7])
                with cc1:
                    H(f'<div class="prow">{avatar(name, 36, 13)}'
                      f'<div style="flex:1;"><div class="pname">{esc(name)} {owner}</div>'
                      f'<div class="pmeta">{esc(info["title"])} · {esc(info["area"])}</div></div></div>')
                if name != p["created_by"]:
                    if cc2.button("✕", key=f"rm_{p['id']}_{name}", help=f"Remover {name}"):
                        p["collaborators"].remove(name)
                        st.toast(f"{name} desembarcou do projeto.", icon="👋")
                        st.rerun()
        with c2:
            H('<div class="panel"><div class="h3">Embarcar pessoas</div>'
              '<div class="note" style="margin-bottom:6px;">Quem entra vê tudo: '
              'conversas, arquivos e decisões.</div></div>')
            st.write("")
            options = [n for n in PEOPLE if n not in p["collaborators"]]
            with st.form(f"addpeople_{p['id']}", clear_on_submit=True, border=False):
                picks = st.multiselect("Do diretório", options,
                                       placeholder="Buscar pessoa…",
                                       format_func=lambda n: f"{n} — {PEOPLE[n]['area']}")
                guest = st.text_input("Ou convidado externo",
                                      placeholder="nome do(a) convidado(a)")
                add_ok = st.form_submit_button("Adicionar ao projeto ✈️", type="primary",
                                               use_container_width=True)
            if add_ok:
                new = picks + ([guest.strip()] if guest.strip() else [])
                new = [n for n in new if n not in p["collaborators"]]
                if new:
                    p["collaborators"].extend(new)
                    st.toast(f"{len(new)} pessoa(s) embarcada(s). 🧑‍✈️", icon="✈️")
                    st.rerun()
                else:
                    st.warning("Escolha alguém do diretório ou digite um nome.")

    # ── Conexões do projeto ───────────────────────────────────────────────
    with tab_conn:
        H('<div class="h3" style="margin-bottom:2px;">Conexões deste projeto</div>')
        st.caption("Cada projeto liga as ferramentas que o time já usa — quem prefere o Slack "
                   "continua no Slack, com tudo espelhado aqui no projeto.")
        st.write("")
        cols = st.columns(2)
        for i, (cid, icon, name, desc, placeholder) in enumerate(CONNECTORS):
            conn = p["connectors"][cid]
            with cols[i % 2]:
                chip = ('<span class="cstat cs-on">CONECTADO</span>' if conn["connected"]
                        else '<span class="cstat cs-off">NÃO CONECTADO</span>')
                detail = (f'<div class="cdetail">🔗 {esc(conn["detail"])} · '
                          f'sincronização simulada</div>'
                          if conn["connected"] and conn["detail"] else "")
                H(f'<div class="conn"><div class="chead">'
                  f'<div class="cicon">{icon}</div>'
                  f'<div style="flex:1;"><div class="cname">{esc(name)}</div></div>{chip}</div>'
                  f'<div class="cdesc">{esc(desc)}</div>{detail}</div>')
                if conn["connected"]:
                    if st.button("Desconectar", key=f"pdisc_{p['id']}_{cid}",
                                 use_container_width=True):
                        p["connectors"][cid] = {"connected": False, "detail": ""}
                        st.toast(f"{name} desconectado do projeto.", icon="🔌")
                        st.rerun()
                else:
                    with st.popover(f"Conectar {name}", use_container_width=True):
                        with st.form(f"pconn_{p['id']}_{cid}", clear_on_submit=True,
                                     border=False):
                            d = st.text_input("Workspace / conta / pasta",
                                              placeholder=placeholder)
                            auth = st.form_submit_button("Autorizar acesso 🔐",
                                                         type="primary",
                                                         use_container_width=True)
                        st.caption("Simulação de OAuth — nenhum dado sai desta máquina.")
                        if auth:
                            p["connectors"][cid] = {"connected": True,
                                                    "detail": d.strip() or placeholder}
                            st.toast(f"{name} conectado ao {p['id']}! (simulado)", icon="🔌")
                            st.rerun()
                st.write("")
        H('<div class="note" style="margin-top:4px;">🧠 A IA da Torre (Claude) é conectada uma '
          'única vez, para a plataforma inteira — na página <b>✨ IA da Torre</b>. '
          '🧪 Conexões de ferramentas são simuladas nesta etapa; em produção, OAuth corporativo '
          'e sincronização real por projeto.</div>')



# ─────────────────────────────────────────────────────────────────────────────
# Conexões — integrations hub
# ─────────────────────────────────────────────────────────────────────────────

def view_connectors():
    H('<div style="border-left:4px solid #1B6FE0;padding-left:16px;margin-bottom:14px;">'
      '<div class="kicker">Plataforma</div>'
      '<div class="h2">IA da Torre</div>'
      '<div class="sub">O Claude é o cérebro de todos os projetos — conectado uma única vez, '
      'aqui. As ferramentas de cada time (Slack, Drive, Agenda…) se conectam dentro de cada '
      'projeto.</div></div>')
    st.write("")

    # ── Claude (real) — featured card ─────────────────────────────────────
    state, label = claude_status()
    css = {"on": "cs-on", "ready": "cs-ready", "warn": "cs-warn", "off": "cs-off"}[state]
    H(f'<div class="conn"><div class="chead">'
      f'<div class="cicon hero">✨</div>'
      f'<div style="flex:1;"><div class="cname">Anthropic Claude</div>'
      f'<div class="note">o cérebro da Torre — chat do projeto, visão geral e atas</div></div>'
      f'<span class="cstat {css}">{esc(label.upper())}</span></div>'
      f'<div class="cdesc">Com o Claude conectado, a Torre responde com IA generativa usando o '
      f'contexto real de cada projeto. Sem ele, tudo continua funcionando com regras locais. '
      f'Modelo: <b>{esc(CLAUDE_MODEL)}</b>.</div></div>')

    if state == "off":
        with st.form("claude_key_form", clear_on_submit=True, border=False):
            c1, c2 = st.columns([4, 1.3])
            k = c1.text_input("Chave da API Anthropic", type="password",
                              placeholder="sk-ant-…", label_visibility="collapsed")
            k_ok = c2.form_submit_button("Conectar ✨", type="primary",
                                         use_container_width=True)
        st.caption("🔒 A chave fica apenas na memória desta sessão. Para deixar permanente, "
                   "use `.streamlit/secrets.toml` ou a variável de ambiente `ANTHROPIC_API_KEY`.")
        if k_ok and k.strip():
            st.session_state.claude_key = k.strip()
            st.session_state.claude_ok = None
            st.toast("Chave registrada — teste a conexão. ✨", icon="🔑")
            st.rerun()
    else:
        c1, c2, _ = st.columns([1.4, 1.8, 2.8])
        if c1.button("Testar conexão ✨", use_container_width=True):
            with st.spinner("Chamando o Claude…"):
                try:
                    _client().messages.create(
                        model=CLAUDE_MODEL, max_tokens=10,
                        messages=[{"role": "user", "content": "Responda apenas: ok"}])
                    st.session_state.claude_ok = True
                    st.toast("Claude respondeu — conexão ativa! ✨", icon="✅")
                except Exception as e:
                    st.session_state.claude_ok = False
                    st.toast(f"Falha na conexão ({type(e).__name__}) — "
                             "verifique a chave.", icon="⚠️")
            st.rerun()
        if st.session_state.get("claude_key"):
            if c2.button("Remover chave da sessão", use_container_width=True):
                del st.session_state["claude_key"]
                st.session_state.claude_ok = None
                st.toast("Chave removida da sessão.", icon="🔒")
                st.rerun()

    st.divider()
    H('<div class="h3" style="margin-bottom:2px;">Conexões por projeto</div>')
    st.caption("Slack, Drive, Agenda e as demais ferramentas se conectam dentro de cada "
               "projeto, na aba 🔌 Conexões — cada time liga o que já usa.")
    names = {cid: name for cid, _i, name, *_ in CONNECTORS}
    for prj in st.session_state.projects:
        on = [names[cid] for cid, c in prj.get("connectors", {}).items() if c["connected"]]
        chips = ("".join(f'<span class="chip" style="background:#E8F3EC;color:#1E7A46;">'
                         f'🔗 {esc(n)}</span> ' for n in on)
                 if on else '<span class="note">nenhuma ferramenta conectada</span>')
        H(f'<div class="prow"><div style="flex:1;">'
          f'<div class="pname">✈ {esc(prj["id"])} · {esc(prj["title"])}</div>'
          f'<div style="margin-top:5px;">{chips}</div></div></div>')

    H('<div class="note" style="margin-top:10px;">🧪 Conexões de ferramentas são simuladas '
      'neste protótipo; a integração com o Claude é real.</div>')


# ─────────────────────────────────────────────────────────────────────────────
# App shell
# ─────────────────────────────────────────────────────────────────────────────

st.set_page_config(page_title="Torre de Controle da Marca", page_icon="🛫",
                   layout="wide", initial_sidebar_state="collapsed")
H(CSS)

if "projects" not in st.session_state:
    seed_state()

topbar()

if st.session_state.view in ("home", "connectors"):
    n1, n2, _ = st.columns([0.9, 1.0, 4.1])
    if n1.button("🎫 Projetos", use_container_width=True,
                 type="primary" if st.session_state.view == "home" else "secondary"):
        st.session_state.view = "home"
        st.rerun()
    ia_on = " ✓" if get_api_key() else ""
    if n2.button(f"✨ IA da Torre{ia_on}", use_container_width=True,
                 type="primary" if st.session_state.view == "connectors" else "secondary"):
        st.session_state.view = "connectors"
        st.rerun()
    st.write("")

if st.session_state.view == "home":
    view_home()
elif st.session_state.view == "connectors":
    view_connectors()
else:
    proj = get_project(st.session_state.view)
    if proj is None:
        st.session_state.view = "home"
        st.rerun()
    view_project(proj)
