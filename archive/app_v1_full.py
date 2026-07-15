# Torre de Controle da Marca — prototype (Azul case, spec v2.0)
# Single-file Streamlit app. UI copy in PT-BR; code and comments in English.
#
# Architecture notes (per spec):
#   - AI assists, never gates: every AI capability has a manual path.
#   - Mock mode is the default (deterministic heuristics + seeded analyses).
#     Live mode calls the Anthropic API and silently falls back to mock.
#   - Follow-through (reminders/escalation) is deterministic rules, not AI.
#   - Session-only persistence (st.session_state), labeled in-app.

import html
import json
import os
import re
from datetime import date, timedelta

import pandas as pd
import streamlit as st

# ─────────────────────────────────────────────────────────────────────────────
# Constants: palette, calendar, directory
# ─────────────────────────────────────────────────────────────────────────────

NAVY = "#0B2A5B"
BLUE = "#1B6FE0"
SKY = "#4EA3FF"
CLOUD = "#F2F7FE"
BORDER = "#E3ECF8"
BODY = "#47546B"
MUTED = "#6A7A93"
AMBER = "#B4690E"          # reserved for deadlines/urgency only
RED = "#B3261E"            # collision / travado (always with icon + label)
GREEN = "#1E7A46"          # synergy / on-time (always with icon + label)

BASE_DATE = date(2026, 7, 13)  # demo "day 0"
PT_MONTHS = ["jan", "fev", "mar", "abr", "mai", "jun",
             "jul", "ago", "set", "out", "nov", "dez"]

VERTICAIS = ["Azul Viagens", "Azul Logística", "Azul Fidelidade",
             "Malha & Rotas", "Experiência do Cliente", "TI & Digital"]

# Fictional company directory (all names and companies are fictional)
PEOPLE = {
    "Fernanda Rocha":  {"area": "Azul Viagens",            "role": "Líder de vertical"},
    "Carlos Menezes":  {"area": "Azul Logística",          "role": "Líder de vertical"},
    "Beatriz Nunes":   {"area": "Azul Fidelidade",         "role": "Líder de vertical"},
    "Otávio Ramos":    {"area": "Malha & Rotas",           "role": "Líder de vertical"},
    "Renata Farias":   {"area": "Experiência do Cliente",  "role": "Líder de vertical"},
    "Tiago Alves":     {"area": "TI & Digital",            "role": "Líder de vertical"},
    "Marina Costa":    {"area": "Marketing", "role": "Analista sênior",
                        "skills": ["parcerias", "hotelaria", "trade marketing"], "load": 40},
    "Rafael Lima":     {"area": "Marketing", "role": "Especialista",
                        "skills": ["fidelidade", "CRM", "cartões"], "load": 85},
    "Juliana Prado":   {"area": "Marketing", "role": "Analista",
                        "skills": ["B2B", "logística", "branding"], "load": 30},
    "Pedro Sanches":   {"area": "Marketing", "role": "Analista",
                        "skills": ["mídia", "campanhas", "lançamentos"], "load": 60},
    "Camila Duarte":   {"area": "Marketing", "role": "Gestora de Marketing"},
    "Sandra Oliveira": {"area": "Diretoria de Marca", "role": "Diretora"},
}
MARKETING_TEAM = [n for n, p in PEOPLE.items()
                  if p["area"] == "Marketing" and "skills" in p]
ALL_NAMES = list(PEOPLE.keys())
NO_OWNER = "— sem dono —"

TIERS = {
    "monitorar": {"emoji": "⚪", "label": "—",         "hint": "score < 25 · nenhuma ação"},
    "informar":  {"emoji": "🔵", "label": "Informar",  "hint": "25–49 · brief FYI para marketing"},
    "envolver":  {"emoji": "🟡", "label": "Envolver",  "hint": "50–74 · pedido de input com prazo"},
    "convocar":  {"emoji": "🟠", "label": "Convocar",  "hint": "≥75 + decisão próxima, ou colisão · reunião proposta"},
    "embarcar":  {"emoji": "🔴", "label": "Embarcar",  "hint": "≥75 + longa duração/estratégico · marketing embarcado"},
}
TIER_ORDER = ["monitorar", "informar", "envolver", "convocar", "embarcar"]


def fmt_day(offset):
    """Format a demo-day offset as a PT-BR date, e.g. 15 jul."""
    if offset is None:
        return "—"
    d = BASE_DATE + timedelta(days=int(offset))
    return f"{d.day:02d} {PT_MONTHS[d.month - 1]}"


def esc(s):
    return html.escape(str(s or ""))


def H(markup):
    st.markdown(markup, unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# CSS — Azul-inspired design system (spec §8)
# ─────────────────────────────────────────────────────────────────────────────

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;700&family=Inter:wght@400;500;600;700&display=swap');

#MainMenu, footer {visibility: hidden;}
header[data-testid="stHeader"] {background: transparent; height: 0;}
[data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stStatusWidget"],
.stDeployButton, [data-testid="stAppDeployButton"] {display: none !important;}
.block-container {max-width: 1150px; padding-top: 1.4rem; padding-bottom: 4rem;}

[data-testid="stAppViewContainer"] {background: #FFFFFF;}
[data-testid="stAppViewContainer"] p, [data-testid="stAppViewContainer"] li,
[data-testid="stAppViewContainer"] label, [data-testid="stAppViewContainer"] div,
[data-testid="stSidebar"] p, [data-testid="stSidebar"] label, [data-testid="stSidebar"] div {
  font-family: 'Inter', -apple-system, 'Segoe UI', sans-serif;
}
[data-testid="stSidebar"] {background: #F2F7FE; border-right: 1px solid #E3ECF8;}

/* buttons */
.stButton > button, div[data-testid="stFormSubmitButton"] > button {
  border-radius: 10px; border: 1px solid #E3ECF8; color: #0B2A5B;
  font-weight: 600; font-family: 'Inter', sans-serif; background: #fff;
}
.stButton > button:hover, div[data-testid="stFormSubmitButton"] > button:hover {
  border-color: #1B6FE0; color: #1B6FE0;
}
.stButton > button[kind="primary"], div[data-testid="stFormSubmitButton"] > button[kind="primary"] {
  background: #1B6FE0; border-color: #1B6FE0; color: #fff;
}
.stButton > button[kind="primary"]:hover, div[data-testid="stFormSubmitButton"] > button[kind="primary"]:hover {
  background: #0B2A5B; border-color: #0B2A5B; color: #fff;
}

/* typography helpers */
.kicker {font-family: 'Space Grotesk', sans-serif; text-transform: uppercase;
  letter-spacing: 2.5px; font-size: 12px; color: #1B6FE0; font-weight: 500; margin-bottom: 4px;}
.tc-h1 {font-family: 'Space Grotesk', sans-serif; font-weight: 700; letter-spacing: -0.5px;
  color: #0B2A5B; font-size: 40px; line-height: 1.12; margin: 0 0 6px 0;}
.tc-h2 {font-family: 'Space Grotesk', sans-serif; font-weight: 700; letter-spacing: -0.4px;
  color: #0B2A5B; font-size: 26px; margin: 4px 0 4px 0;}
.tc-h3 {font-family: 'Space Grotesk', sans-serif; font-weight: 700; letter-spacing: -0.3px;
  color: #0B2A5B; font-size: 19px; margin: 2px 0 2px 0;}
.tc-sub {color: #6A7A93; font-size: 15px; margin: 0 0 6px 0;}
.tc-note {color: #6A7A93; font-size: 12.5px;}

/* hero banner */
.hero {position: relative; overflow: hidden; border-radius: 20px; color: #fff;
  background: linear-gradient(120deg, #0B2A5B 0%, #1B6FE0 78%, #4EA3FF 100%);
  padding: 34px 38px 30px 38px; margin-bottom: 22px;}
.hero .plane {position: absolute; right: -18px; top: -52px; font-size: 210px;
  opacity: 0.12; transform: rotate(-12deg); pointer-events: none;}
.hero .kicker {color: #BFDBFF;}
.hero h1 {font-family: 'Space Grotesk', sans-serif; font-weight: 700; letter-spacing: -0.5px;
  font-size: 38px; margin: 0 0 8px 0; color: #fff;}
.hero p {color: #DCEAFF; font-size: 15.5px; max-width: 640px; margin: 0;}

/* compact page header */
.pagehead {border-left: 4px solid #1B6FE0; padding: 2px 0 2px 16px; margin-bottom: 14px;}

/* boarding-pass card */
.bp {background: #fff; border: 1px solid #E3ECF8; border-radius: 16px; overflow: hidden;
  box-shadow: 0 6px 22px rgba(11,42,91,.07); margin-bottom: 4px;}
.bp-strip {background: #EEF5FE; padding: 9px 16px; display: flex;
  justify-content: space-between; align-items: center;}
.bp-code {font-family: 'Space Grotesk', sans-serif; font-weight: 700; letter-spacing: 2px;
  color: #0B2A5B; font-size: 13px;}
.bp-vert {background: #fff; border: 1px solid #E3ECF8; color: #1B6FE0; border-radius: 999px;
  font-size: 11.5px; font-weight: 600; padding: 3px 11px; letter-spacing: 0.2px;}
.bp-body {padding: 14px 16px 12px 16px;}
.bp-title {font-family: 'Space Grotesk', sans-serif; font-weight: 700; letter-spacing: -0.3px;
  color: #0B2A5B; font-size: 17.5px; margin-bottom: 5px;}
.bp-desc {color: #47546B; font-size: 13.5px; line-height: 1.5; margin-bottom: 10px;}
.bp-row {display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px;}
.pill {background: #F2F7FE; border: 1px solid #E3ECF8; border-radius: 999px; color: #1B6FE0;
  font-size: 12px; font-weight: 600; padding: 3px 11px; text-decoration: none; display: inline-block;}
.pill:hover {border-color: #1B6FE0;}
.chip {background: #EEF3FB; border-radius: 999px; color: #47546B; font-size: 12px;
  padding: 3px 10px; display: inline-block;}
.filechip {color: #6A7A93; font-size: 12px; display: inline-block; margin-right: 10px;}
.bp-foot {border-top: 2px dashed #DCE7F5; padding: 10px 16px; display: flex;
  justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 6px;}
.bp-lead {color: #47546B; font-size: 12.5px; font-weight: 600;}
.bp-deadline {color: #B4690E; font-size: 12.5px; font-weight: 600;}

/* tier chips */
.tier {border-radius: 999px; font-size: 12px; font-weight: 700; padding: 3px 11px; display: inline-block;}
.tier-monitorar {background: #F1F3F7; color: #6A7A93;}
.tier-informar {background: #EAF2FE; color: #155ABF;}
.tier-envolver {background: #FFF3CE; color: #6B5400;}
.tier-convocar {background: #FFE9D6; color: #8A4A00;}
.tier-embarcar {background: #FBE3E0; color: #952E22;}

/* finding (collision / synergy) cards */
.finding {border: 1px solid #E3ECF8; border-radius: 16px; padding: 16px 18px; margin-bottom: 12px;
  box-shadow: 0 6px 22px rgba(11,42,91,.06);}
.finding-col {background: #FDF4F3; border-left: 5px solid #B3261E;}
.finding-syn {background: #F2F8F4; border-left: 5px solid #1E7A46;}
.finding .ftitle {font-family: 'Space Grotesk', sans-serif; font-weight: 700; color: #0B2A5B;
  font-size: 16px; margin-bottom: 4px;}
.finding .fmeta {font-size: 12px; color: #6A7A93; margin-bottom: 8px;}
.finding .fbody {font-size: 13.5px; color: #47546B; line-height: 1.55;}
.finding .freco {font-size: 13px; color: #0B2A5B; font-weight: 600; margin-top: 8px;}

/* brief card */
.brief {background: #fff; border: 1px solid #E3ECF8; border-radius: 16px; overflow: hidden;
  box-shadow: 0 6px 22px rgba(11,42,91,.07); margin-bottom: 4px;}
.brief-head {display: flex; justify-content: space-between; align-items: center;
  padding: 11px 16px; background: #F7FAFE; border-bottom: 1px solid #E3ECF8;}
.brief-body {padding: 13px 16px 13px 16px;}
.score {font-family: 'Space Grotesk', sans-serif; font-weight: 700; color: #0B2A5B; font-size: 14px;}
.blist {margin: 6px 0 0 0; padding-left: 18px; color: #47546B; font-size: 13.5px; line-height: 1.55;}
.memo {background: #F2F7FE; border-radius: 10px; padding: 8px 12px; color: #47546B;
  font-size: 12.5px; margin-top: 10px;}

/* meeting card */
.meet {background: #fff; border: 1px solid #E3ECF8; border-radius: 16px; overflow: hidden;
  box-shadow: 0 6px 22px rgba(11,42,91,.07); margin-bottom: 4px;}
.meet-strip {background: #EEF5FE; padding: 9px 16px; display: flex;
  justify-content: space-between; align-items: center;}
.meet-body {padding: 13px 16px;}
.src {border-radius: 999px; font-size: 11.5px; font-weight: 700; padding: 3px 10px;}
.src-ia {background: #EAF2FE; color: #155ABF;}
.src-manual {background: #EFEAFB; color: #4A3AA7;}
.status-pill {border-radius: 999px; font-size: 11.5px; font-weight: 700; padding: 3px 10px;}
.st-proposta {background: #FFF3CE; color: #6B5400;}
.st-confirmada {background: #EAF2FE; color: #155ABF;}
.st-realizada {background: #E8F3EC; color: #1E7A46;}
.st-analisada {background: #F1F3F7; color: #47546B;}

/* action items */
.action {background: #fff; border: 1px solid #E3ECF8; border-radius: 14px; padding: 12px 16px;
  margin-bottom: 4px; box-shadow: 0 4px 14px rgba(11,42,91,.05);}
.action .adesc {color: #0B2A5B; font-weight: 600; font-size: 14px;}
.action .ameta {color: #6A7A93; font-size: 12.5px; margin-top: 3px;}
.nudge {font-size: 12.5px; font-weight: 600; margin-top: 6px;}

/* stat tiles & dashboard */
.tile {background: #fff; border: 1px solid #E3ECF8; border-radius: 14px; padding: 15px 17px 13px 17px;
  box-shadow: 0 4px 14px rgba(11,42,91,.05); height: 100%;}
.tile .tlabel {color: #6A7A93; font-size: 12.5px; margin-bottom: 4px;}
.tile .tvalue {color: #0B2A5B; font-weight: 600; font-size: 26px; font-family: 'Inter', sans-serif;}
.tile .tnote {color: #6A7A93; font-size: 12px; margin-top: 3px;}
.heroline {background: #fff; border: 1px solid #E3ECF8; border-radius: 16px; padding: 22px 26px;
  box-shadow: 0 6px 22px rgba(11,42,91,.07); margin-bottom: 16px;}
.heroline .hnum {font-family: 'Space Grotesk', sans-serif; font-weight: 700; font-size: 54px;
  color: #0B2A5B; letter-spacing: -1px; line-height: 1;}
.heroline .hlabel {color: #47546B; font-size: 14.5px; font-weight: 600; margin-top: 4px;}
.heroline .hnote {color: #6A7A93; font-size: 12.5px; margin-top: 2px;}

/* bar chart rows (single measure, sequential single hue) */
.chart {background: #fff; border: 1px solid #E3ECF8; border-radius: 14px; padding: 15px 17px;
  box-shadow: 0 4px 14px rgba(11,42,91,.05);}
.chart .ctitle {color: #0B2A5B; font-weight: 700; font-size: 14px; margin-bottom: 10px;
  font-family: 'Space Grotesk', sans-serif;}
.bar-row {display: flex; align-items: center; margin-bottom: 7px;}
.bar-label {width: 150px; min-width: 150px; color: #47546B; font-size: 12.5px; text-align: right;
  padding-right: 10px;}
.bar-track {flex: 1; border-left: 1px solid #E3ECF8; display: flex; align-items: center;}
.bar-fill {height: 14px; background: #1B6FE0; border-radius: 0 4px 4px 0;}
.bar-val {color: #47546B; font-size: 12px; font-weight: 600; margin-left: 7px;}

/* stacked 2-series bar (categorical: blue=IA, sky=manual) */
.stack {display: flex; align-items: center; height: 18px; margin: 8px 0 8px 0;}
.seg {height: 18px;}
.seg-ia {background: #1B6FE0; border-radius: 4px 0 0 4px;}
.seg-manual {background: #4EA3FF; border-radius: 0 4px 4px 0;}
.seg-gap {width: 2px; height: 18px; background: #fff;}
.legend {display: flex; gap: 16px; margin-top: 6px;}
.legend .lg {display: flex; align-items: center; gap: 6px; color: #47546B; font-size: 12.5px;}
.swatch {width: 10px; height: 10px; border-radius: 3px; display: inline-block;}

/* capacity meter */
.meter {background: #DCEAFB; border-radius: 999px; height: 12px; overflow: hidden; margin-top: 5px;}
.meter .mfill {height: 12px; border-radius: 999px;}

/* empty state */
.empty {border: 2px dashed #DCE7F5; border-radius: 16px; padding: 34px; text-align: center;
  color: #6A7A93; font-size: 14px; margin: 8px 0;}
.empty .big {font-size: 34px; margin-bottom: 6px;}

/* misc */
.honesty {background: #F2F7FE; border: 1px solid #E3ECF8; border-radius: 10px;
  padding: 8px 12px; color: #6A7A93; font-size: 12px;}
hr {border-color: #E3ECF8;}
</style>
"""

# ─────────────────────────────────────────────────────────────────────────────
# Deterministic tier rules (spec §4.2) — intentionally NOT AI
# ─────────────────────────────────────────────────────────────────────────────

def tier_for(score, decision_near=False, strategic=False, has_collision=False):
    if has_collision:
        return "convocar"
    if score >= 75:
        if strategic:
            return "embarcar"
        return "convocar" if decision_near else "envolver"
    if score >= 50:
        return "envolver"
    if score >= 25:
        return "informar"
    return "monitorar"


# ─────────────────────────────────────────────────────────────────────────────
# Mock AI — transparent keyword heuristic (default mode)
# ─────────────────────────────────────────────────────────────────────────────

KEYWORDS = {
    "campanha": 12, "lançamento": 11, "marca": 10, "fidelidade": 10, "cliente": 9,
    "co-branded": 9, "cartão": 8, "experiência": 8, "parceria": 8, "promoção": 8,
    "preço": 8, "tarifa": 8, "benefício": 7, "hotel": 7, "hotéis": 7, "agência": 7,
    "pacote": 7, "rota": 6, "b2b": 6, "contrato": 6, "programa": 5, "app": 5,
    "comunicação": 8, "posicionamento": 9, "embarcador": 5, "resgate": 5, "pontos": 5,
}
SEGMENT_HINTS = [
    ("lazer", "Lazer"), ("família", "Famílias"), ("pacote", "Lazer"),
    ("corporativo", "Corporativo"), ("embarcador", "Clientes B2B"), ("b2b", "Clientes B2B"),
    ("agência", "Agências parceiras"), ("fidelidade", "Membros do programa"),
    ("cartão", "Membros do programa"), ("app", "Clientes digitais"),
    ("rota", "Viajantes da nova rota"),
]
STRATEGIC_HINTS = ["co-branded", "cartão", "marca", "reposicionamento", "meses", "anos"]
THEME_GROUPS = {
    "fidelidade_b2b": ["fidelidade", "pontos", "clube", "benefício", "benefícios", "tiers", "resgate"],
    "hotelaria": ["hotel", "hotéis", "resort", "resorts", "hospedagem"],
    "carga": ["carga", "logística", "armazenagem", "embarcador", "distribuição"],
}
STOPWORDS = set("""para com uma umas um uns dos das nos nas por sobre entre até este esta
esse essa isso aquele aquela que quem qual quais onde quando como mais menos muito muita
ser estar fazer novo nova nossos nossas cada ainda também já não sim toda todo todas todos
projeto proposta área time equipe semana semanas mês meses dia dias ano anos""".split())


def heuristic_analysis(title, description, deadline_note):
    """Deterministic, explainable scoring — labeled as such in the UI."""
    text = f"{title} {description}".lower()
    score = 15
    hits = []
    for kw, w in KEYWORDS.items():
        if kw in text:
            score += w
            hits.append(kw)
    if deadline_note:
        score += 8
    score = min(96, score)

    segments = []
    for hint, seg in SEGMENT_HINTS:
        if hint in text and seg not in segments:
            segments.append(seg)
    segments = segments[:3] or ["Clientes Azul (geral)"]

    decision_near = bool(re.search(r"\b(\d+\s*(dia|semana)|semana|amanhã)", (deadline_note or "").lower()))
    strategic = any(h in text for h in STRATEGIC_HINTS) and score >= 75

    contributions = []
    if any(k in text for k in ["preço", "tarifa", "pacote"]):
        contributions.append("Trazer elasticidade de preço e dados de conversão de campanhas anteriores antes do fechamento comercial.")
    if any(k in text for k in ["parceria", "contrato", "hotel", "hotéis", "banco"]):
        contributions.append("Avaliar cláusulas de co-marketing e uso de marca antes da assinatura do contrato.")
    if any(k in text for k in ["fidelidade", "pontos", "cartão", "clube", "benefício"]):
        contributions.append("Alinhar a mecânica de benefícios à arquitetura do programa de fidelidade da marca.")
    if any(k in text for k in ["app", "experiência", "autoatendimento", "remarcação"]):
        contributions.append("Revisar jornada e tom de voz das mensagens ao cliente no novo fluxo.")
    if any(k in text for k in ["rota", "lançamento", "campanha"]):
        contributions.append("Planejar a comunicação de lançamento antes da publicação, não depois.")
    contributions = contributions[:3] or [
        "Mapear impacto na percepção de marca junto aos segmentos afetados.",
        "Compartilhar aprendizados de iniciativas semelhantes de outras verticais.",
    ]

    return {
        "score": score,
        "tier": tier_for(score, decision_near, strategic),
        "segments": segments,
        "brand_angle": "Análise heurística por palavras-chave: "
                       + (", ".join(hits[:6]) if hits else "poucos sinais de marketing no texto")
                       + ".",
        "contributions": contributions,
        "deadline_note": deadline_note or "Sem janela de decisão informada.",
        "heuristic": True,
    }


def _tokens(p):
    words = re.findall(r"[\wÀ-ÿ]{5,}", f"{p['title']} {p['description']}".lower())
    return {w for w in words if w not in STOPWORDS}


def _entities(p):
    """Multi-word capitalized sequences ≈ proper names (companies, partners).

    Normalized to the first two words so 'Mar Azul Hotéis' and
    'Mar Azul Hotéis & Resorts' match the same entity key.
    """
    # ". " between fields keeps capitalized runs from bridging title→description
    found = re.findall(r"[A-ZÁÉÍÓÚÂÊÔÃÕ][\wÀ-ÿ&]+(?:\s+(?:d[aeo]s?\s+)?[A-ZÁÉÍÓÚÂÊÔÃÕ][\wÀ-ÿ&]+)+",
                       f"{p['title']}. {p['description']}")
    keys = {}
    for e in found:
        if len(e) <= 8:
            continue
        key = " ".join(e.lower().split()[:2])
        keys.setdefault(key, e.strip())
    return keys


def heuristic_pair_check(pa, pb):
    """Collision/synergy detection between two projects of different verticals."""
    if pa["vertical"] == pb["vertical"]:
        return None
    ea, eb = _entities(pa), _entities(pb)
    shared_keys = {k for k in ea.keys() & eb.keys() if "azul" not in k.split()[0]}
    if shared_keys:
        ent = ea[sorted(shared_keys)[0]]
        return {
            "type": "Colisão",
            "title": f"Negociações paralelas com {ent}",
            "detail": (f"{pa['id']} ({pa['vertical']}) e {pb['id']} ({pb['vertical']}) citam a mesma "
                       f"contraparte — {ent} — em frentes separadas. Risco de condições conflitantes "
                       "e perda de alavancagem de negociação."),
            "recommendation": "Unificar a frente de negociação e alinhar as duas verticais antes de qualquer assinatura.",
            "severity": "média",
            "value_note": "Estimativa de valor pendente de validação pelas áreas.",
        }
    ta, tb = _tokens(pa), _tokens(pb)
    for theme, kws in THEME_GROUPS.items():
        ka = {k for k in kws if k in ta}
        kb = {k for k in kws if k in tb}
        if len(ka & kb) >= 2:
            return {
                "type": "Sinergia",
                "title": f"Iniciativas semelhantes em paralelo ({pa['id']} × {pb['id']})",
                "detail": (f"Os dois projetos compartilham o mesmo tema ({', '.join(sorted(ka & kb))}) "
                           "em verticais diferentes. Desenvolvidos separadamente, duplicam esforço e "
                           "fragmentam a proposta da marca."),
                "recommendation": "Aproximar os dois times para avaliar uma solução única com governança conjunta.",
                "severity": "média",
                "value_note": "Estimativa de valor pendente de validação pelas áreas.",
            }
    return None


GENERIC_TRANSCRIPT = (
    "[Transcrição simulada — demo]\n"
    "Participantes discutem o andamento do projeto, os principais riscos e os próximos passos. "
    "Ficou combinado consolidar as informações pendentes e retornar ao grupo com uma proposta "
    "de encaminhamento na próxima semana."
)


def heuristic_extraction(meeting):
    """Fallback extraction for meetings without a pre-written mock analysis."""
    who = meeting["attendees"][0] if meeting["attendees"] else None
    return {
        "decisions": ["Seguir com o plano discutido e revisar o andamento na próxima reunião do grupo."],
        "actions": [
            {"desc": "Consolidar as informações pendentes discutidas na reunião", "owner": who, "due_day": 5},
            {"desc": "Circular resumo da reunião com os envolvidos", "owner": None, "due_day": 2},
        ],
        "open_questions": ["Há dependências de outras verticais ainda não mapeadas?"],
        "heuristic": True,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Live AI — Anthropic API (optional; silently falls back to mock on any failure)
# ─────────────────────────────────────────────────────────────────────────────

LIVE_MODEL = os.environ.get("TORRE_MODEL", "claude-opus-4-8")


def _llm_json(prompt, schema, max_tokens=1600):
    import anthropic  # imported lazily; absence simply falls back to mock
    client = anthropic.Anthropic()
    msg = client.messages.create(
        model=LIVE_MODEL,
        max_tokens=max_tokens,
        output_config={"format": {"type": "json_schema", "schema": schema},
                       "effort": "low"},
        messages=[{"role": "user", "content": prompt}],
    )
    text = next(b.text for b in msg.content if b.type == "text")
    return json.loads(text)


ANALYSIS_SCHEMA = {
    "type": "object",
    "properties": {
        "score": {"type": "integer"},
        "segments": {"type": "array", "items": {"type": "string"}},
        "brand_angle": {"type": "string"},
        "contributions": {"type": "array", "items": {"type": "string"}},
        "deadline_note": {"type": "string"},
        "decision_near": {"type": "boolean"},
        "strategic": {"type": "boolean"},
    },
    "required": ["score", "segments", "brand_angle", "contributions",
                 "deadline_note", "decision_near", "strategic"],
    "additionalProperties": False,
}

PAIR_SCHEMA = {
    "type": "object",
    "properties": {
        "finding": {"type": "string", "enum": ["colisao", "sinergia", "nenhum"]},
        "title": {"type": "string"},
        "detail": {"type": "string"},
        "recommendation": {"type": "string"},
        "severity": {"type": "string", "enum": ["baixa", "média", "alta"]},
    },
    "required": ["finding", "title", "detail", "recommendation", "severity"],
    "additionalProperties": False,
}

EXTRACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "decisions": {"type": "array", "items": {"type": "string"}},
        "actions": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "desc": {"type": "string"},
                "owner": {"type": ["string", "null"]},
                "due_day": {"type": ["integer", "null"]},
            },
            "required": ["desc", "owner", "due_day"],
            "additionalProperties": False,
        }},
        "open_questions": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["decisions", "actions", "open_questions"],
    "additionalProperties": False,
}


def analyze_project(p):
    """Stage 1 (Detect): score a project for marketing relevance."""
    if st.session_state.get("live_ai"):
        try:
            prompt = (
                "Você é a 'Torre de Controle da Marca' de uma companhia aérea brasileira. "
                "Analise o projeto abaixo, criado por uma unidade de negócio, do ponto de vista "
                "de marketing e marca. Responda em português.\n\n"
                f"Projeto: {p['title']}\nVertical: {p['vertical']}\n"
                f"Descrição: {p['description']}\n"
                f"Próxima decisão: {p.get('deadline_note') or 'não informada'}\n\n"
                "Retorne: score 0-100 de relevância para marketing; segmentos de clientes afetados; "
                "implicação de marca (brand_angle, 1-2 frases); 2-3 contribuições concretas que "
                "marketing poderia dar NESTA fase; deadline_note (janela de decisão, 1 frase); "
                "decision_near (decisão em ~3 semanas ou menos); strategic (longa duração ou "
                "importância estratégica de marca)."
            )
            out = _llm_json(prompt, ANALYSIS_SCHEMA)
            score = max(0, min(100, int(out["score"])))
            return {
                "score": score,
                "tier": tier_for(score, out["decision_near"], out["strategic"]),
                "segments": out["segments"][:3],
                "brand_angle": out["brand_angle"],
                "contributions": out["contributions"][:3],
                "deadline_note": out["deadline_note"],
                "heuristic": False,
            }
        except Exception:
            pass  # silent fallback so a demo never breaks (spec §7)
    return heuristic_analysis(p["title"], p["description"], p.get("deadline_note"))


def pair_check(pa, pb):
    """Stage 1 (Detect): collision/synergy between two projects."""
    if st.session_state.get("live_ai"):
        try:
            prompt = (
                "Compare dois projetos de verticais diferentes de uma companhia aérea. "
                "Identifique se há COLISÃO (esforços/contratos conflitantes ou duplicados) ou "
                "SINERGIA (ideias semelhantes que seriam mais fortes juntas). Responda em português.\n\n"
                f"Projeto A ({pa['id']}, {pa['vertical']}): {pa['title']} — {pa['description']}\n\n"
                f"Projeto B ({pb['id']}, {pb['vertical']}): {pb['title']} — {pb['description']}"
            )
            out = _llm_json(prompt, PAIR_SCHEMA)
            if out["finding"] == "nenhum":
                return None
            return {
                "type": "Colisão" if out["finding"] == "colisao" else "Sinergia",
                "title": out["title"], "detail": out["detail"],
                "recommendation": out["recommendation"], "severity": out["severity"],
                "value_note": "Estimativa de valor pendente de validação pelas áreas.",
            }
        except Exception:
            pass
    return heuristic_pair_check(pa, pb)


def extract_transcript(meeting):
    """Stage 4 (Capture): decisions / actions / open questions from a transcript."""
    if meeting.get("mock_extraction"):
        return dict(meeting["mock_extraction"])
    if st.session_state.get("live_ai"):
        try:
            prompt = (
                "Extraia da transcrição de reunião abaixo: decisões tomadas; itens de ação com "
                "dono e prazo (use null quando NÃO explicitados — nunca invente dono ou prazo; "
                "due_day = dias a partir de hoje); e perguntas em aberto. Responda em português.\n\n"
                + meeting.get("transcript", "")
            )
            return _llm_json(prompt, EXTRACTION_SCHEMA)
        except Exception:
            pass
    return heuristic_extraction(meeting)


# ─────────────────────────────────────────────────────────────────────────────
# Seed data (all companies, contracts and people are fictional — spec §12)
# ─────────────────────────────────────────────────────────────────────────────

def seed_state():
    ss = st.session_state
    ss.day = 0
    ss.live_ai = ss.get("live_ai", False)
    ss.counters = {"P": 9, "F": 3, "M": 5, "A": 5, "S": 2}

    ss.projects = [
        {
            "id": "AZ-001", "title": "Pacotes Nordeste Verão 2027", "vertical": "Azul Viagens",
            "lead": "Fernanda Rocha", "created_day": -5,
            "description": ("Negociação de bloqueio de quartos e tarifas exclusivas com a rede "
                            "Mar Azul Hotéis & Resorts para os pacotes de verão no Nordeste. "
                            "Inclui condições de exclusividade para o canal Azul Viagens e metas "
                            "de ocupação por praça."),
            "links": {"Drive": "https://exemplo.com/drive/pacotes-nordeste",
                      "Jira": "https://exemplo.com/jira/VIA-2027"},
            "files": ["briefing-pacotes-nordeste-2027.pdf", "planilha-tarifas-v3.xlsx"],
            "collaborators": ["Fernanda Rocha", "Equipe Comercial Viagens"],
            "deadline_note": "Fechamento de tarifas em 3 semanas", "deadline_day": 21,
            "mkt_involved_day": None,
            "analysis": {
                "score": 82, "tier": "convocar",
                "segments": ["Lazer", "Famílias"],
                "brand_angle": ("Pacote-vitrine do verão: a negociação define preço percebido e "
                                "experiência de hospedagem associados à marca na alta temporada."),
                "contributions": [
                    "Trazer dados de elasticidade e conversão das campanhas de verão anteriores antes do fechamento de tarifas.",
                    "Negociar cláusulas de co-marketing (mídia compartilhada) junto com o contrato comercial.",
                    "Definir a promessa de experiência dos pacotes junto com o produto, não depois.",
                ],
                "deadline_note": "Decisão de tarifas em ~3 semanas — janela curta para influenciar.",
                "memory_note": ("Memória institucional: em Pacotes Nordeste 2025, a tarifa fechada sem "
                                "marketing gerou retrabalho de campanha (6 semanas). Decisão registrada: "
                                "envolver marketing antes do fechamento comercial."),
                "heuristic": False,
            },
        },
        {
            "id": "AZ-002", "title": "Hub de Distribuição Nordeste", "vertical": "Azul Logística",
            "lead": "Carlos Menezes", "created_day": -4,
            "description": ("Contrato de armazenagem e distribuição last-mile utilizando a "
                            "infraestrutura das propriedades da rede Mar Azul Hotéis & Resorts "
                            "como pontos de apoio no litoral. Assinatura prevista para as "
                            "próximas duas semanas."),
            "links": {"Docs": "https://exemplo.com/docs/hub-nordeste"},
            "files": ["minuta-contrato-armazenagem.docx"],
            "collaborators": ["Carlos Menezes", "Jurídico Logística"],
            "deadline_note": "Assinatura do contrato em 2 semanas", "deadline_day": 14,
            "mkt_involved_day": None,
            "analysis": {
                "score": 68, "tier": "convocar",  # elevated by collision F-01
                "segments": ["Clientes B2B", "E-commerce parceiro"],
                "brand_angle": ("Operação com contraparte compartilhada com Azul Viagens — risco de "
                                "condições conflitantes com a mesma rede hoteleira."),
                "contributions": [
                    "Verificar sobreposição com a negociação de Viagens junto ao mesmo grupo hoteleiro.",
                    "Avaliar exposição da marca Azul nos pontos de apoio (sinalização, uniformes, frota).",
                ],
                "deadline_note": "Assinatura em ~2 semanas — alinhar antes de assinar.",
                "heuristic": False,
            },
        },
        {
            "id": "AZ-003", "title": "Fidelidade B2B para Embarcadores", "vertical": "Azul Logística",
            "lead": "Carlos Menezes", "created_day": -8,
            "description": ("Programa de fidelidade para embarcadores: pontos por quilo transportado, "
                            "tiers de benefícios (prioridade de embarque de carga, descontos progressivos) "
                            "e resgate em serviços. Plataforma própria em avaliação."),
            "links": {"Docs": "https://exemplo.com/docs/fidelidade-embarcadores"},
            "files": ["mecanica-pontos-v1.pdf"],
            "collaborators": ["Carlos Menezes", "Equipe Cargo"],
            "deadline_note": "Definição da mecânica de pontos em 5 semanas", "deadline_day": 35,
            "mkt_involved_day": None,
            "analysis": {
                "score": 71, "tier": "envolver",
                "segments": ["Clientes B2B", "Embarcadores"],
                "brand_angle": ("Um segundo 'programa de fidelidade Azul' nascendo fora da arquitetura "
                                "do programa principal pode fragmentar a proposta da marca."),
                "contributions": [
                    "Alinhar mecânica e nomenclatura à arquitetura do Azul Fidelidade.",
                    "Compartilhar aprendizados de tiers e resgate do programa de passageiros.",
                ],
                "deadline_note": "Mecânica de pontos definida em ~5 semanas.",
                "heuristic": False,
            },
        },
        {
            "id": "AZ-004", "title": "Clube Azul Agências Parceiras", "vertical": "Azul Viagens",
            "lead": "Fernanda Rocha", "created_day": -6,
            "description": ("Clube de vantagens para agências de viagem parceiras: pontos por venda, "
                            "tiers com benefícios comerciais e resgate em capacitação e mídia "
                            "cooperada. Estudo de plataforma em andamento."),
            "links": {"Drive": "https://exemplo.com/drive/clube-agencias"},
            "files": ["proposta-clube-agencias.pptx"],
            "collaborators": ["Fernanda Rocha", "Canais Indiretos"],
            "deadline_note": "Apresentação à diretoria em 6 semanas", "deadline_day": 42,
            "mkt_involved_day": None,
            "analysis": {
                "score": 66, "tier": "envolver",
                "segments": ["Agências parceiras", "Trade"],
                "brand_angle": ("Mecânica quase idêntica ao programa B2B da Logística — oportunidade "
                                "de plataforma única com duas 'skins'."),
                "contributions": [
                    "Unificar a plataforma com o programa de embarcadores da Logística.",
                    "Definir identidade do clube dentro do guarda-chuva da marca Azul.",
                ],
                "deadline_note": "Vai à diretoria em ~6 semanas.",
                "heuristic": False,
            },
        },
        {
            "id": "AZ-005", "title": "Cartão Co-branded Azul 2.0", "vertical": "Azul Fidelidade",
            "lead": "Beatriz Nunes", "created_day": -3,
            "description": ("Renegociação da parceria do cartão co-branded com o banco emissor "
                            "(Banco Horizonte, fictício) e redesenho completo dos benefícios: novos "
                            "tiers, acúmulo acelerado e experiências exclusivas. Projeto de 8 meses "
                            "até o relançamento."),
            "links": {"Drive": "https://exemplo.com/drive/cobranded-2",
                      "Figma": "https://exemplo.com/figma/cartao-azul"},
            "files": ["contrato-atual-resumo.pdf", "benchmark-cartoes.xlsx"],
            "collaborators": ["Beatriz Nunes", "Rafael Lima"],
            "deadline_note": "Benefícios definidos em 6 semanas; contrato renovado em 4 meses",
            "deadline_day": 42, "mkt_involved_day": -1,
            "analysis": {
                "score": 91, "tier": "embarcar",
                "segments": ["Membros do programa", "Alta renda"],
                "brand_angle": ("Produto-símbolo da marca no bolso do cliente por anos: benefícios, "
                                "posicionamento e contrato definem a experiência Azul diária."),
                "contributions": [
                    "Embarcar uma pessoa de marketing no squad durante os 8 meses do projeto.",
                    "Definir posicionamento e arquitetura de benefícios desde a fase de contrato.",
                    "Garantir cláusulas de uso de marca e co-marketing na renegociação com o emissor.",
                ],
                "deadline_note": "Definições estruturais nas próximas 6 semanas.",
                "heuristic": False,
            },
        },
        {
            "id": "AZ-006", "title": "Remarcação Self-service no App", "vertical": "Experiência do Cliente",
            "lead": "Renata Farias", "created_day": -7,
            "description": ("Novo fluxo de remarcação de voos direto no app, sem contato com a "
                            "central. Redução esperada de 30% nos chamados de remarcação."),
            "links": {"Jira": "https://exemplo.com/jira/EXP-441"},
            "files": [],
            "collaborators": ["Renata Farias", "Squad App"],
            "deadline_note": "Release no app em 2 meses", "deadline_day": 60,
            "mkt_involved_day": None,
            "analysis": {
                "score": 41, "tier": "informar",
                "segments": ["Clientes digitais"],
                "brand_angle": ("Melhoria incremental de jornada; tom de voz das mensagens do fluxo "
                                "toca a experiência da marca."),
                "contributions": [
                    "Revisar copy e tom de voz das telas e notificações do novo fluxo.",
                    "Avaliar comunicação da novidade nos canais proprietários.",
                ],
                "deadline_note": "Release em ~2 meses — sem urgência de decisão.",
                "heuristic": False,
            },
        },
        {
            "id": "AZ-007", "title": "Migração do Data Warehouse", "vertical": "TI & Digital",
            "lead": "Tiago Alves", "created_day": -9,
            "description": ("Migração da plataforma de dados corporativa para nova infraestrutura em "
                            "nuvem. Projeto técnico interno, sem interface com cliente final."),
            "links": {"GitHub": "https://exemplo.com/github/dw-migration"},
            "files": [],
            "collaborators": ["Tiago Alves"],
            "deadline_note": "", "deadline_day": None,
            "mkt_involved_day": None,
            "analysis": {
                "score": 12, "tier": "monitorar",
                "segments": ["—"],
                "brand_angle": "Sem implicação direta de marca ou cliente nesta fase.",
                "contributions": ["Nenhuma ação de marketing necessária agora."],
                "deadline_note": "Sem janela de decisão relevante para marketing.",
                "heuristic": False,
            },
        },
        {
            "id": "AZ-008", "title": "Nova Rota Campinas ↔ Montevidéu", "vertical": "Malha & Rotas",
            "lead": "Otávio Ramos", "created_day": -2,
            "description": ("Abertura de rota internacional VCP–MVD com 4 frequências semanais a "
                            "partir do verão. Publicação da malha e abertura de vendas previstas "
                            "para as próximas 6 semanas."),
            "links": {"Docs": "https://exemplo.com/docs/rota-vcp-mvd"},
            "files": ["estudo-demanda-mvd.pdf"],
            "collaborators": ["Otávio Ramos", "Planejamento de Malha"],
            "deadline_note": "Publicação da malha em 6 semanas", "deadline_day": 42,
            "mkt_involved_day": None,
            "analysis": {
                "score": 78, "tier": "convocar",
                "segments": ["Viajantes da nova rota", "Corporativo"],
                "brand_angle": ("Lançamento de rota é momento de marca: a comunicação precisa nascer "
                                "junto com a abertura de vendas, não depois."),
                "contributions": [
                    "Planejar campanha de lançamento antes da publicação da malha.",
                    "Coordenar anúncio com parceiros de destino (turismo de Montevidéu).",
                ],
                "deadline_note": "Malha publicada em ~6 semanas; anúncio precisa estar pronto antes.",
                "heuristic": False,
            },
        },
    ]

    ss.findings = [
        {
            "id": "F-01", "type": "Colisão", "projects": ["AZ-001", "AZ-002"],
            "title": "Negociação dupla com a rede Mar Azul Hotéis & Resorts",
            "detail": ("Azul Viagens negocia bloqueio de quartos e tarifas exclusivas enquanto "
                       "Azul Logística negocia contrato de armazenagem e last-mile com o MESMO grupo "
                       "hoteleiro — em frentes separadas, sem visibilidade mútua. Risco de condições "
                       "comerciais conflitantes e de perda de alavancagem em ambas as mesas."),
            "recommendation": ("Unificar a frente de negociação com o grupo Mar Azul antes das "
                               "assinaturas (Viagens fecha em 3 semanas; Logística em 2). A Torre "
                               "propôs reunião conjunta com as duas verticais e marketing."),
            "severity": "alta", "source": "IA",
            "value_note": "R$ 1,2 mi/ano em alavancagem de negociação (estimativa demo — em produção, validada pelas áreas).",
        },
        {
            "id": "F-02", "type": "Sinergia", "projects": ["AZ-003", "AZ-004"],
            "title": "Dois programas de fidelidade B2B nascendo em paralelo",
            "detail": ("Logística (embarcadores) e Viagens (agências parceiras) estão desenhando "
                       "programas de pontos B2B com mecânica quase idêntica — pontos por volume, "
                       "tiers e resgate — em plataformas separadas. Construídos isoladamente, "
                       "duplicam o custo de build e fragmentam a proposta B2B da marca."),
            "recommendation": ("Plataforma única com duas 'skins' e governança conjunta das verticais "
                               "com marketing. Avaliar arquitetura dentro do guarda-chuva Azul Fidelidade."),
            "severity": "média", "source": "IA",
            "value_note": "R$ 800 mil em build evitado (estimativa demo — em produção, validada pelas áreas).",
        },
    ]

    ss.meetings = [
        {
            "id": "M-00", "title": "Comitê de Marca — revisão de junho",
            "related": [], "finding": None,
            "attendees": ["Camila Duarte", "Marina Costa", "Juliana Prado", "Renata Farias", "Carlos Menezes"],
            "day": -6, "time": "10:00", "source": "IA", "ai_listening": True,
            "status": "analisada",
            "agenda": "Revisão mensal: diretrizes de marca por vertical, pesquisa de clientes corporativos e catálogo de materiais.",
            "transcript": GENERIC_TRANSCRIPT,
            "decisions": ["Atualizar as diretrizes de marca das verticais até a próxima revisão.",
                          "Priorizar a pesquisa de satisfação dos clientes corporativos."],
            "open_questions": [],
        },
        {
            "id": "M-01", "title": "Frente única de negociação — Mar Azul Hotéis",
            "related": ["AZ-001", "AZ-002"], "finding": "F-01",
            "attendees": ["Fernanda Rocha", "Carlos Menezes", "Marina Costa"],
            "day": 2, "time": "14:00", "source": "IA", "ai_listening": True,
            "status": "proposta",
            "agenda": ("1) Colisão detectada: duas negociações paralelas com o grupo Mar Azul "
                       "(quartos/tarifas × armazenagem/last-mile). 2) Condições já sinalizadas em cada "
                       "mesa. 3) Proposta de frente única e responsável pela negociação. 4) Cláusulas "
                       "de co-marketing e uso de marca. Contexto anexado pela Torre: resumo dos dois "
                       "projetos + caso semelhante de 2025."),
        },
        {
            "id": "M-02", "title": "Plano de lançamento — rota VCP ↔ MVD",
            "related": ["AZ-008"], "finding": None,
            "attendees": ["Otávio Ramos", "Pedro Sanches"],
            "day": 4, "time": "11:00", "source": "IA", "ai_listening": True,
            "status": "proposta",
            "agenda": ("1) Calendário: publicação da malha e abertura de vendas. 2) Campanha de "
                       "lançamento e canais. 3) Parcerias de destino (Montevidéu). Contexto anexado "
                       "pela Torre: estudo de demanda + comunicação da última rota internacional."),
        },
        {
            "id": "M-03", "title": "Kickoff — Cartão Co-branded Azul 2.0",
            "related": ["AZ-005"], "finding": None,
            "attendees": ["Beatriz Nunes", "Rafael Lima", "Camila Duarte"],
            "day": -1, "time": "09:30", "source": "IA", "ai_listening": True,
            "status": "realizada",
            "agenda": "Kickoff do redesenho do cartão: escopo, cronograma de 8 meses e frentes de trabalho.",
            "transcript": (
                "[Transcrição simulada — demo]\n"
                "Beatriz Nunes: nosso prazo-guia é a renovação do contrato com o Banco Horizonte em "
                "quatro meses. O redesenho dos benefícios precisa estar fechado antes disso.\n"
                "Rafael Lima: consigo mapear os benefícios dos cartões concorrentes até o fim da "
                "próxima semana. Uso o benchmark que começamos no trimestre passado.\n"
                "Camila Duarte: importante: marketing entra desde a definição de benefícios e "
                "posicionamento, não só no lançamento. Ficou acordado.\n"
                "Beatriz Nunes: fechado. Também precisamos levantar as cláusulas de marca do contrato "
                "atual com o emissor — alguém do jurídico ou do time precisa assumir isso.\n"
                "Rafael Lima: e a proposta de novos tiers de benefícios, Beatriz, fica com você? "
                "Beatriz Nunes: fica comigo, mas ainda sem data — depende do benchmark.\n"
                "Camila Duarte: duas perguntas em aberto: o programa de pontos atual migra "
                "integralmente para o novo cartão? E qual o orçamento de lançamento para o Q1 2027?"
            ),
            "mock_extraction": {
                "decisions": [
                    "O redesenho dos benefícios será concluído antes da renovação do contrato com o Banco Horizonte.",
                    "Marketing participa desde a definição de benefícios e posicionamento — não apenas no lançamento.",
                ],
                "actions": [
                    {"desc": "Mapear benefícios dos cartões concorrentes (benchmark)", "owner": "Rafael Lima", "due_day": 5},
                    {"desc": "Levantar cláusulas de marca no contrato atual com o banco emissor", "owner": None, "due_day": 7},
                    {"desc": "Preparar proposta de novos tiers de benefícios", "owner": "Beatriz Nunes", "due_day": None},
                ],
                "open_questions": [
                    "O programa de pontos atual será migrado integralmente para o novo cartão?",
                    "Qual o orçamento de lançamento disponível para o Q1 2027?",
                ],
            },
        },
        {
            "id": "M-04", "title": "Revisão mensal Viagens × Marketing",
            "related": [], "finding": None,
            "attendees": ["Fernanda Rocha", "Marina Costa", "Pedro Sanches"],
            "day": 7, "time": "15:00", "source": "manual", "ai_listening": False,
            "status": "confirmada",
            "agenda": "Pauta definida pela líder: calendário de campanhas do trimestre e pendências de trade.",
        },
    ]

    ss.actions = [
        {"id": "A-01", "desc": "Enviar diretrizes de marca atualizadas para a vertical Logística",
         "owner": "Juliana Prado", "due_day": 1, "done": False, "done_day": None,
         "origin": "M-00", "base_status": "pendente", "rescued": False},
        {"id": "A-02", "desc": "Consolidar pesquisa de satisfação dos clientes corporativos",
         "owner": "Renata Farias", "due_day": -1, "done": False, "done_day": None,
         "origin": "M-00", "base_status": "pendente", "rescued": False},
        {"id": "A-03", "desc": "Validar estimativa de economia da negociação unificada Mar Azul",
         "owner": "Carlos Menezes", "due_day": 3, "done": False, "done_day": None,
         "origin": "M-00", "base_status": "em andamento", "rescued": False},
        {"id": "A-04", "desc": "Atualizar catálogo de materiais de marca das verticais",
         "owner": "Marina Costa", "due_day": -2, "done": True, "done_day": -1,
         "origin": "M-00", "base_status": "concluído", "rescued": True},
    ]

    ss.staffing = [
        {
            "id": "S-01", "project": "AZ-005", "source": "IA",
            "rationale": ("Score 91 + projeto de 8 meses com decisões estruturais de marca "
                          "(benefícios, posicionamento, contrato com emissor). Critério 🔴 Embarcar: "
                          "presença contínua > reuniões pontuais."),
            "effort": "~50% de dedicação por 8 meses",
            "candidates": [
                {"name": "Rafael Lima", "match": 92,
                 "why": "Liderou o relançamento do programa de pontos; conhece o emissor e o produto cartão."},
                {"name": "Marina Costa", "match": 74,
                 "why": "Forte em negociação de parcerias; sem repertório específico de cartões."},
                {"name": "Juliana Prado", "match": 58,
                 "why": "Maior disponibilidade do time; repertório B2B e branding."},
            ],
            "decision": None, "decided_person": None, "decline_reason": None,
        },
    ]

    ss.loads = {n: PEOPLE[n]["load"] for n in MARKETING_TEAM}
    ss.assignments = []   # {person, project, effort, source}


def next_id(prefix):
    n = st.session_state.counters[prefix]
    st.session_state.counters[prefix] = n + 1
    return f"{'AZ' if prefix == 'P' else prefix}-{n:03d}" if prefix == "P" else f"{prefix}-{n:02d}"


def get_project(pid):
    return next((p for p in st.session_state.projects if p["id"] == pid), None)


def mark_involved(pid, day=None):
    p = get_project(pid)
    if p is not None and p.get("mkt_involved_day") is None:
        p["mkt_involved_day"] = st.session_state.day if day is None else day


# ─────────────────────────────────────────────────────────────────────────────
# Follow-through rules (spec §4.5) — deterministic, intentionally NOT AI
# ─────────────────────────────────────────────────────────────────────────────

def action_state(a):
    """Return (status_key, status_label, nudge_html)."""
    day = st.session_state.day
    if a["done"]:
        return "concluido", "✅ concluído", ""
    due = a["due_day"]
    if due is None:
        return "sem_prazo", "⏳ sem prazo definido", (
            f'<div class="nudge" style="color:{AMBER};">🔔 A Torre pede um prazo para acompanhar este item.</div>')
    late = day - due
    if late >= 3:
        return "travado", "🚩 travado", (
            f'<div class="nudge" style="color:{RED};">🚩 Travado há {late} dias — sinalizado no painel '
            f'executivo. A Torre sugere uma reunião de destravamento.</div>')
    if late >= 1:
        return "atrasado", "⏰ atrasado", (
            f'<div class="nudge" style="color:{RED};">🔔 {late} dia(s) de atraso — lembrete reenviado '
            f'com a liderança em cópia.</div>')
    if due - day <= 1:
        return "quase", a["base_status"], (
            f'<div class="nudge" style="color:{AMBER};">🔔 Lembrete suave enviado — vence em '
            f'{"hoje" if due == day else "1 dia"}.</div>')
    return "ok", a["base_status"], ""


# ─────────────────────────────────────────────────────────────────────────────
# Shared render helpers
# ─────────────────────────────────────────────────────────────────────────────

def tier_chip(tier_key, score=None):
    t = TIERS[tier_key]
    s = f" · {score}" if score is not None else ""
    return f'<span class="tier tier-{tier_key}">{t["emoji"]} {t["label"]}{s}</span>'


def page_header(kicker, title, sub="", persona=""):
    p = f'<div class="tc-note">👤 {esc(persona)}</div>' if persona else ""
    H(f'<div class="pagehead"><div class="kicker">{esc(kicker)}</div>'
      f'<div class="tc-h2">{esc(title)}</div>'
      f'<div class="tc-sub">{esc(sub)}</div>{p}</div>')


def project_card(p, show_analysis_chip=True):
    links = "".join(
        f'<a class="pill" href="{esc(u)}" target="_blank">🔗 {esc(n)}</a>' if str(u).startswith("http")
        else f'<span class="pill">🔗 {esc(n)}</span>'
        for n, u in (p.get("links") or {}).items())
    collabs = "".join(f'<span class="chip">👤 {esc(c)}</span>' for c in p.get("collaborators", []))
    files = "".join(f'<span class="filechip">📎 {esc(f)}</span>' for f in p.get("files", []))
    embedded = ""
    emb = next((a for a in st.session_state.assignments if a["project"] == p["id"]), None)
    if emb:
        embedded = f'<span class="chip" style="background:#E8F3EC;color:{GREEN};">🧑‍✈️ {esc(emb["person"])} embarcado(a)</span>'
    watching = ""
    if p.get("mkt_involved_day") is not None:
        watching = '<span class="chip" style="background:#EAF2FE;color:#155ABF;">🎯 Marketing acompanhando</span>'
    an = p.get("analysis") or {}
    chip = tier_chip(an.get("tier", "monitorar"), an.get("score")) if (show_analysis_chip and an) else ""
    deadline = f'⏳ {esc(p["deadline_note"])}' if p.get("deadline_note") else "Sem prazo informado"
    body_rows = ""
    if links:
        body_rows += f'<div class="bp-row">{links}</div>'
    if collabs or embedded or watching:
        body_rows += f'<div class="bp-row">{collabs}{embedded}{watching}</div>'
    if files:
        body_rows += f'<div class="bp-row">{files}</div>'
    H(f'<div class="bp">'
      f'<div class="bp-strip"><span class="bp-code">✈ {esc(p["id"])}</span>'
      f'<span class="bp-vert">{esc(p["vertical"])}</span></div>'
      f'<div class="bp-body"><div class="bp-title">{esc(p["title"])}</div>'
      f'<div class="bp-desc">{esc(p["description"])}</div>{body_rows}</div>'
      f'<div class="bp-foot"><span class="bp-lead">🧭 {esc(p["lead"])}</span>'
      f'<span class="bp-deadline">{deadline}</span>{chip}</div></div>')


def meeting_card(m):
    src = ('<span class="src src-ia">🤖 proposta pela Torre</span>' if m["source"] == "IA"
           else '<span class="src src-manual">✋ convocada manualmente</span>')
    status = f'<span class="status-pill st-{m["status"]}">{m["status"]}</span>'
    rel = " · ".join(m["related"]) if m["related"] else "pauta geral"
    att = "".join(f'<span class="chip">👤 {esc(a)}</span>' for a in m["attendees"])
    listening = ' · 🎙 Torre presente (transcrição)' if m.get("ai_listening") else ""
    H(f'<div class="meet"><div class="meet-strip">'
      f'<span class="bp-code">🤝 {esc(m["id"])} · {fmt_day(m["day"])} às {esc(m["time"])}</span>'
      f'<span>{src} {status}</span></div>'
      f'<div class="meet-body"><div class="bp-title">{esc(m["title"])}</div>'
      f'<div class="tc-note" style="margin-bottom:6px;">🎫 {esc(rel)}{listening}</div>'
      f'<div class="bp-row">{att}</div>'
      f'<div class="bp-desc" style="margin-bottom:0;"><b>Pauta:</b> {esc(m["agenda"])}</div>'
      f'</div></div>')


def finding_card(f, with_meeting_note=True):
    is_col = f["type"] == "Colisão"
    css = "finding-col" if is_col else "finding-syn"
    icon = "⚠️ Colisão" if is_col else "🤝 Sinergia"
    color = RED if is_col else GREEN
    projs = " × ".join(f["projects"])
    src = "🤖 detectada pela Torre" if f.get("source") == "IA" else "✋ vínculo manual (em análise pela Torre)"
    note = ""
    if with_meeting_note and is_col:
        linked = next((m for m in st.session_state.meetings if m.get("finding") == f["id"]), None)
        if linked:
            note = (f'<div class="fmeta" style="margin-top:8px;">🤝 Reunião {esc(linked["id"])} '
                    f'({esc(linked["status"])}) vinculada a esta colisão.</div>')
    H(f'<div class="finding {css}">'
      f'<div style="color:{color};font-weight:700;font-size:12.5px;margin-bottom:2px;">{icon} · severidade {esc(f["severity"])} · {src}</div>'
      f'<div class="ftitle">{esc(f["title"])}</div>'
      f'<div class="fmeta">🎫 {esc(projs)} · 💰 {esc(f.get("value_note", ""))}</div>'
      f'<div class="fbody">{esc(f["detail"])}</div>'
      f'<div class="freco">✅ Recomendação: {esc(f["recommendation"])}</div>{note}</div>')


def bar_chart(title, rows, unit=""):
    """Single-measure horizontal bars — one hue (#1B6FE0), value at tip."""
    maxv = max((v for _, v in rows), default=0) or 1
    bars = "".join(
        f'<div class="bar-row" title="{esc(lbl)}: {v}{unit}"><div class="bar-label">{esc(lbl)}</div>'
        f'<div class="bar-track"><div class="bar-fill" style="width:{max(2, round(v / maxv * 100))}%;"></div>'
        f'<span class="bar-val">{v}{unit}</span></div></div>'
        for lbl, v in rows)
    H(f'<div class="chart"><div class="ctitle">{esc(title)}</div>{bars}</div>')


def run_pair_scan(new_project):
    """Compare a new project against existing ones (different verticals only)."""
    hits = []
    for other in st.session_state.projects:
        if other["id"] == new_project["id"]:
            continue
        existing = {frozenset(f["projects"]) for f in st.session_state.findings}
        if frozenset({other["id"], new_project["id"]}) in existing:
            continue
        res = pair_check(new_project, other)
        if res:
            fid = next_id("F")
            st.session_state.findings.append({
                "id": fid, "projects": [other["id"], new_project["id"]],
                "source": "IA", **res,
            })
            hits.append(res)
            if res["type"] == "Colisão":
                mid = next_id("M")
                st.session_state.meetings.append({
                    "id": mid, "title": f"Alinhamento urgente: {res['title'][:60]}",
                    "related": [other["id"], new_project["id"]], "finding": fid,
                    "attendees": [other["lead"], new_project["lead"], "Marina Costa"],
                    "day": st.session_state.day + 2, "time": "10:00",
                    "source": "IA", "ai_listening": True, "status": "proposta",
                    "agenda": ("Pauta rascunhada pela Torre: 1) colisão detectada entre os projetos; "
                               "2) condições em cada frente; 3) proposta de alinhamento. "
                               f"Recomendação: {res['recommendation']}"),
                })
    return hits


# ─────────────────────────────────────────────────────────────────────────────
# Pages
# ─────────────────────────────────────────────────────────────────────────────

def page_projetos():
    H('<div class="hero"><div class="plane">✈</div>'
      '<div class="kicker">Torre de Controle da Marca</div>'
      '<h1>Todo projeto nasce aqui — e a marca decola junto. 🛫</h1>'
      '<p>A área de projetos é onde cada vertical embarca suas iniciativas. A Torre lê a documentação, '
      'avalia a relevância para a marca e conecta marketing <b>antes</b> das decisões — nunca depois.</p></div>')

    page_header("Área de Projetos", "Embarcar projeto 🛫",
                "Crie o projeto com todas as informações em um só lugar. A Torre analisa na hora.",
                "Líderes de vertical e criadores de ideias")

    with st.form("embark_form", clear_on_submit=True):
        c1, c2 = st.columns([2, 1])
        title = c1.text_input("Nome do projeto *", placeholder="ex.: Nova parceria de milhas com varejo")
        vertical = c2.selectbox("Vertical *", VERTICAIS)
        c3, c4 = st.columns([1, 1])
        lead = c3.selectbox("Líder responsável *", ALL_NAMES)
        deadline_note = c4.text_input("Próxima decisão importante",
                                      placeholder="ex.: decisão de pricing em 3 semanas")
        description = st.text_area(
            "Descrição / documento do projeto *", height=140,
            placeholder=("Cole aqui o texto do projeto: objetivo, escopo, parceiros, contratos, prazos… "
                         "É este texto que a Torre analisa."))
        c5, c6, c7 = st.columns(3)
        link_gh = c5.text_input("Link GitHub", placeholder="https://…")
        link_drive = c6.text_input("Link Drive/Docs", placeholder="https://…")
        link_other = c7.text_input("Outro link (Figma, Jira…)", placeholder="https://…")
        collabs = st.multiselect("Colaboradores (diretório)", ALL_NAMES)
        extra_collabs = st.text_input("Outros colaboradores (separados por vírgula)")
        uploads = st.file_uploader("Anexos (briefings, planilhas, contratos)",
                                   accept_multiple_files=True)
        st.caption("📎 No protótipo, apenas o *nome* dos arquivos é registrado — a ingestão de conteúdo é item de roadmap.")
        submitted = st.form_submit_button("Embarcar projeto 🛫", type="primary")

    if submitted:
        if not title.strip() or not description.strip():
            st.error("Nome e descrição são obrigatórios para embarcar o projeto.")
        else:
            links = {}
            if link_gh.strip():
                links["GitHub"] = link_gh.strip()
            if link_drive.strip():
                links["Drive"] = link_drive.strip()
            if link_other.strip():
                links["Outro"] = link_other.strip()
            all_collabs = collabs + [c.strip() for c in extra_collabs.split(",") if c.strip()]
            m = re.search(r"(\d+)\s*(dia|semana|m[eê]s)", (deadline_note or "").lower())
            deadline_day = None
            if m:
                mult = 1 if m.group(2).startswith("dia") else 7 if m.group(2).startswith("semana") else 30
                deadline_day = st.session_state.day + int(m.group(1)) * mult
            pid = next_id("P")
            proj = {
                "id": pid, "title": title.strip(), "vertical": vertical, "lead": lead,
                "created_day": st.session_state.day, "description": description.strip(),
                "links": links, "files": [f.name for f in (uploads or [])],
                "collaborators": all_collabs or [lead],
                "deadline_note": deadline_note.strip(), "deadline_day": deadline_day,
                "mkt_involved_day": None,
            }
            proj["analysis"] = analyze_project(proj)
            st.session_state.projects.append(proj)
            hits = run_pair_scan(proj)
            st.toast(f"Projeto {pid} embarcado! 🛫", icon="✈️")
            t = proj["analysis"]["tier"]
            st.toast(f"Triagem da Torre: {TIERS[t]['emoji']} {TIERS[t]['label']} "
                     f"(score {proj['analysis']['score']})", icon="📡")
            for h in hits:
                icon = "⚠️" if h["type"] == "Colisão" else "🤝"
                st.toast(f"{icon} {h['type']} detectada: {h['title'][:70]}", icon=icon)
            st.rerun()

    st.write("")
    H(f'<div class="tc-h3">Projetos embarcados 🎫 <span class="tc-note">({len(st.session_state.projects)})</span></div>')
    st.caption("Cada cartão é um projeto vivo. A etiqueta no rodapé é a triagem da Torre — "
               "⚪ nada a fazer · 🔵 informar · 🟡 envolver · 🟠 convocar · 🔴 embarcar.")
    projs = sorted(st.session_state.projects, key=lambda p: p["id"], reverse=True)
    if not projs:
        H('<div class="empty"><div class="big">✈️</div>Nenhum projeto embarcado ainda.<br>'
          'Crie o primeiro acima — leva menos de um minuto.</div>')
    cols = st.columns(2)
    for i, p in enumerate(projs):
        with cols[i % 2]:
            project_card(p)
            if st.button("🗑 Excluir", key=f"del_{p['id']}",
                         help="No protótipo qualquer pessoa exclui; em produção, apenas quem criou."):
                st.session_state.projects = [q for q in st.session_state.projects if q["id"] != p["id"]]
                st.session_state.findings = [f for f in st.session_state.findings
                                             if p["id"] not in f["projects"]]
                st.toast(f"Projeto {p['id']} removido.", icon="🗑")
                st.rerun()
            st.write("")


def page_radar():
    page_header("Radar da Torre 📡", "O que está acontecendo em todas as verticais",
                "Briefs gerados pela Torre, ordenados por relevância. Colisões e sinergias aparecem primeiro.",
                "Time de Marketing — que também pode se convidar para qualquer projeto")

    legend = " &nbsp; ".join(
        f'<span class="tier tier-{k}" title="{TIERS[k]["hint"]}">{TIERS[k]["emoji"]} {TIERS[k]["label"]}</span>'
        for k in TIER_ORDER)
    H(f'<div style="margin-bottom:14px;">{legend} <span class="tc-note">— passe o mouse para ver os critérios</span></div>')

    findings = st.session_state.findings
    if findings:
        H('<div class="tc-h3">Alertas entre verticais</div>')
        st.caption("O que nenhuma vertical consegue ver sozinha: a Torre compara todos os projetos entre si.")
        for f in findings:
            finding_card(f)
        st.write("")

    H('<div class="tc-h3">Fila de briefs 🎫</div>')
    ranked = sorted((p for p in st.session_state.projects
                     if p.get("analysis") and p["analysis"]["score"] >= 25),
                    key=lambda p: -p["analysis"]["score"])
    if not ranked:
        H('<div class="empty"><div class="big">📡</div>Nada no radar por enquanto.</div>')
    for p in ranked:
        an = p["analysis"]
        override = an.get("override")
        eff_tier = override["tier"] if override else an["tier"]
        segs = "".join(f'<span class="chip">{esc(s)}</span>' for s in an["segments"])
        contribs = "".join(f"<li>{esc(c)}</li>" for c in an["contributions"])
        source_label = ("análise heurística — modo demo" if an.get("heuristic")
                        else "análise gerada pela Torre (IA)")
        override_html = ""
        if override:
            override_html = (f'<div class="tc-note" style="margin-top:6px;">✏️ Tier ajustado por '
                             f'{esc(override["by"])} — original da Torre preservado: '
                             f'{TIERS[an["tier"]]["emoji"]} {TIERS[an["tier"]]["label"]} · {an["score"]}.'
                             f' Motivo: {esc(override["reason"])}</div>')
        memo = (f'<div class="memo">📚 {esc(an["memory_note"])}</div>'
                if an.get("memory_note") else "")
        H(f'<div class="brief"><div class="brief-head">'
          f'<span class="bp-code">✈ {esc(p["id"])} · {esc(p["vertical"])}</span>'
          f'<span>{tier_chip(eff_tier, an["score"])}</span></div>'
          f'<div class="brief-body">'
          f'<div class="bp-title">{esc(p["title"])}</div>'
          f'<div class="tc-note" style="margin-bottom:6px;">🧠 {esc(source_label)}</div>'
          f'<div class="bp-desc"><b>Ângulo de marca:</b> {esc(an["brand_angle"])}</div>'
          f'<div class="bp-row">Segmentos: {segs}</div>'
          f'<div style="color:#0B2A5B;font-weight:600;font-size:13px;">O que marketing pode contribuir agora:</div>'
          f'<ul class="blist">{contribs}</ul>'
          f'<div class="bp-deadline" style="margin-top:8px;">⏳ {esc(an["deadline_note"])}</div>'
          f'{memo}{override_html}</div></div>')

        c1, c2, _ = st.columns([1.2, 1.4, 3])
        if p.get("mkt_involved_day") is None:
            if c1.button("✋ Acompanhar projeto", key=f"join_{p['id']}",
                         help="Marketing não espera convite: entre no projeto agora."):
                mark_involved(p["id"])
                p["collaborators"] = list(dict.fromkeys(p["collaborators"] + ["Equipe de Marketing"]))
                st.toast(f"Marketing acompanhando {p['id']} — antes da decisão. 🎯", icon="✋")
                st.rerun()
        else:
            c1.caption(f"🎯 Acompanhando desde {fmt_day(p['mkt_involved_day'])}")
        with c2.popover("✏️ Ajustar tier"):
            st.caption("A IA propõe; humanos decidem. O original fica registrado para auditoria.")
            new_tier = st.selectbox("Novo tier", TIER_ORDER,
                                    index=TIER_ORDER.index(eff_tier),
                                    format_func=lambda k: f"{TIERS[k]['emoji']} {TIERS[k]['label']}",
                                    key=f"tiersel_{p['id']}")
            reason = st.text_input("Motivo", key=f"tierwhy_{p['id']}",
                                   placeholder="ex.: contexto que a Torre não vê")
            if st.button("Aplicar ajuste", key=f"tierok_{p['id']}"):
                an["override"] = {"tier": new_tier, "by": "Marketing", "reason": reason or "—"}
                st.toast("Tier ajustado — original preservado.", icon="✏️")
                st.rerun()
        st.write("")

    st.divider()
    with st.expander("🔗 Vincular projetos manualmente (colisão/sinergia que a Torre não viu)"):
        st.caption("A liberdade vale nos dois sentidos: pessoas também ensinam a Torre.")
        ids = [p["id"] for p in st.session_state.projects]
        c1, c2, c3 = st.columns(3)
        pa = c1.selectbox("Projeto A", ids, key="link_a")
        pb = c2.selectbox("Projeto B", [i for i in ids if i != pa], key="link_b")
        kind = c3.selectbox("Tipo", ["Possível colisão", "Relacionados / sinergia"], key="link_kind")
        why = st.text_input("Por que estão relacionados?", key="link_why",
                            placeholder="ex.: mesmos fornecedores no interior de SP")
        if st.button("Criar vínculo ✋", key="link_go"):
            a, b = get_project(pa), get_project(pb)
            res = pair_check(a, b) or {
                "type": "Colisão" if kind.startswith("Possível") else "Sinergia",
                "title": f"Vínculo apontado pela equipe: {pa} × {pb}",
                "detail": why or "Relação apontada manualmente pela equipe.",
                "recommendation": "A Torre analisará o par em detalhe e preparará contexto para os líderes.",
                "severity": "média",
                "value_note": "Estimativa de valor pendente de validação pelas áreas.",
            }
            st.session_state.findings.append({"id": next_id("F"),
                                              "projects": [pa, pb], "source": "manual", **res})
            st.toast("Vínculo criado — a Torre foi avisada. 🔗", icon="🔗")
            st.rerun()


def page_reunioes():
    page_header("Convocar 🤝", "Reuniões",
                "A IA propõe quando detecta; as pessoas convocam quando quiserem.",
                "Líderes confirmam propostas da Torre com 1 clique — e agendam livremente, sem depender dela")

    props = [m for m in st.session_state.meetings if m["status"] == "proposta"]
    H(f'<div class="tc-h3">Propostas da Torre <span class="tc-note">({len(props)} aguardando confirmação)</span></div>')
    if not props:
        H('<div class="empty"><div class="big">🛫</div>Nenhuma proposta pendente — céu limpo.</div>')
    for m in props:
        meeting_card(m)
        c1, c2, c3 = st.columns([1.2, 1.2, 2.6])
        if c1.button("✅ Confirmar (1 clique)", key=f"ok_{m['id']}", type="primary"):
            m["status"] = "confirmada"
            for pid in m["related"]:
                if any(PEOPLE.get(a, {}).get("area") == "Marketing" for a in m["attendees"]):
                    mark_involved(pid)
            st.toast(f"Reunião {m['id']} confirmada — convite enviado (Google Meet simulado). 📅", icon="✅")
            st.rerun()
        with c2.popover("✏️ Editar pauta antes"):
            st.caption("Rascunho da Torre — edite à vontade; o original fica registrado.")
            new_agenda = st.text_area("Pauta", value=m["agenda"], key=f"agenda_{m['id']}", height=140)
            if st.button("Confirmar com esta pauta", key=f"agok_{m['id']}"):
                m.setdefault("agenda_original", m["agenda"])
                m["agenda"] = new_agenda
                m["status"] = "confirmada"
                for pid in m["related"]:
                    if any(PEOPLE.get(a, {}).get("area") == "Marketing" for a in m["attendees"]):
                        mark_involved(pid)
                st.toast(f"Reunião {m['id']} confirmada com pauta editada. 📅", icon="✅")
                st.rerun()
        with c3.popover("✖️ Dispensar"):
            why = st.text_input("Motivo (a Torre aprende com isso)", key=f"dis_{m['id']}")
            if st.button("Dispensar proposta", key=f"disok_{m['id']}"):
                m["status"] = "dispensada"
                m["dismiss_reason"] = why or "—"
                st.toast("Proposta dispensada — registrado.", icon="✖️")
                st.rerun()
        st.write("")

    st.divider()
    H('<div class="tc-h3">Agendar reunião ✋ <span class="tc-note">— caminho manual, de primeira classe</span></div>')
    st.caption("Nenhuma aprovação da IA é necessária. O formulário é o mesmo que a Torre usa — "
               "ela é só mais uma 'usuária' que o preenche antes.")
    with st.form("manual_meeting", clear_on_submit=True):
        c1, c2, c3 = st.columns([2, 1, 1])
        title = c1.text_input("Título *", placeholder="ex.: Alinhamento de campanha de inverno")
        mdate = c2.date_input("Data", value=BASE_DATE + timedelta(days=st.session_state.day + 3),
                              min_value=BASE_DATE + timedelta(days=st.session_state.day))
        mtime = c3.time_input("Hora", value=None)
        attendees = st.multiselect("Participantes (qualquer combinação de pessoas/verticais) *", ALL_NAMES)
        related = st.multiselect("Projetos relacionados (opcional)",
                                 [p["id"] for p in st.session_state.projects],
                                 format_func=lambda i: f"{i} — {get_project(i)['title']}")
        agenda = st.text_area("Pauta — escreva a sua ou peça um rascunho à Torre abaixo", height=110)
        c4, c5 = st.columns([1.4, 2])
        want_ai_agenda = c4.checkbox("✨ Pedir rascunho de pauta à Torre", value=False)
        ai_listen = c5.checkbox("🎙 Torre presente (transcrição + captura de próximos passos)", value=True)
        sub = st.form_submit_button("Convocar reunião ✋", type="primary")
    if sub:
        if not title.strip() or not attendees:
            st.error("Título e participantes são obrigatórios.")
        else:
            final_agenda = agenda.strip()
            if want_ai_agenda and not final_agenda:
                projs = [get_project(i) for i in related]
                ctx = "; ".join(f"{p['id']} {p['title']}" for p in projs if p) or "pauta geral"
                final_agenda = (f"Rascunho da Torre: 1) contexto ({ctx}); 2) pontos de decisão; "
                                "3) próximos passos com dono e prazo.")
            elif not final_agenda:
                final_agenda = "Pauta definida pelos participantes."
            day_offset = (mdate - BASE_DATE).days
            mid = next_id("M")
            st.session_state.meetings.append({
                "id": mid, "title": title.strip(), "related": related, "finding": None,
                "attendees": attendees, "day": day_offset,
                "time": mtime.strftime("%H:%M") if mtime else "10:00",
                "source": "manual", "ai_listening": ai_listen, "status": "confirmada",
                "agenda": final_agenda,
            })
            for pid in related:
                if any(PEOPLE.get(a, {}).get("area") == "Marketing" for a in attendees):
                    mark_involved(pid)
            st.toast(f"Reunião {mid} convocada — sem pedir licença à IA. ✋", icon="🤝")
            st.rerun()

    st.divider()
    H('<div class="tc-h3">Agenda de reuniões</div>')
    agenda_list = [m for m in st.session_state.meetings if m["status"] in ("confirmada", "realizada", "analisada")]
    agenda_list.sort(key=lambda m: m["day"])
    if not agenda_list:
        H('<div class="empty"><div class="big">📅</div>Nada agendado ainda.</div>')
    for m in agenda_list:
        meeting_card(m)
        if m["status"] == "confirmada":
            if st.button("▶️ Simular reunião realizada (demo)", key=f"held_{m['id']}",
                         help="No protótipo, pula direto para o pós-reunião."):
                m["status"] = "realizada"
                if m.get("ai_listening") and not m.get("transcript"):
                    m["transcript"] = GENERIC_TRANSCRIPT
                st.toast(f"Reunião {m['id']} realizada — transcrição disponível na Captura. 🎙", icon="▶️")
                st.rerun()
        st.write("")


def page_captura():
    page_header("Capturar 🎙", "Da conversa ao compromisso",
                "A Torre transforma a transcrição em decisões e próximos passos — vocês confirmam antes de virar rastreamento.",
                "Participantes da reunião revisam e confirmam o rascunho da Torre")

    ready = [m for m in st.session_state.meetings
             if m["status"] == "realizada" and m.get("transcript")]
    analyzed = [m for m in st.session_state.meetings if m["status"] == "analisada"]

    if not ready and not analyzed:
        H('<div class="empty"><div class="big">🎙</div>Nenhuma transcrição aguardando análise.<br>'
          'Realize uma reunião com a Torre presente e ela aparece aqui.</div>')

    for m in ready:
        meeting_card(m)
        with st.expander(f"📜 Transcrição — {m['id']}"):
            st.text(m["transcript"])
        draft = m.get("draft")
        if draft is None:
            if st.button("✨ Extrair decisões e próximos passos", key=f"ext_{m['id']}", type="primary"):
                m["draft"] = extract_transcript(m)
                st.rerun()
        else:
            src = "heurística — modo demo" if draft.get("heuristic") else "IA da Torre"
            st.caption(f"🧠 Rascunho gerado por {src}. Nada vira compromisso sem a confirmação de vocês. "
                       "Itens sem dono ou sem prazo são sinalizados de propósito — isso é um recurso, não um erro.")
            st.markdown("**Decisões tomadas** (edite, uma por linha):")
            dec_text = st.text_area("Decisões", value="\n".join(draft["decisions"]),
                                    key=f"dec_{m['id']}", height=90, label_visibility="collapsed")
            st.markdown("**Itens de ação** — a Torre nunca inventa dono ou prazo:")
            rows = [{"Ação": a["desc"],
                     "Dono": a["owner"] or NO_OWNER,
                     "Prazo (dias a partir de hoje)": a["due_day"]}
                    for a in draft["actions"]]
            edited = st.data_editor(
                pd.DataFrame(rows),
                column_config={
                    "Ação": st.column_config.TextColumn(width="large"),
                    "Dono": st.column_config.SelectboxColumn(options=[NO_OWNER] + ALL_NAMES),
                    "Prazo (dias a partir de hoje)": st.column_config.NumberColumn(min_value=0, step=1),
                },
                hide_index=True, num_rows="dynamic", key=f"ed_{m['id']}")
            flags = []
            for _, r in edited.iterrows():
                if not str(r["Ação"]).strip():
                    continue
                if r["Dono"] == NO_OWNER or pd.isna(r["Dono"]):
                    flags.append(f"“{r['Ação']}” está **sem dono**")
                if pd.isna(r["Prazo (dias a partir de hoje)"]):
                    flags.append(f"“{r['Ação']}” está **sem prazo**")
            for fl in flags:
                st.warning(f"🚩 {fl} — atribua agora ou o item ficará sinalizado no acompanhamento.")
            if draft.get("open_questions"):
                st.markdown("**Perguntas em aberto:**")
                for q in draft["open_questions"]:
                    st.markdown(f"- ❓ {q}")
            c1, c2 = st.columns([1.4, 3])
            if c1.button("✅ Confirmar e rastrear", key=f"conf_{m['id']}", type="primary"):
                for _, r in edited.iterrows():
                    if not str(r["Ação"]).strip():
                        continue
                    owner = None if (r["Dono"] == NO_OWNER or pd.isna(r["Dono"])) else r["Dono"]
                    due = None if pd.isna(r["Prazo (dias a partir de hoje)"]) else \
                        st.session_state.day + int(r["Prazo (dias a partir de hoje)"])
                    st.session_state.actions.append({
                        "id": next_id("A"), "desc": str(r["Ação"]).strip(), "owner": owner,
                        "due_day": due, "done": False, "done_day": None,
                        "origin": m["id"], "base_status": "pendente", "rescued": False,
                    })
                m["decisions"] = [d.strip() for d in dec_text.split("\n") if d.strip()]
                m["open_questions"] = draft.get("open_questions", [])
                m["status"] = "analisada"
                m.pop("draft", None)
                st.toast("Compromissos confirmados — a Torre acompanha até o pouso. 🛬", icon="✅")
                st.rerun()
            if c2.button("🗑 Descartar rascunho", key=f"drop_{m['id']}"):
                m.pop("draft", None)
                st.rerun()
        st.write("")

    if analyzed:
        st.divider()
        H('<div class="tc-h3">Reuniões já analisadas</div>')
        for m in analyzed:
            with st.expander(f"🗂 {m['id']} — {m['title']} ({fmt_day(m['day'])})"):
                st.markdown("**Decisões:**")
                for d in m.get("decisions", []):
                    st.markdown(f"- ✅ {d}")
                if m.get("open_questions"):
                    st.markdown("**Perguntas em aberto:**")
                    for q in m["open_questions"]:
                        st.markdown(f"- ❓ {q}")
                items = [a for a in st.session_state.actions if a["origin"] == m["id"]]
                st.markdown(f"**Itens rastreados:** {len(items)} (veja o Pouso 🛬)")


def page_pouso():
    page_header("Acompanhar até o pouso 🛬", "Itens de ação",
                "Regras determinísticas — sem IA nesta camada: lembrete suave → gestor em cópia → 🚩 travado no painel executivo.",
                "Donos marcam progresso; líderes destravam")
    st.caption("⏩ Dica de demo: avance o relógio na barra lateral para ver os lembretes escalarem.")

    actions = st.session_state.actions
    open_items = [a for a in actions if not a["done"]]
    done_items = [a for a in actions if a["done"]]

    order = {"travado": 0, "atrasado": 1, "quase": 2, "sem_prazo": 3, "ok": 4}
    open_items.sort(key=lambda a: order.get(action_state(a)[0], 9))

    H(f'<div class="tc-h3">Em voo <span class="tc-note">({len(open_items)})</span></div>')
    if not open_items:
        H('<div class="empty"><div class="big">🛬</div>Tudo pousado. Nenhum item em aberto.</div>')
    for a in open_items:
        key, label, nudge = action_state(a)
        owner = a["owner"] or "🔴 sem dono"
        due = fmt_day(a["due_day"]) if a["due_day"] is not None else "sem prazo"
        H(f'<div class="action"><div class="adesc">{esc(a["desc"])}</div>'
          f'<div class="ameta">👤 {esc(owner)} · ⏳ vence {esc(due)} · origem {esc(a["origin"])} · '
          f'status: <b>{esc(label)}</b></div>{nudge}</div>')
        c1, c2, c3, c4 = st.columns([1, 1.2, 1.6, 2])
        if c1.button("✔ Concluir", key=f"done_{a['id']}"):
            a["done"] = True
            a["done_day"] = st.session_state.day
            a["base_status"] = "concluído"
            if a["due_day"] is not None and st.session_state.day > a["due_day"]:
                a["rescued"] = True
            st.toast("Item pousado. 🛬", icon="✔️")
            st.rerun()
        if a["base_status"] == "pendente":
            if c2.button("▶ Em andamento", key=f"prog_{a['id']}"):
                a["base_status"] = "em andamento"
                st.rerun()
        if a["owner"] is None:
            new_owner = c3.selectbox("Atribuir dono", ALL_NAMES, key=f"own_{a['id']}",
                                     label_visibility="collapsed")
            if c4.button("Atribuir 👤", key=f"ownok_{a['id']}"):
                a["owner"] = new_owner
                st.toast(f"Dono atribuído: {new_owner}", icon="👤")
                st.rerun()
        elif key == "travado":
            if c3.button("🤝 Propor reunião de destravamento", key=f"unblock_{a['id']}"):
                mid = next_id("M")
                lead_area = PEOPLE.get(a["owner"], {}).get("area", "")
                leader = next((n for n, p in PEOPLE.items()
                               if p["area"] == lead_area and "Líder" in p["role"]), "Camila Duarte")
                st.session_state.meetings.append({
                    "id": mid, "title": f"Destravar: {a['desc'][:55]}",
                    "related": [], "finding": None,
                    "attendees": [a["owner"], leader],
                    "day": st.session_state.day + 1, "time": "09:00",
                    "source": "IA", "ai_listening": False, "status": "proposta",
                    "agenda": (f"Item {a['id']} travado há {st.session_state.day - a['due_day']} dias: "
                               f"“{a['desc']}”. Pauta: o que está bloqueando e o que resolve."),
                })
                st.toast(f"Reunião de destravamento proposta ({mid}) — confirme em Reuniões.", icon="🤝")
                st.rerun()
        st.write("")

    st.divider()
    with st.expander("➕ Criar item de ação manualmente (sem reunião)"):
        st.caption("Qualquer pessoa pode criar um compromisso — ele entra no mesmo motor de acompanhamento.")
        with st.form("manual_action", clear_on_submit=True):
            desc = st.text_input("O que precisa ser feito *")
            c1, c2 = st.columns(2)
            owner = c1.selectbox("Dono", [NO_OWNER] + ALL_NAMES)
            due_in = c2.number_input("Prazo (dias a partir de hoje)", min_value=0, max_value=90, value=5)
            ok = st.form_submit_button("Criar item ➕", type="primary")
        if ok and desc.strip():
            st.session_state.actions.append({
                "id": next_id("A"), "desc": desc.strip(),
                "owner": None if owner == NO_OWNER else owner,
                "due_day": st.session_state.day + int(due_in),
                "done": False, "done_day": None, "origin": "manual",
                "base_status": "pendente", "rescued": False,
            })
            st.toast("Item criado e rastreado. ➕", icon="✅")
            st.rerun()

    if done_items:
        st.divider()
        H(f'<div class="tc-h3">Pousados ✅ <span class="tc-note">({len(done_items)})</span></div>')
        for a in done_items:
            rescue = " · 🔄 resgatado por lembrete" if a.get("rescued") else ""
            H(f'<div class="action" style="opacity:.75;"><div class="adesc">✅ {esc(a["desc"])}</div>'
              f'<div class="ameta">👤 {esc(a["owner"] or "—")} · concluído em {fmt_day(a["done_day"])}'
              f'{rescue}</div></div>')


def page_staffing():
    page_header("Embarcar gente 🧑‍✈️", "Staffing de marketing nos projetos",
                "A correspondência é feita por regras explicáveis (competências × carga) — não é IA. "
                "E a palavra final é sempre da gestora.",
                "Gestora de Marketing — sugestões de candidatos são privadas a você, nunca ranking público")

    pending = [s for s in st.session_state.staffing if s["decision"] is None]
    H(f'<div class="tc-h3">Pedidos de embarque <span class="tc-note">({len(pending)} pendentes)</span></div>')
    if not pending:
        H('<div class="empty"><div class="big">🧑‍✈️</div>Nenhum pedido pendente.</div>')
    for s in pending:
        p = get_project(s["project"])
        cand_rows = ""
        for c in s["candidates"]:
            person = PEOPLE[c["name"]]
            load = st.session_state.loads.get(c["name"], person.get("load", 0))
            warn = f' <span style="color:{AMBER};font-weight:700;">⚠ carga alta</span>' if load >= 80 else ""
            skills = ", ".join(person.get("skills", []))
            fill_color = AMBER if load >= 80 else BLUE
            cand_rows += (
                f'<div style="margin-bottom:10px;">'
                f'<div style="display:flex;justify-content:space-between;">'
                f'<span style="color:{NAVY};font-weight:600;font-size:13.5px;">👤 {esc(c["name"])} '
                f'<span class="tc-note">({esc(skills)})</span></span>'
                f'<span class="score">match {c["match"]}%</span></div>'
                f'<div class="tc-note">{esc(c["why"])} · carga atual {load}%{warn}</div>'
                f'<div class="meter" title="Carga de {esc(c["name"])}: {load}%">'
                f'<div class="mfill" style="width:{min(load, 100)}%;background:{fill_color};"></div></div>'
                f'</div>')
        H(f'<div class="bp"><div class="bp-strip">'
          f'<span class="bp-code">🧑‍✈️ {esc(s["id"])} · para ✈ {esc(s["project"])}</span>'
          f'<span class="src src-ia">🤖 pedido gerado pela Torre</span></div>'
          f'<div class="bp-body">'
          f'<div class="bp-title">{esc(p["title"]) if p else esc(s["project"])}</div>'
          f'<div class="bp-desc"><b>Por quê:</b> {esc(s["rationale"])}</div>'
          f'<div class="bp-desc"><b>Esforço estimado:</b> {esc(s["effort"])}</div>'
          f'<div class="tc-note" style="margin-bottom:8px;">🔒 Sugestões visíveis apenas para a gestora '
          f'— matchmaking privado, nunca ranking público.</div>{cand_rows}</div>'
          f'<div class="bp-foot"><span class="bp-lead">A decisão é sua — a Torre só aproxima.</span></div></div>')
        c1, c2, c3 = st.columns([1.6, 1.2, 2.2])
        pick = c1.selectbox("Quem embarca?", [c["name"] for c in s["candidates"]] +
                            [n for n in MARKETING_TEAM if n not in [c["name"] for c in s["candidates"]]],
                            key=f"pick_{s['id']}", label_visibility="collapsed")
        if c2.button("Embarcar ✈️", key=f"assign_{s['id']}", type="primary"):
            s["decision"] = "atendido"
            s["decided_person"] = pick
            st.session_state.loads[pick] = min(100, st.session_state.loads.get(pick, 0) + 30)
            st.session_state.assignments.append({"person": pick, "project": s["project"],
                                                 "effort": s["effort"], "source": "IA"})
            mark_involved(s["project"])
            st.toast(f"{pick} embarcado(a) no projeto {s['project']}! ✈️", icon="🧑‍✈️")
            st.rerun()
        with c3.popover("Recusar pedido"):
            reason = st.radio("Motivo (vira dado para o painel executivo)",
                              ["capacidade", "relevância"], key=f"why_{s['id']}", horizontal=True)
            if st.button("Recusar", key=f"declineok_{s['id']}"):
                s["decision"] = "recusado"
                s["decline_reason"] = reason
                st.toast(f"Pedido recusado por {reason} — o contador vira argumento de headcount.", icon="📉")
                st.rerun()
        st.write("")

    st.divider()
    H('<div class="tc-h3">Mapa de capacidade do time</div>')
    st.caption("Quem está alocado onde, com que carga. A barra fica âmbar acima de 80%.")
    cols = st.columns(2)
    for i, name in enumerate(MARKETING_TEAM):
        load = st.session_state.loads.get(name, 0)
        fill = AMBER if load >= 80 else BLUE
        assigns = [a for a in st.session_state.assignments if a["person"] == name]
        where = " · ".join(f'✈ {a["project"]}' for a in assigns) or "sem embarque ativo"
        skills = ", ".join(PEOPLE[name].get("skills", []))
        with cols[i % 2]:
            H(f'<div class="tile"><div style="display:flex;justify-content:space-between;">'
              f'<span style="color:{NAVY};font-weight:600;">👤 {esc(name)}</span>'
              f'<span class="score">{load}%</span></div>'
              f'<div class="tc-note">{esc(skills)}</div>'
              f'<div class="meter" title="Carga de {esc(name)}: {load}%">'
              f'<div class="mfill" style="width:{min(load, 100)}%;background:{fill};"></div></div>'
              f'<div class="tc-note" style="margin-top:5px;">{where}</div></div>')
            st.write("")

    with st.expander("➕ Embarcar alguém manualmente (sem pedido da Torre)"):
        st.caption("A gestora não depende da IA para alocar o time.")
        with st.form("manual_embed", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            proj = c1.selectbox("Projeto", [p["id"] for p in st.session_state.projects],
                                format_func=lambda i: f"{i} — {get_project(i)['title'][:30]}")
            person = c2.selectbox("Pessoa", MARKETING_TEAM)
            effort = c3.selectbox("Dedicação", ["~25%", "~50%", "~75%"])
            ok = st.form_submit_button("Embarcar ✈️", type="primary")
        if ok:
            st.session_state.assignments.append({"person": person, "project": proj,
                                                 "effort": effort, "source": "manual"})
            st.session_state.loads[person] = min(100, st.session_state.loads.get(person, 0)
                                                 + {"~25%": 15, "~50%": 30, "~75%": 45}[effort])
            mark_involved(proj)
            st.toast(f"{person} embarcado(a) em {proj} — embarque manual. ✋", icon="🧑‍✈️")
            st.rerun()


def page_torre():
    page_header("Torre de Controle 🏗", "A marca monolítica, em forma de dados",
                "Métricas de saúde do processo, agregadas por vertical — nunca desempenho individual.",
                "Executivos observam e destravam; ninguém é ranqueado")

    ss = st.session_state
    analyzed = [p for p in ss.projects if p.get("analysis")]
    need_mkt = [p for p in analyzed if p["analysis"]["score"] >= 50]
    involved = [p for p in need_mkt if p.get("mkt_involved_day") is not None]
    pct = round(100 * len(involved) / len(need_mkt)) if need_mkt else 0

    H(f'<div class="heroline"><div class="hnum">{pct}%</div>'
      f'<div class="hlabel">dos projetos que pedem marketing (🟡+) têm marketing envolvido ANTES da decisão</div>'
      f'<div class="hnote">{len(involved)} de {len(need_mkt)} projetos com score ≥ 50 · '
      f'o número que resume a mudança: marketing a montante, não a jusante</div></div>')

    findings = ss.findings
    cols_f = [f for f in findings if f["type"] == "Colisão"]
    syns = [f for f in findings if f["type"] == "Sinergia"]
    meets = ss.meetings
    proposed = [m for m in meets if m["source"] == "IA"]
    confirmed = [m for m in meets if m["status"] in ("confirmada", "realizada", "analisada")]
    held = [m for m in meets if m["status"] in ("realizada", "analisada")]
    manual_meets = [m for m in meets if m["source"] == "manual"]
    analyzed_meets = [m for m in meets if m["status"] == "analisada"]
    resolved_first = [m for m in analyzed_meets if not m.get("open_questions")]
    resolution = (f"{round(100 * len(resolved_first) / len(analyzed_meets))}%"
                  if analyzed_meets else "—")
    lead_times = [p["mkt_involved_day"] - p["created_day"] for p in analyzed
                  if p.get("mkt_involved_day") is not None]
    avg_lead = f"{sum(lead_times) / len(lead_times):.0f} dias" if lead_times else "—"

    t1, t2, t3, t4 = st.columns(4)
    with t1:
        H(f'<div class="tile"><div class="tlabel">Projetos analisados pela Torre</div>'
          f'<div class="tvalue">{len(analyzed)}</div>'
          f'<div class="tnote">sinal de adoção — todo projeto nasce documentado</div></div>')
    with t2:
        H(f'<div class="tile"><div class="tlabel">Colisões ⚠️ · Sinergias 🤝</div>'
          f'<div class="tvalue">{len(cols_f)} · {len(syns)}</div>'
          f'<div class="tnote">R$ 2,0 mi em valor estimado (demo — validação pelas áreas em produção)</div></div>')
    with t3:
        H(f'<div class="tile"><div class="tlabel">Criação → marketing envolvido</div>'
          f'<div class="tvalue">{avg_lead}</div>'
          f'<div class="tnote">tempo médio até o primeiro envolvimento</div></div>')
    with t4:
        H(f'<div class="tile"><div class="tlabel">Resolução na 1ª reunião</div>'
          f'<div class="tvalue">{resolution}</div>'
          f'<div class="tnote">reuniões analisadas sem perguntas em aberto</div></div>')
    st.write("")

    c1, c2 = st.columns(2)
    with c1:
        per_vert = [(v, sum(1 for p in analyzed if p["vertical"] == v)) for v in VERTICAIS]
        per_vert = [(v, n) for v, n in per_vert if n > 0]
        per_vert.sort(key=lambda x: -x[1])
        bar_chart("Projetos por vertical", per_vert)
    with c2:
        ia_n = len(meets) - len(manual_meets)
        man_n = len(manual_meets)
        total = max(1, ia_n + man_n)
        H(f'<div class="chart"><div class="ctitle">Reuniões: propostas pela Torre × convocadas por pessoas</div>'
          f'<div class="tc-note">propostas {len(proposed)} · confirmadas {len(confirmed)} · realizadas {len(held)}</div>'
          f'<div class="stack" title="Torre (IA): {ia_n} · Manuais: {man_n}">'
          f'<div class="seg seg-ia" style="width:{round(100 * ia_n / total)}%;"></div>'
          f'<div class="seg-gap"></div>'
          f'<div class="seg seg-manual" style="width:{max(3, round(100 * man_n / total))}%;"></div></div>'
          f'<div class="legend">'
          f'<span class="lg"><span class="swatch" style="background:{BLUE};"></span>Torre (IA) — {ia_n}</span>'
          f'<span class="lg"><span class="swatch" style="background:{SKY};"></span>Manuais — {man_n}</span></div>'
          f'<div class="tc-note" style="margin-top:6px;">o split manual mostra que a ferramenta serve às pessoas — não o contrário</div></div>')
    st.write("")

    actions = ss.actions
    done = [a for a in actions if a["done"]]
    on_time = [a for a in done if a["due_day"] is None or (a["done_day"] or 0) <= a["due_day"]]
    rescued = [a for a in actions if a.get("rescued")]
    stuck = [a for a in actions if not a["done"] and action_state(a)[0] == "travado"]
    no_owner = [a for a in actions if not a["done"] and a["owner"] is None]

    a1, a2, a3, a4 = st.columns(4)
    with a1:
        H(f'<div class="tile"><div class="tlabel">Compromissos rastreados</div>'
          f'<div class="tvalue">{len(actions)}</div>'
          f'<div class="tnote">{len(done)} concluídos · {len(no_owner)} sem dono 🚩</div></div>')
    with a2:
        pct_ot = round(100 * len(on_time) / len(done)) if done else 0
        H(f'<div class="tile"><div class="tlabel">Entregues no prazo</div>'
          f'<div class="tvalue">{pct_ot}%</div>'
          f'<div class="tnote">dos itens concluídos</div></div>')
    with a3:
        H(f'<div class="tile"><div class="tlabel">Resgatados por lembrete 🔄</div>'
          f'<div class="tvalue">{len(rescued)}</div>'
          f'<div class="tnote">itens que pousariam tarde — ou nunca</div></div>')
    with a4:
        H(f'<div class="tile"><div class="tlabel">🚩 Travados agora</div>'
          f'<div class="tvalue" style="color:{RED if stuck else NAVY};">{len(stuck)}</div>'
          f'<div class="tnote">escalados para este painel</div></div>')
    st.write("")

    if stuck:
        H('<div class="tc-h3">🚩 Escalados para destravar</div>')
        for a in stuck:
            late = ss.day - a["due_day"]
            H(f'<div class="finding finding-col" style="padding:12px 16px;">'
              f'<div class="ftitle" style="font-size:14px;">🚩 {esc(a["desc"])}</div>'
              f'<div class="fmeta">👤 {esc(a["owner"] or "sem dono")} · {late} dias de atraso · '
              f'origem {esc(a["origin"])} · a Torre já sugeriu reunião de destravamento</div></div>')
        st.write("")

    staffing = ss.staffing
    fulfilled = [s for s in staffing if s["decision"] == "atendido"]
    declined = [s for s in staffing if s["decision"] == "recusado"]
    by_cap = [s for s in declined if s["decline_reason"] == "capacidade"]
    manual_embeds = [a for a in ss.assignments if a["source"] == "manual"]

    s1, s2, s3 = st.columns(3)
    with s1:
        H(f'<div class="tile"><div class="tlabel">Pedidos de embarque (Torre)</div>'
          f'<div class="tvalue">{len(staffing)}</div>'
          f'<div class="tnote">{len(fulfilled)} atendidos · {len(declined)} recusados</div></div>')
    with s2:
        H(f'<div class="tile"><div class="tlabel">Recusados por capacidade</div>'
          f'<div class="tvalue">{len(by_cap)}</div>'
          f'<div class="tnote">este contador é o argumento de headcount do próximo ciclo</div></div>')
    with s3:
        H(f'<div class="tile"><div class="tlabel">Embarques manuais ✋</div>'
          f'<div class="tvalue">{len(manual_embeds)}</div>'
          f'<div class="tnote">alocação direta da gestora, sem pedido da IA</div></div>')

    st.write("")
    H(f'<div class="honesty">🔒 <b>Princípio inegociável:</b> este painel mede a saúde do processo por '
      f'vertical/time. Não existem scores individuais nem rankings de pessoas — as sugestões de staffing '
      f'são matchmaking privado da gestora. É isso que protege a adoção e a confiança. '
      f'<i>Uma torre não ranqueia pilotos; ela evita colisões e sequencia decolagens.</i></div>')


# ─────────────────────────────────────────────────────────────────────────────
# App shell
# ─────────────────────────────────────────────────────────────────────────────

st.set_page_config(page_title="Torre de Controle da Marca", page_icon="🛫",
                   layout="wide", initial_sidebar_state="expanded")
H(CSS)

if "day" not in st.session_state:
    seed_state()

EN_SP = " "  # en-space: keeps emoji visually separated in radio labels
PAGES = {
    f"🎫{EN_SP}Projetos": page_projetos,
    f"📡{EN_SP}Radar da Torre": page_radar,
    f"🤝{EN_SP}Reuniões": page_reunioes,
    f"🎙{EN_SP}Captura": page_captura,
    f"🛬{EN_SP}Pouso": page_pouso,
    f"🧑‍✈️{EN_SP}Staffing": page_staffing,
    f"🏗{EN_SP}Torre de Controle": page_torre,
}

with st.sidebar:
    H('<div style="padding:6px 0 2px 0;">'
      '<div class="kicker">Protótipo · case Azul</div>'
      f'<div style="font-family:\'Space Grotesk\',sans-serif;font-weight:700;font-size:20px;'
      f'letter-spacing:-0.3px;color:{NAVY};">✈ Torre de Controle<br>da Marca</div></div>')
    st.write("")
    choice = st.radio("Navegação", list(PAGES.keys()), label_visibility="collapsed")
    st.divider()

    H(f'<div class="kicker">Relógio da demo</div>'
      f'<div style="color:{NAVY};font-weight:700;font-size:15px;">📅 '
      f'{fmt_day(st.session_state.day)} <span class="tc-note">(hoje + {st.session_state.day}d)</span></div>')
    c1, c2 = st.columns(2)
    if c1.button("⏩ +1 dia", use_container_width=True,
                 help="Avança o dia para demonstrar a escalada de lembretes."):
        st.session_state.day += 1
        st.rerun()
    if c2.button("↺ Reiniciar", use_container_width=True, help="Volta a demo ao estado inicial."):
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()
    st.divider()

    live = st.toggle("Torre ao vivo (API Anthropic)", value=st.session_state.get("live_ai", False),
                     help="Liga chamadas reais ao modelo. Sem chave ou em qualquer falha, "
                          "cai silenciosamente no modo demo — a demo nunca quebra.")
    st.session_state.live_ai = live
    if live and not os.environ.get("ANTHROPIC_API_KEY"):
        st.caption("⚠️ ANTHROPIC_API_KEY não encontrada — as análises usarão a heurística de demo.")
    else:
        st.caption("Modo demo: análises pré-computadas + heurística determinística."
                   if not live else f"Modelo: {LIVE_MODEL}")
    st.divider()
    H('<div class="honesty">🧪 <b>Protótipo honesto:</b> dados fictícios; persistência somente da sessão; '
      'calendário/Meet simulados; anexos registrados só pelo nome. Integrações reais '
      '(SharePoint/Jira/Drive/Agenda, SSO e permissões) são roadmap — nunca prometidas como prontas.</div>')

PAGES[choice]()
