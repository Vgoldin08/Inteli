# Torre de Controle Azul — projects, collaborators, files, chat & the Anil AI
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
import streamlit.components.v1 as components

CLAUDE_MODEL = os.environ.get("TORRE_MODEL", "claude-sonnet-5")

# ─────────────────────────────────────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────────────────────────────────────

NAVY = "#0B2A5B"
BLUE = "#1B6FE0"
SKY = "#4EA3FF"
BODY = "#47546B"
MUTED = "#6A7A93"

CURRENT_USER = None  # set after the login screen (character select)

PEOPLE = {
    "Fernanda Rocha":  {"area": "Azul Viagens",           "title": "Líder de Vertical"},
    "Carlos Menezes":  {"area": "Azul Logística",         "title": "Líder de Vertical"},
    "Beatriz Nunes":   {"area": "Azul Fidelidade",        "title": "Líder de Vertical"},
    "Otávio Ramos":    {"area": "Malha & Rotas",          "title": "Líder de Vertical"},
    "Renata Farias":   {"area": "Experiência do Cliente", "title": "Líder de Vertical"},
    "Tiago Alves":     {"area": "TI & Digital",           "title": "Líder de Vertical"},
    "Marina Costa":    {"area": "Marketing",              "title": "Analista de Marketing"},
    "Rafael Lima":     {"area": "Marketing",              "title": "Analista de Marketing"},
    "Juliana Prado":   {"area": "Marketing",              "title": "Analista de Marketing"},
    "Pedro Sanches":   {"area": "Marketing",              "title": "Analista de Marketing"},
    "Camila Duarte":   {"area": "Marketing",              "title": "Diretora de Marketing"},
    "Sandra Oliveira": {"area": "Diretoria de Marca",     "title": "Gestora Executiva"},
    "Lucas Ferreira":  {"area": "TI & Digital",           "title": "Desenvolvedor"},
    "Bianca Melo":     {"area": "Experiência do Cliente", "title": "Desenvolvedora"},
    "Caio Nogueira":   {"area": "Azul Viagens",           "title": "Desenvolvedor"},
}

# Login roster: (icon, group, members).
LOGIN_ROSTER = [
    ("💻", "Desenvolvimento", ["Lucas Ferreira", "Bianca Melo", "Caio Nogueira"]),
    ("🧭", "Liderança de Vertical", ["Fernanda Rocha"]),
    ("📣", "Analistas de Marketing", ["Marina Costa", "Rafael Lima", "Juliana Prado"]),
    ("🏛️", "Direção", ["Camila Duarte", "Sandra Oliveira"]),
]


# ── Roles & permissions ──────────────────────────────────────────────────────
# dev/analista: join projects by invite only, can't create.
# lead: creates projects. direção: creates and sees everything.

def role_of(name):
    t = PEOPLE.get(name, {}).get("title", "")
    if "Desenvolvedor" in t:
        return "dev"
    if "Analista" in t:
        return "analista"
    if "Líder" in t:
        return "lead"
    if t in ("Diretora de Marketing", "Gestora Executiva"):
        return "direcao"
    return "outro"


def can_create_projects(name):
    return role_of(name) in ("lead", "direcao")


def sees_all_projects(name):
    return role_of(name) == "direcao"


def can_see_project(p, name):
    return sees_all_projects(name) or name in p["collaborators"]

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


# ─────────────────────────────────────────────────────────────────────────────
# Persistence — projects (incl. connectors, chats, objectives, meetings) live
# in torre_data.json next to the app. Login and API keys stay session-only.
# ─────────────────────────────────────────────────────────────────────────────

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "torre_data.json")


def _json_enc(o):
    if isinstance(o, datetime):
        return {"__dt__": o.isoformat()}
    raise TypeError(f"not JSON serializable: {type(o)}")


def _json_hook(d):
    if "__dt__" in d and len(d) == 1:
        return datetime.fromisoformat(d["__dt__"])
    return d


def _payload_json():
    ss = st.session_state
    payload = {"pcounter": ss.pcounter, "projects": ss.projects,
               "notifications": ss.get("notifications", []),
               "ncounter": ss.get("ncounter", 0),
               "findings_meta": ss.get("findings_meta", {}),
               "briefing": ss.get("briefing")}
    return json.dumps(payload, default=_json_enc, ensure_ascii=False, indent=1)


def state_changed():
    """True if in-memory state differs from what we last read/wrote — used
    to skip pure read-only saves that would clobber a concurrent session."""
    if "projects" not in st.session_state:
        return False
    try:
        return _payload_json() != st.session_state.get("_saved_json")
    except Exception:
        return True


def save_data():
    ss = st.session_state
    if "projects" not in ss:
        return
    try:
        data = _payload_json()
        # atomic write: another session reading mid-write must never see
        # a torn file (multi-user realtime reads this file every ~2s)
        tmp = DATA_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(data)
        os.replace(tmp, DATA_FILE)
        ss._data_mtime = os.path.getmtime(DATA_FILE)
        ss._saved_json = data
    except Exception:
        pass  # persistence must never take the app down


def load_data():
    """True if state was restored from disk; False → caller should seed."""
    try:
        with open(DATA_FILE, encoding="utf-8") as f:
            payload = json.load(f, object_hook=_json_hook)
        st.session_state.pcounter = int(payload["pcounter"])
        st.session_state.projects = payload["projects"]
        st.session_state.notifications = payload.get("notifications", [])
        st.session_state.ncounter = int(payload.get("ncounter", len(
            st.session_state.notifications)))
        st.session_state.findings_meta = payload.get("findings_meta", {})
        st.session_state.briefing = payload.get("briefing")
        st.session_state._data_mtime = os.path.getmtime(DATA_FILE)
        st.session_state._saved_json = _payload_json()
        return True
    except Exception:
        return False  # missing or corrupted file → reseed


def sync_from_disk():
    """Reload shared state when ANOTHER session saved something new —
    this is what lets two people chat in real time."""
    try:
        mtime = os.path.getmtime(DATA_FILE)
    except OSError:
        return False
    if mtime <= st.session_state.get("_data_mtime", 0.0):
        return False
    return load_data()


def commit_append(pid, mutate):
    """Merge-safe write for the realtime chat paths: pull the freshest
    shared state, RE-FETCH the project (load_data swaps in fresh dicts,
    so any project handle captured earlier is now orphaned), apply the
    append on that fresh object, then save. Shrinks the lost-update
    window between two sessions to the append+write itself."""
    sync_from_disk()
    p = get_project(pid)
    if p is None:
        return False
    mutate(p)
    save_data()
    return True


# ── Notifications & invites (GitHub-style) ───────────────────────────────────

def notif_add(to, kind, project=None, frm=None, text=""):
    ss = st.session_state
    ss.ncounter = ss.get("ncounter", 0) + 1
    ss.notifications.append({
        "id": f"N-{ss.ncounter:03d}", "to": to, "kind": kind, "project": project,
        "from": frm, "text": text, "ts": datetime.now(),
        "status": "pending" if kind == "invite" else "unread",
    })


def notif_badge(name):
    return sum(1 for n in st.session_state.notifications
               if n["to"] == name and n["status"] in ("pending", "unread"))


def pending_invites_for(pid):
    return [n for n in st.session_state.notifications
            if n["kind"] == "invite" and n["project"] == pid
            and n["status"] == "pending"]


def esc(s):
    return html.escape(str(s or ""))


def trunc(s, n):
    """Cut at a word boundary with an ellipsis instead of chopping mid-word."""
    s = str(s or "")
    if len(s) <= n:
        return s
    return s[:n].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def H(markup):
    st.markdown(markup, unsafe_allow_html=True)


# Marca da Torre — mosaico de retângulos coloridos (estilo Azul), recriado
# como SVG inline para embutir sem depender de arquivo externo (deploy-safe).
_BRAND_RECTS = [
    (8, 9, 28.6, 26.8, "#35B4D8"), (42, 8, 26.6, 28.1, "#4E4B9E"),
    (25, 0, 11.5, 15, "#4CA82E"), (51, 0, 9.4, 14.8, "#C2D840"),
    (62, 8, 6, 6.8, "#4E4B9E"), (68, 15, 11.5, 18.2, "#A9D8C9"),
    (80, 18, 8.8, 19.3, "#FCE500"), (88.5, 21, 6.8, 9.4, "#EC2E7B"),
    (95, 25.5, 4.7, 5, "#7B1E7A"), (0, 34, 22, 7.8, "#F5A800"),
    (22, 36, 14, 13, "#3E7C87"), (35, 36, 24.5, 25.5, "#D7EFE6"),
    (60, 27, 8.3, 21.9, "#A9DBA9"), (87.5, 30.7, 8.3, 4.7, "#F5C400"),
    (71, 37.5, 16.7, 27.6, "#1B8FC4"), (87.5, 34, 4.7, 4, "#A9C4E0"),
    (92, 37.5, 6.8, 5.7, "#7AC47A"), (92, 43.7, 6.8, 4.2, "#EC0000"),
    (60, 49, 11, 16.1, "#123C8C"), (39.6, 61.5, 16.7, 17.7, "#C41E96"),
    (67.7, 52.6, 19.8, 15.1, "#F59E1E"), (58.9, 67.2, 15.6, 12, "#8C1E6E"),
    (75, 75, 9.4, 3.1, "#A9C4E0"), (67.2, 77.6, 7.8, 2.6, "#EC0000"),
    (49.5, 77.6, 17.7, 8.3, "#4EC4C4"), (53.6, 85.9, 10.9, 6.8, "#A9C4E0"),
    (44.3, 90, 15.1, 10, "#F54100"),
]


def brand_mark(size=40, radius=11, bg="transparent"):
    rects = "".join(
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}"/>'
        for x, y, w, h, c in _BRAND_RECTS)
    return (f'<svg viewBox="-2 -2 104 104" width="{size}" height="{size}" '
            f'xmlns="http://www.w3.org/2000/svg" '
            f'style="border-radius:{radius}px;background:{bg};display:block;">'
            f'{rects}</svg>')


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

[data-testid="stAppViewContainer"] {background: #F3F8FF;}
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
  background: linear-gradient(135deg, #0A5FC7 0%, #0E86D8 100%);
  border: none; color: #fff; box-shadow: 0 3px 10px rgba(10,95,199,.32);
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
.chip {display: inline-flex; align-items: center; gap: 4px; background: #E3F0FE;
  border: 1px solid #BBD9F8; color: #0A5BC4; border-radius: 999px;
  font-size: 11.5px; font-weight: 600; padding: 2px 10px; margin: 2px 3px 2px 0;
  white-space: nowrap; vertical-align: middle;}

/* ── top bar ─────────────────────────────────────────────────────────── */
.topbar {display: flex; justify-content: space-between; align-items: center;
  padding: 4px 2px 16px 2px;}
.brand {display: flex; align-items: center; gap: 11px;}
.brand-logo {width: 44px; height: 44px; border-radius: 12px; display: flex;
  align-items: center; justify-content: center; background: #fff; padding: 4px;
  box-shadow: 0 4px 12px rgba(7,36,82,.16); border: 1px solid #E3ECF8;}
.brand-logo svg {width: 100%; height: 100%;}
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
  background: linear-gradient(118deg, #072452 0%, #0A5BC4 52%, #009FE0 88%, #35C7F0 100%);
  padding: 30px 36px 28px 36px; margin-bottom: 22px;
  box-shadow: 0 14px 40px rgba(7,36,82,.26);}
.hero .plane {position: absolute; right: -14px; top: -46px; font-size: 190px;
  opacity: .14; transform: rotate(-12deg); pointer-events: none;}
.hero::after {content: ""; position: absolute; left: 36px; right: 200px; bottom: 22px;
  border-top: 2px dashed rgba(255,255,255,.22); pointer-events: none;}
.hero .kicker {color: #BFDBFF;}
.hero h1 {font-family: 'Space Grotesk', sans-serif; font-weight: 700;
  letter-spacing: -0.5px; font-size: 30px; margin: 4px 0 6px 0; color: #fff;}
.hero p {color: #DCEAFF; font-size: 14.5px; max-width: 620px; margin: 0;}

/* ── project cards (boarding pass) ───────────────────────────────────── */
.card {background: #fff; border: 1px solid #E3ECF8; border-radius: 18px; overflow: hidden;
  box-shadow: 0 6px 22px rgba(11,42,91,.07); margin-bottom: 6px;
  transition: transform .16s ease, box-shadow .16s ease;}
.card:hover {transform: translateY(-3px); box-shadow: 0 14px 34px rgba(11,42,91,.13);}
.card-strip {background: linear-gradient(90deg, #E7F1FE 0%, #F4F9FF 100%);
  padding: 10px 18px; display: flex; justify-content: space-between; align-items: center;}
.card-code {font-family: 'Space Grotesk', sans-serif; font-weight: 700;
  letter-spacing: 2px; color: #0B2A5B; font-size: 12.5px;}
.badge {background: #fff; border: 1px solid #DCE7F5; color: #1B6FE0; border-radius: 999px;
  font-size: 11px; font-weight: 600; padding: 3px 11px; letter-spacing: .2px;}
.card-body {padding: 15px 18px 13px 18px;}
.card-title {font-family: 'Space Grotesk', sans-serif; font-weight: 700;
  letter-spacing: -0.3px; color: #0B2A5B; font-size: 18px; margin-bottom: 5px;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;}
.card-desc {color: #47546B; font-size: 13.5px; line-height: 1.55; margin-bottom: 12px;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;
  overflow: hidden; height: 42px;}
.card-meta {display: flex; align-items: center; gap: 14px; color: #6A7A93;
  font-size: 12.5px; white-space: nowrap; overflow: hidden;}
.card-foot {border-top: 2px dashed #DCE7F5; padding: 10px 18px; display: flex;
  justify-content: space-between; align-items: center; position: relative;}
.card-foot::before, .card-foot::after {content: ""; position: absolute; top: -10px;
  width: 18px; height: 18px; border-radius: 50%; background: #F3F8FF;
  border: 1px solid #DCE9FA;}
.card-foot::before {left: -10px;}
.card-foot::after {right: -10px;}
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
  padding: 8px 6px; margin-top: 10px; box-shadow: 0 4px 16px rgba(11,42,91,.05);
  /* Slack-style: caixa com scroll, presa na mensagem mais recente.
     column-reverse + itens em ordem invertida = ancorado no fim. */
  display: flex; flex-direction: column-reverse;
  max-height: 420px; overflow-y: auto; overscroll-behavior: contain;}
.feed > div {flex: none;}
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
.torre-hero {background: linear-gradient(135deg, #EFF6FF 0%, #E2EEFE 100%);
  border: 1px solid #CBE0F9; border-radius: 18px; padding: 18px 22px; margin-bottom: 14px;}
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
.cicon.hero {background: linear-gradient(135deg, #072452, #0A5BC4 60%, #009FE0); border: none;}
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

/* radar findings */
.finding {background: #fff; border: 1px solid #E3ECF8; border-radius: 16px;
  padding: 16px 19px; margin-bottom: 4px; box-shadow: 0 6px 22px rgba(11,42,91,.07);}
.finding.col {background: #FDF4F3; border-left: 5px solid #B3261E;}
.finding.syn {background: #F2F8F4; border-left: 5px solid #1E7A46;}
.fhead {font-weight: 700; font-size: 12px; letter-spacing: .4px; margin-bottom: 4px;}
.ftitle {font-family: 'Space Grotesk', sans-serif; font-weight: 700; letter-spacing: -0.3px;
  color: #0B2A5B; font-size: 17.5px; margin-bottom: 5px;}
.fdetail {color: #47546B; font-size: 13.5px; line-height: 1.55;}
.fquote {background: rgba(255,255,255,.8); border-left: 3px solid #C9D8EE;
  border-radius: 8px; padding: 7px 12px; margin-top: 8px; color: #47546B;
  font-size: 12.5px; line-height: 1.5;}
.fquote b {color: #0B2A5B;}
.freco {color: #0B2A5B; font-weight: 600; font-size: 13px; margin-top: 10px;}
.fclaude {background: rgba(255,255,255,.85); border: 1px solid #D8E6F9; border-radius: 12px;
  padding: 11px 14px; margin-top: 10px; font-size: 13px; color: #47546B; line-height: 1.55;}

/* direção: severity dot, KPI, bars */
.sevdot {width: 17px; height: 17px; min-width: 17px; border-radius: 50%;
  display: inline-block; border: 2.5px solid #fff;
  box-shadow: 0 0 0 1.5px #C9DFF6, 0 2px 6px rgba(11,42,91,.18);
  vertical-align: middle;}
.bignum {font-family: 'Space Grotesk', sans-serif; font-weight: 700; font-size: 52px;
  letter-spacing: -1.5px; color: #0B2A5B; line-height: 1;}
.bar-row {display: flex; align-items: center; margin-bottom: 7px;}
.bar-label {width: 155px; min-width: 155px; color: #47546B; font-size: 12.5px;
  text-align: right; padding-right: 10px;}
.bar-track {flex: 1; border-left: 1px solid #E3ECF8; display: flex; align-items: center;}
.bar-fill {height: 14px; background: #1B6FE0; border-radius: 0 4px 4px 0;}
.bar-val {color: #47546B; font-size: 12px; font-weight: 600; margin-left: 7px;}
.mini-pbar {background: #E3EDFB; border-radius: 999px; height: 7px; width: 90px;
  overflow: hidden; display: inline-block; vertical-align: middle;}
.mini-pbar .pfill {height: 7px; background: linear-gradient(90deg, #1B6FE0, #4EA3FF);}

/* login — character select */
.role-kick {display: flex; align-items: center; gap: 10px; margin: 20px 0 10px 0;
  font-family: 'Space Grotesk', sans-serif; font-weight: 700; color: #0B2A5B;
  font-size: 15px; letter-spacing: -0.2px;}
.role-kick .rline {flex: 1; border-top: 2px dashed #C9DFF3; position: relative; height: 0;}
.role-kick .rline::after {content: "✈"; position: absolute; right: -2px; top: -11px;
  color: #7FBFE8; font-size: 14px;}
.persona {background: #fff; border: 1px solid #E3ECF8; border-radius: 16px;
  padding: 18px 14px 14px 14px; text-align: center; margin-bottom: 6px;
  box-shadow: 0 5px 18px rgba(11,42,91,.06);
  transition: transform .15s ease, box-shadow .15s ease;}
.persona:hover {transform: translateY(-3px); box-shadow: 0 12px 28px rgba(11,42,91,.13);
  border-color: #7FC4EC;}
.persona .avt {margin: 0 auto;}
.persona .pn {font-family: 'Space Grotesk', sans-serif; font-weight: 700; color: #0B2A5B;
  font-size: 15.5px; margin-top: 9px;}
.persona .pt {color: #6A7A93; font-size: 12px; margin-top: 2px;}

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

/* file uploader em português (o componente nativo só fala inglês) */
[data-testid="stFileUploaderDropzoneInstructions"] span {display: none;}
[data-testid="stFileUploaderDropzoneInstructions"] > div::after {
  content: "Arraste arquivos aqui — até 200 MB cada"; color: #6A7A93; font-size: 13px;}
[data-testid="stFileUploaderDropzone"] button {font-size: 0; line-height: 0;}
[data-testid="stFileUploaderDropzone"] button span {display: none;}
[data-testid="stFileUploaderDropzone"] button::after {
  content: "Escolher arquivos"; font-size: 14px; line-height: 1.6; font-weight: 600;}
[data-testid="stFileUploaderDropzone"] {background: #EFF6FF; border-color: #CBE0F9;}

/* ── mais azul: bordas e superfícies com tom de céu ─────────────────── */
.card, .ws-head, .panel, .persona, .empty, .feed, .frow, .prow, .obj, .stat,
.insight, .meet-card, .conn, .finding, .userchip, .mdate, .torre-chat,
div[data-testid="stExpander"] {border-color: #D7E7FA;}
.badge {background: #F2F8FF; border-color: #C9DFF6;}
div[role="radiogroup"] label {background: #EAF3FE; border-color: #D7E7FA;}
.cicon {background: #EAF3FE;}
.mdate {background: #EAF3FE;}
.fquote {border-left-color: #AFCDEF;}
::-webkit-scrollbar-thumb {background: #B7CFF0;}
.empty {border-color: #C9DFF6; background: #F8FBFF;}

/* ── painel: KPI + tiles em grade travada (sempre alinhados) ────────── */
.kpi-grid {display: grid; grid-template-columns: 1.5fr 1fr 1fr; gap: 14px;
  align-items: stretch;}
.kpi-hero {grid-row: 1 / span 2; display: flex; flex-direction: column;
  justify-content: center; text-align: center;
  background: linear-gradient(135deg, #EFF6FF 0%, #E2EEFE 100%);
  border: 1px solid #CBE0F9; border-radius: 18px; padding: 18px 22px;}
.kpi-grid .stat {display: flex; flex-direction: column; justify-content: center;}

/* ── mais azul ainda ────────────────────────────────────────────────── */
.stApp::before {content: ""; position: fixed; top: 0; left: 0; right: 0; height: 5px;
  background: linear-gradient(90deg, #072452, #0A5BC4 40%, #009FE0 75%, #35C7F0);
  z-index: 99999; pointer-events: none;}
.stButton > button {background: #F5FAFF; border-color: #C9DFF6;}
.badge {background: #E3F0FE; border-color: #BBD9F8; color: #0A5BC4;}
div[role="radiogroup"] label[data-selected="true"] {
  background: linear-gradient(135deg, #0A5FC7, #0E86D8); border-color: #0A5FC7;
  box-shadow: 0 3px 10px rgba(10,95,199,.30);}
.stat .sl {color: #1B6FE0; font-weight: 600;}
.daysep span {color: #7FA8D9;}
div[data-testid="stExpander"] summary {background: #F2F8FF;
  border-radius: 13px 13px 0 0;}
.card-strip {background: linear-gradient(90deg, #DEEDFE 0%, #F0F7FF 100%);}
.userchip {border-color: #C9DFF6;}

/* ── responsivo: o mesmo céu em qualquer janela ─────────────────────── */
.block-container {padding-left: clamp(16px, 4.5vw, 64px);
  padding-right: clamp(16px, 4.5vw, 64px);}
div[data-baseweb="tab-list"] {flex-wrap: nowrap; overflow-x: auto;
  scrollbar-width: none;}
div[data-baseweb="tab-list"]::-webkit-scrollbar {display: none;}
.card-meta, .topbar, .card-foot {flex-wrap: wrap; row-gap: 8px;}
@media (max-width: 980px) {
  .hero {padding: 24px 22px 22px 22px; border-radius: 18px;}
  .hero h1 {font-size: 24px !important;}
  .hero .plane {font-size: 130px; right: -34px; top: -30px;}
  .hero::after {right: 80px;}
  .h1 {font-size: 26px;} .h2 {font-size: 20px;} .ws-title {font-size: 20px;}
  .bignum {font-size: 40px;}
  .bar-label {width: 108px; min-width: 108px; font-size: 11.5px;}
  .meet-card {flex-wrap: wrap;}
  .block-container {padding-top: .8rem;}
  .kpi-grid {grid-template-columns: 1fr 1fr;}
  .kpi-hero {grid-column: 1 / -1; grid-row: auto; min-height: 150px;}
}
@media (max-width: 640px) {
  .hero h1 {font-size: 20px !important;}
  .hero p {font-size: 13px;}
  .hero .plane {display: none;}
  .userchip .urole {display: none;}
  .card-body, .ws-head {padding: 13px 15px;}
  .brand-sub {display: none;}
  .avt-stack .avt {margin-left: -12px;}
}
</style>
"""

# ─────────────────────────────────────────────────────────────────────────────
# Seed data (fictional)
# ─────────────────────────────────────────────────────────────────────────────

def _msg(author, text, hours_ago):
    return {"author": author, "text": text,
            "ts": datetime.now() - timedelta(hours=hours_ago)}


def _proj(pid, title, vertical, desc, creator, collabs, days_ago,
          msgs, files, objs, meetings=None, conns=None):
    """Compact seed-project builder (files: (name, size, by, hours_ago);
    objs: (title, owner, status))."""
    return {
        "id": pid, "title": title, "vertical": vertical, "desc": desc,
        "created_by": creator,
        "created_at": datetime.now() - timedelta(days=days_ago),
        "collaborators": collabs,
        "channels": {"geral": msgs},
        "files": [{"name": n, "size": s, "by": b,
                   "ts": datetime.now() - timedelta(hours=h)}
                  for n, s, b, h in files],
        "objectives": [{"id": i + 1, "title": t, "owner": o, "status": stt}
                       for i, (t, o, stt) in enumerate(objs)],
        "meetings": meetings or [],
        "torre_chat": [],
        "connectors": {**default_connectors(), **(conns or {})},
    }




def seed_state():
    ss = st.session_state
    ss.pcounter = 26
    ss.view = "home"
    ss.findings_meta = {}
    ss.briefing = None
    ss.last_ai_error = None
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
            "collaborators": ["Fernanda Rocha", "Marina Costa", "Carlos Menezes",
                              "Pedro Sanches", "Caio Nogueira"],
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
                    _msg("Pedro Sanches",
                         "Subi a ocupação histórica por praça no drive — Natal lidera "
                         "com folga, Porto de Galinhas cresce 2 anos seguidos. 📈", 22),
                    _msg("Caio Nogueira",
                         "Página teaser dos pacotes no ar em staging — falta só a foto "
                         "oficial dos resorts. ✈️", 8),
                    _msg("Marina Costa",
                         "Consigo sim — e sugiro incluirmos cláusula de co-marketing no "
                         "contrato. Rascunho na planilha de tarifas, aba 3. 📊", 3),
                ],
                "decisões": [
                    _msg("Fernanda Rocha",
                         "✅ Decidido: nenhuma assinatura com o grupo Mar Azul antes do "
                         "alinhamento entre Viagens e Logística.", 24),
                    _msg("Fernanda Rocha",
                         "✅ Co-marketing entra como cláusula obrigatória da parceria — "
                         "validado com o jurídico.", 12),
                ],
            },
            "files": [
                {"name": "briefing-pacotes-nordeste-2027.pdf", "size": 2_400_000,
                 "by": "Fernanda Rocha", "ts": datetime.now() - timedelta(days=5)},
                {"name": "planilha-tarifas-v3.xlsx", "size": 830_000,
                 "by": "Marina Costa", "ts": datetime.now() - timedelta(days=1)},
                {"name": "benchmark-campanhas-verao.pptx", "size": 5_100_000,
                 "by": "Pedro Sanches", "ts": datetime.now() - timedelta(hours=20)},
                {"name": "ocupacao-historica-pracas.xlsx", "size": 1_150_000,
                 "by": "Pedro Sanches", "ts": datetime.now() - timedelta(hours=21)},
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
                {"id": 6, "title": "Fechar calendário de lançamento das vendas",
                 "owner": "Marina Costa", "status": "pendente"},
                {"id": 7, "title": "Validar minuta final com o jurídico",
                 "owner": None, "status": "pendente"},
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
            "collaborators": ["Fernanda Rocha", "Juliana Prado",
                              "Lucas Ferreira", "Bianca Melo"],
            "channels": {
                "geral": [
                    _msg("Fernanda Rocha",
                         "Projeto no ar! Primeira missão: mapear o que as agências mais "
                         "valorizam além de comissão. 🎯", 30),
                    _msg("Juliana Prado",
                         "Tenho a pesquisa de trade do ano passado — resumo os top 5 "
                         "benefícios pedidos e posto aqui.", 6),
                    _msg("Fernanda Rocha",
                         "Resumo chegou: mídia cooperada e capacitação lideram, bem à "
                         "frente de comissão extra. Isso muda o desenho do clube.", 15),
                    _msg("Lucas Ferreira",
                         "Esboço técnico do portal das agências pronto — dá pra reusar "
                         "o login corporativo que já existe. 🔧", 9),
                ],
                "decisões": [
                    _msg("Fernanda Rocha",
                         "✅ Piloto com 20 agências do Sul antes do rollout nacional.", 5),
                ],
            },
            "files": [
                {"name": "proposta-clube-agencias.pptx", "size": 3_700_000,
                 "by": "Fernanda Rocha", "ts": datetime.now() - timedelta(days=2)},
                {"name": "pesquisa-trade-resumo.pdf", "size": 1_400_000,
                 "by": "Juliana Prado", "ts": datetime.now() - timedelta(hours=14)},
            ],
            "objectives": [
                {"id": 1, "title": "Consolidar a pesquisa de trade do ano passado",
                 "owner": "Juliana Prado", "status": "concluído"},
                {"id": 2, "title": "Mapear os benefícios mais valorizados pelas agências",
                 "owner": "Juliana Prado", "status": "em andamento"},
                {"id": 3, "title": "Definir tiers e mecânica de pontos do clube",
                 "owner": "Fernanda Rocha", "status": "pendente"},
                {"id": 4, "title": "Entrevistar 10 agências sobre o portal",
                 "owner": "Juliana Prado", "status": "concluído"},
                {"id": 5, "title": "Especificar o MVP do portal das agências",
                 "owner": "Lucas Ferreira", "status": "pendente"},
            ],
            "meetings": [
                {"id": "M-01", "title": "Apresentação do piloto às agências do Sul",
                 "when": (datetime.now() + timedelta(days=5)).replace(
                     hour=11, minute=0, second=0, microsecond=0),
                 "attendees": ["Fernanda Rocha", "Juliana Prado"],
                 "link": "meet.google.com/clb-agn-202", "ai": True,
                 "created_by": "Fernanda Rocha"},
            ],
            "torre_chat": [],
            "connectors": default_connectors(),
        },
        {
            "id": "AZ-003",
            "title": "Hub de Distribuição Nordeste",
            "vertical": "Azul Logística",
            "desc": ("Contrato de armazenagem e distribuição last-mile no litoral usando a "
                     "infraestrutura da rede Mar Azul Hotéis & Resorts como pontos de apoio. "
                     "Assinatura prevista para as próximas duas semanas."),
            "created_by": "Carlos Menezes",
            "created_at": datetime.now() - timedelta(days=3),
            "collaborators": ["Carlos Menezes", "Jurídico Logística"],
            "channels": {
                "geral": [
                    _msg("Carlos Menezes",
                         "Minuta com a Mar Azul Hotéis chegou: armazenagem nos anexos dos "
                         "resorts e last-mile saindo deles. Condições boas — quero assinar "
                         "em 15 dias. 📦", 30),
                    _msg("Carlos Menezes",
                         "Jurídico revisando as cláusulas de exclusividade com o grupo "
                         "Mar Azul. Se aprovarem, seguimos direto para assinatura.", 5),
                    _msg("Carlos Menezes",
                         "Simulação de custo por hub fechada: Recife sai 18% mais "
                         "barato que Natal para o last-mile do litoral sul. 📊", 14),
                    _msg("Jurídico Logística",
                         "Alerta: a exclusividade pedida pela rede conflita com nosso "
                         "contrato de armazéns em Fortaleza. Parecer completo amanhã.", 6),
                ],
                "decisões": [
                    _msg("Carlos Menezes",
                         "✅ Fase 1 prioriza os hubs de Recife e Natal.", 22),
                ],
            },
            "files": [
                {"name": "minuta-contrato-armazenagem.docx", "size": 610_000,
                 "by": "Carlos Menezes", "ts": datetime.now() - timedelta(days=1)},
                {"name": "simulacao-custos-hubs.xlsx", "size": 720_000,
                 "by": "Carlos Menezes", "ts": datetime.now() - timedelta(hours=13)},
            ],
            "objectives": [
                {"id": 1, "title": "Validar capacidade de armazenagem dos anexos em Recife",
                 "owner": "Carlos Menezes", "status": "concluído"},
                {"id": 2, "title": "Fechar contrato de armazenagem com a rede Mar Azul",
                 "owner": "Carlos Menezes", "status": "em andamento"},
                {"id": 3, "title": "Mapear rotas last-mile Recife e Natal",
                 "owner": "Carlos Menezes", "status": "pendente"},
                {"id": 4, "title": "Simular custos de operação por hub",
                 "owner": "Carlos Menezes", "status": "concluído"},
                {"id": 5, "title": "Resolver conflito de exclusividade com Fortaleza",
                 "owner": "Jurídico Logística", "status": "em andamento"},
            ],
            "meetings": [
                {"id": "M-01", "title": "Revisão da minuta com o jurídico",
                 "when": (datetime.now() - timedelta(days=1)).replace(
                     hour=9, minute=0, second=0, microsecond=0),
                 "attendees": ["Carlos Menezes", "Jurídico Logística"],
                 "link": "meet.google.com/mnt-jur-203", "ai": True,
                 "created_by": "Carlos Menezes"},
            ],
            "torre_chat": [],
            "connectors": {
                **default_connectors(),
                "jira": {"connected": True, "detail": "logistica.atlassian.net"},
            },
        },
        {
            "id": "AZ-004",
            "title": "Fidelidade B2B Embarcadores",
            "vertical": "Azul Logística",
            "desc": ("Programa de fidelidade para embarcadores: pontos por quilo "
                     "transportado, tiers de benefícios e resgate em serviços de carga. "
                     "Plataforma própria em avaliação."),
            "created_by": "Carlos Menezes",
            "created_at": datetime.now() - timedelta(days=4),
            "collaborators": ["Carlos Menezes", "Juliana Prado"],
            "channels": {
                "geral": [
                    _msg("Carlos Menezes",
                         "Ideia: pontos por kg embarcado, tiers bronze/prata/ouro e resgate "
                         "em upgrades de frete. Alguém já viu algo assim na casa?", 28),
                    _msg("Juliana Prado",
                         "Nas agências (Viagens) estão desenhando um clube com mecânica "
                         "bem parecida — vale conversar antes de contratar plataforma.", 21),
                    _msg("Carlos Menezes",
                         "Piloto validado: 5 embarcadores toparam testar por 60 dias "
                         "com pontuação retroativa. 🚚", 12),
                    _msg("Juliana Prado",
                         "Pesquisa interna de nomes: 'Azul Cargo Prime' lidera com "
                         "folga. Shortlist no arquivo.", 4),
                ],
            },
            "files": [
                {"name": "mecanica-pontos-v1.pdf", "size": 480_000,
                 "by": "Carlos Menezes", "ts": datetime.now() - timedelta(days=2)},
                {"name": "shortlist-nomes-programa.pdf", "size": 350_000,
                 "by": "Juliana Prado", "ts": datetime.now() - timedelta(hours=4)},
            ],
            "objectives": [
                {"id": 1, "title": "Levantar volume mensal dos 20 maiores embarcadores",
                 "owner": "Carlos Menezes", "status": "concluído"},
                {"id": 2, "title": "Definir mecânica de pontos e tiers",
                 "owner": "Carlos Menezes", "status": "em andamento"},
                {"id": 3, "title": "Avaliar plataformas de fidelidade",
                 "owner": "Juliana Prado", "status": "pendente"},
                {"id": 4, "title": "Recrutar 5 embarcadores para o piloto",
                 "owner": "Carlos Menezes", "status": "concluído"},
                {"id": 5, "title": "Definir o nome do programa",
                 "owner": "Juliana Prado", "status": "em andamento"},
            ],
            "meetings": [
                {"id": "M-01", "title": "Kickoff do piloto com embarcadores",
                 "when": (datetime.now() + timedelta(days=6)).replace(
                     hour=10, minute=0, second=0, microsecond=0),
                 "attendees": ["Carlos Menezes", "Juliana Prado"],
                 "link": "meet.google.com/fdl-emb-204", "ai": True,
                 "created_by": "Carlos Menezes"},
            ],
            "torre_chat": [],
            "connectors": default_connectors(),
        },
        {
            "id": "AZ-005",
            "title": "Cartão Co-branded Azul 2.0",
            "vertical": "Azul Fidelidade",
            "desc": ("Renegociação da parceria do cartão co-branded com o Banco Horizonte "
                     "(fictício) e redesenho dos benefícios: novos tiers, acúmulo acelerado "
                     "de pontos e experiências exclusivas. Projeto de 8 meses."),
            "created_by": "Beatriz Nunes",
            "created_at": datetime.now() - timedelta(days=6),
            "collaborators": ["Beatriz Nunes", "Rafael Lima"],
            "channels": {
                "geral": [
                    _msg("Beatriz Nunes",
                         "Prazo-guia: renovação do contrato com o Banco Horizonte em 4 "
                         "meses. Benefícios e tiers fechados antes disso.", 50),
                    _msg("Rafael Lima",
                         "Puxo o benchmark de cartões da concorrência até sexta. 📊", 26),
                    _msg("Beatriz Nunes",
                         "Banco pediu projeção de gastos por tier — financeiro já está "
                         "rodando os números.", 10),
                    _msg("Rafael Lima",
                         "Benchmark fechado: nossos tiers atuais perdem em cashback e "
                         "acesso a salas VIP. Recomendo atacar esses dois primeiro.", 2),
                ],
                "decisões": [
                    _msg("Beatriz Nunes",
                         "✅ Marketing participa desde o desenho dos benefícios — não só "
                         "no lançamento.", 24),
                ],
            },
            "files": [
                {"name": "benchmark-cartoes.xlsx", "size": 950_000,
                 "by": "Rafael Lima", "ts": datetime.now() - timedelta(days=1)},
                {"name": "projecao-gastos-tiers.xlsx", "size": 680_000,
                 "by": "Beatriz Nunes", "ts": datetime.now() - timedelta(hours=9)},
            ],
            "objectives": [
                {"id": 1, "title": "Benchmark de benefícios da concorrência",
                 "owner": "Rafael Lima", "status": "em andamento"},
                {"id": 2, "title": "Levantar cláusulas de marca no contrato atual",
                 "owner": "Rafael Lima", "status": "concluído"},
                {"id": 3, "title": "Definir novos tiers do cartão",
                 "owner": "Beatriz Nunes", "status": "pendente"},
                {"id": 4, "title": "Projetar gastos por tier com o financeiro",
                 "owner": "Beatriz Nunes", "status": "em andamento"},
                {"id": 5, "title": "Mapear jornadas de uso do cartão",
                 "owner": None, "status": "pendente"},
            ],
            "meetings": [
                {"id": "M-01", "title": "Revisão de benefícios com o emissor",
                 "when": (datetime.now() + timedelta(days=3)).replace(hour=15, minute=0,
                                                                      second=0, microsecond=0),
                 "attendees": ["Beatriz Nunes", "Rafael Lima"],
                 "link": "meet.google.com/crt-bnfc-020", "ai": True,
                 "created_by": "Beatriz Nunes"},
            ],
            "torre_chat": [],
            "connectors": {
                **default_connectors(),
                "gdrive": {"connected": True, "detail": "Pasta • Cartão 2.0"},
            },
        },
        {
            "id": "AZ-006",
            "title": "Remarcação Self-service no App",
            "vertical": "Experiência do Cliente",
            "desc": ("Novo fluxo de remarcação de voos direto no app, sem passar pela "
                     "central: redução esperada de 30% nos chamados."),
            "created_by": "Renata Farias",
            "created_at": datetime.now() - timedelta(days=2),
            "collaborators": ["Renata Farias", "Bianca Melo", "Lucas Ferreira"],
            "channels": {
                "geral": [
                    _msg("Renata Farias",
                         "Meta: reduzir 30% dos chamados de remarcação. Bianca, consegue "
                         "estimar o esforço do fluxo novo?", 20),
                    _msg("Bianca Melo",
                         "Estimo 6 semanas com a API atual. Protótipo navegável no Figma "
                         "até quinta. 🎨", 4),
                    _msg("Renata Farias",
                         "Central mapeou os 5 motivos de remarcação — 70% é mudança de "
                         "horário pelo próprio cliente. O fluxo precisa nascer disso.", 11),
                    _msg("Lucas Ferreira",
                         "Boa notícia: a API atual aguenta o fluxo novo sem mexer no "
                         "backend. 👍", 2),
                ],
            },
            "files": [
                {"name": "fluxo-remarcacao.fig", "size": 1_800_000,
                 "by": "Bianca Melo", "ts": datetime.now() - timedelta(hours=4)},
                {"name": "motivos-remarcacao-central.pdf", "size": 560_000,
                 "by": "Renata Farias", "ts": datetime.now() - timedelta(hours=10)},
            ],
            "objectives": [
                {"id": 1, "title": "Mapear as jornadas atuais de remarcação na central",
                 "owner": "Renata Farias", "status": "concluído"},
                {"id": 2, "title": "Protótipo navegável do novo fluxo",
                 "owner": "Bianca Melo", "status": "em andamento"},
                {"id": 3, "title": "Definir copy das telas de remarcação",
                 "owner": None, "status": "pendente"},
                {"id": 4, "title": "Levantar os 5 motivos de remarcação na central",
                 "owner": "Renata Farias", "status": "concluído"},
                {"id": 5, "title": "Planejar rollout gradual por rota",
                 "owner": None, "status": "pendente"},
            ],
            "meetings": [
                {"id": "M-01", "title": "Review do protótipo com a central",
                 "when": (datetime.now() + timedelta(days=2)).replace(
                     hour=15, minute=30, second=0, microsecond=0),
                 "attendees": ["Renata Farias", "Bianca Melo", "Lucas Ferreira"],
                 "link": "meet.google.com/rmk-cnt-206", "ai": True,
                 "created_by": "Renata Farias"},
            ],
            "torre_chat": [],
            "connectors": {
                **default_connectors(),
                "github": {"connected": True, "detail": "azul/app-remarcacao"},
                "figma": {"connected": True, "detail": "Time Experiência"},
            },
        },
    ]
    now = datetime.now()
    ss.projects += [
        _proj("AZ-007", "Wi-Fi a Bordo 2.0", "Experiência do Cliente",
              "Upgrade da conectividade em voo com a NetSky Telecom: streaming "
              "liberado, portal de bordo novo e patrocínio nas rotas de lazer.",
              "Renata Farias",
              ["Renata Farias", "Lucas Ferreira", "Pedro Sanches"], 9,
              [_msg("Renata Farias", "Piloto da NetSky aprovado em 3 aeronaves — "
                    "métricas de uso começam a chegar semana que vem. 📶", 46),
               _msg("Pedro Sanches", "Roteiro de comunicação de bordo pronto; "
                    "falta validar o tom com a direção.", 22),
               _msg("Lucas Ferreira", "Portal de bordo: protótipo carrega em 1,8s "
                    "no teste em solo. Meta é ficar abaixo de 2s em voo.", 5),
               _msg("Renata Farias", "Métricas do piloto chegaram: 68% dos "
                    "clientes conectam, pico em voos acima de 2h. 📊", 3),
               _msg("Pedro Sanches", "Patrocinador interessado nas rotas de "
                    "lazer — proposta preliminar na mesa.", 1)],
              [("piloto-netsky-resultados.pdf", 1_900_000, "Renata Farias", 40),
               ("roteiro-comunicacao-bordo.docx", 320_000, "Pedro Sanches", 21),
               ("metricas-piloto-mes1.xlsx", 540_000, "Renata Farias", 2)],
              [("Fechar escopo do piloto com a NetSky Telecom", "Renata Farias",
                "concluído"),
               ("Aprovar identidade do portal de bordo", "Pedro Sanches",
                "concluído"),
               ("Medir consumo de banda por rota", "Lucas Ferreira", "em andamento"),
               ("Definir plano de expansão da frota", "Renata Farias", "pendente"),
               ("Negociar patrocínio nas rotas de lazer", None, "pendente"),
               ("Analisar métricas do primeiro mês do piloto", "Renata Farias",
                "em andamento"),
               ("Fechar contrato de patrocínio das rotas de lazer", "Pedro Sanches",
                "pendente")],
              meetings=[{"id": "M-01", "title": "Checkpoint do piloto NetSky",
                         "when": (now + timedelta(days=1)).replace(
                             hour=11, minute=0, second=0, microsecond=0),
                         "attendees": ["Renata Farias", "Lucas Ferreira"],
                         "link": "meet.google.com/wfi-brd-207", "ai": True,
                         "created_by": "Renata Farias"}],
              conns={"gcal": {"connected": True,
                              "detail": "Agenda • Experiência do Cliente"}}),
        _proj("AZ-008", "Check-in em 1 Toque", "TI & Digital",
              "Novo check-in do app: um toque, documento salvo e assento "
              "sugerido pelo histórico. Meta de 70% dos embarques pelo app.",
              "Tiago Alves",
              ["Tiago Alves", "Lucas Ferreira", "Bianca Melo", "Marina Costa"], 12,
              [_msg("Tiago Alves", "Squad formada. Primeira sprint foca no fluxo "
                    "de documento salvo — é onde o funil mais quebra hoje.", 70),
               _msg("Bianca Melo", "Protótipo do toque único testado com 8 "
                    "clientes: 7 completaram sem ajuda. 🎯", 30),
               _msg("Marina Costa", "Comunicação do lançamento: sugiro campanha "
                    "focada em quem viaja a trabalho — são 60% dos check-ins.", 8),
               _msg("Tiago Alves", "Biometria homologada com a segurança da "
                    "informação — sem ressalvas. ✅", 6),
               _msg("Marina Costa", "Roteiro do vídeo de lançamento na v1: 20 "
                    "segundos, foco total no 'um toque'.", 2)],
              [("fluxo-checkin-v2.fig", 2_200_000, "Bianca Melo", 28),
               ("funil-checkin-atual.xlsx", 760_000, "Tiago Alves", 65),
               ("roteiro-video-lancamento.docx", 290_000, "Marina Costa", 2)],
              [("Mapear funil atual de check-in", "Tiago Alves", "concluído"),
               ("Testar protótipo com clientes reais", "Bianca Melo", "concluído"),
               ("Implementar documento salvo com biometria", "Lucas Ferreira",
                "em andamento"),
               ("Definir campanha de lançamento", "Marina Costa", "pendente"),
               ("Homologar com a operação de aeroportos", None, "pendente"),
               ("Homologar biometria com a segurança da informação", "Tiago Alves",
                "concluído"),
               ("Produzir vídeo de lançamento de 20s", "Marina Costa", "pendente")],
              meetings=[{"id": "M-01", "title": "Demo da sprint 1 para o time",
                         "when": (now - timedelta(days=2)).replace(
                             hour=16, minute=0, second=0, microsecond=0),
                         "attendees": ["Tiago Alves", "Lucas Ferreira",
                                       "Bianca Melo"],
                         "link": "meet.google.com/chk-spr-208", "ai": True,
                         "created_by": "Tiago Alves"}],
              conns={"github": {"connected": True, "detail": "azul/checkin-app"}}),
        _proj("AZ-009", "Rota Inverno Serra Gaúcha", "Malha & Rotas",
              "Voos extras para a temporada de inverno na Serra Gaúcha, em "
              "parceria com a Serra Parques Turismo: frequências, horários e "
              "pacote de divulgação regional.",
              "Otávio Ramos",
              ["Otávio Ramos", "Marina Costa", "Caio Nogueira"], 7,
              [_msg("Otávio Ramos", "Estudo de demanda fechado: procura 40% acima "
                    "do inverno passado. Proposta é dobrar frequências em julho.", 44),
               _msg("Marina Costa", "Serra Parques Turismo topou co-produzir o "
                    "material de divulgação — reunião com eles na sexta.", 12),
               _msg("Otávio Ramos", "Aeroporto de Caxias confirmou capacidade "
                    "para o dobro de frequências em julho. 🏔️", 8),
               _msg("Caio Nogueira", "Página das rotas de inverno pronta em "
                    "staging — falta a foto oficial da Serra Parques.", 3)],
              [("estudo-demanda-inverno.pdf", 1_500_000, "Otávio Ramos", 42),
               ("capacidade-aeroportos-regiao.pdf", 830_000, "Otávio Ramos", 7)],
              [("Fechar estudo de demanda da temporada", "Otávio Ramos",
                "concluído"),
               ("Aprovar malha extra com a operação", "Otávio Ramos",
                "em andamento"),
               ("Co-produzir divulgação com a Serra Parques", "Marina Costa",
                "em andamento"),
               ("Publicar voos extras no site", "Caio Nogueira", "pendente"),
               ("Confirmar capacidade dos aeroportos da região", "Otávio Ramos",
                "concluído"),
               ("Fechar calendário de divulgação regional", "Marina Costa",
                "pendente")],
              meetings=[{"id": "M-01",
                         "title": "Alinhamento com a Serra Parques Turismo",
                         "when": (now + timedelta(days=4)).replace(
                             hour=9, minute=30, second=0, microsecond=0),
                         "attendees": ["Otávio Ramos", "Marina Costa"],
                         "link": "meet.google.com/srr-gch-209", "ai": True,
                         "created_by": "Otávio Ramos"}]),
        _proj("AZ-010", "Cadeia Fria Farma", "Azul Logística",
              "Transporte refrigerado de medicamentos com a BioFrio "
              "Distribuidora: contêineres validados, rastreio de temperatura "
              "ponta a ponta e SLA dedicado.",
              "Carlos Menezes",
              ["Carlos Menezes", "Juliana Prado", "Bianca Melo"], 10,
              [_msg("Carlos Menezes", "Homologação térmica dos contêineres "
                    "aprovada no laboratório da BioFrio. Próximo passo é o voo "
                    "de validação. 🧊", 50),
               _msg("Juliana Prado", "Material comercial para farmacêuticas em "
                    "rascunho — foco em confiabilidade, não em preço.", 16),
               _msg("Bianca Melo", "Painel de temperatura em tempo real no ar "
                    "no ambiente interno — sensores reportando a cada 30s. 🌡️", 9),
               _msg("Carlos Menezes", "Voo de validação marcado: carga simulada "
                    "com sensores da BioFrio na próxima quinta.", 2)],
              [("homologacao-termica.pdf", 2_800_000, "Carlos Menezes", 48),
               ("especificacao-sensores.pdf", 1_100_000, "Bianca Melo", 8)],
              [("Homologar contêineres refrigerados", "Carlos Menezes",
                "concluído"),
               ("Executar voo de validação com carga real", "Carlos Menezes",
                "em andamento"),
               ("Fechar SLA com a BioFrio Distribuidora", None, "pendente"),
               ("Produzir material comercial do serviço", "Juliana Prado",
                "pendente"),
               ("Instrumentar contêiner com sensores", "Bianca Melo",
                "concluído"),
               ("Publicar painel de temperatura em produção", "Bianca Melo",
                "em andamento")],
              meetings=[{"id": "M-01", "title": "Go/no-go do voo de validação",
                         "when": (now + timedelta(days=3)).replace(
                             hour=9, minute=0, second=0, microsecond=0),
                         "attendees": ["Carlos Menezes", "Bianca Melo"],
                         "link": "meet.google.com/cdf-voo-210", "ai": True,
                         "created_by": "Carlos Menezes"}],
              conns={"jira": {"connected": True,
                              "detail": "logistica.atlassian.net"}}),
        _proj("AZ-011", "Campanha Dia dos Pais 2026", "Marketing",
              "Campanha nacional do Dia dos Pais: filme de 30s, mídia digital "
              "segmentada e ativação nos aeroportos com embarque surpresa.",
              "Camila Duarte",
              ["Camila Duarte", "Pedro Sanches", "Marina Costa"], 8,
              [_msg("Camila Duarte", "Conceito aprovado: 'quem te levou longe "
                    "merece ir junto'. Produtora começa segunda. 🎬", 55),
               _msg("Pedro Sanches", "Plano de mídia digital fechado em 3 praças; "
                    "falta só a verba da ativação nos aeroportos.", 27),
               _msg("Marina Costa", "Roteiro do filme na v2 — encurtei a abertura "
                    "e o embarque surpresa ganhou mais tempo de tela.", 9),
               _msg("Camila Duarte", "Produtora contratada! Diária de filmagem "
                    "confirmada para o dia 28, em aeroporto real. 🎬", 5),
               _msg("Pedro Sanches", "Verba da ativação aprovada pela direção — "
                    "podemos orçar os três aeroportos do plano. 🎉", 1)],
              [("conceito-dia-dos-pais.pptx", 4_600_000, "Camila Duarte", 52),
               ("plano-midia-digital.xlsx", 540_000, "Pedro Sanches", 26),
               ("cronograma-producao-filme.xlsx", 410_000, "Camila Duarte", 4)],
              [("Aprovar conceito criativo da campanha", "Camila Duarte",
                "concluído"),
               ("Fechar plano de mídia digital", "Pedro Sanches", "concluído"),
               ("Produzir filme de 30s", "Marina Costa", "em andamento"),
               ("Orçar ativação nos aeroportos", None, "pendente"),
               ("Contratar produtora do filme", "Camila Duarte", "concluído"),
               ("Roteirizar ativação de embarque surpresa", "Pedro Sanches",
                "em andamento")],
              meetings=[{"id": "M-01", "title": "Aprovação do conceito criativo",
                         "when": (now - timedelta(days=1)).replace(
                             hour=15, minute=0, second=0, microsecond=0),
                         "attendees": ["Camila Duarte", "Pedro Sanches",
                                       "Marina Costa"],
                         "link": "meet.google.com/dps-cmp-211", "ai": True,
                         "created_by": "Camila Duarte"},
                        {"id": "M-02", "title": "PPM com a produtora",
                         "when": (now + timedelta(days=3)).replace(
                             hour=10, minute=30, second=0, microsecond=0),
                         "attendees": ["Camila Duarte", "Marina Costa"],
                         "link": "meet.google.com/dps-ppm-212", "ai": True,
                         "created_by": "Camila Duarte"}]),
        _proj("AZ-012", "NPS em Tempo Real", "Experiência do Cliente",
              "Pesquisa de satisfação no desembarque direto no app, com painel "
              "ao vivo por rota e alerta para a equipe de aeroporto quando a "
              "nota despenca.",
              "Renata Farias",
              ["Renata Farias", "Bianca Melo"], 6,
              [_msg("Renata Farias", "Hoje o NPS chega com 45 dias de atraso — "
                    "a meta é saber a nota do voo antes do cliente sair do "
                    "aeroporto.", 33),
               _msg("Bianca Melo", "Push de pesquisa disparando 10 min após o "
                    "pouso no ambiente de testes. ✅", 7),
               _msg("Renata Farias", "Meta batida no teste: 41% de resposta — "
                    "4 vezes o que o e-mail atual entrega. 🎯", 4),
               _msg("Bianca Melo", "Alerta de nota baixa chega pra base em 90 "
                    "segundos no ambiente de teste.", 1)],
              [("prototipo-painel-nps.fig", 1_300_000, "Bianca Melo", 6),
               ("resultados-teste-push.pdf", 470_000, "Renata Farias", 3)],
              [("Definir pergunta única e escala da pesquisa", "Renata Farias",
                "concluído"),
               ("Disparar push pós-pouso no ambiente de testes", "Bianca Melo",
                "em andamento"),
               ("Construir painel ao vivo por rota", "Bianca Melo", "pendente"),
               ("Criar alerta para equipes de aeroporto", None, "pendente"),
               ("Validar taxa de resposta no teste", "Renata Farias",
                "concluído"),
               ("Integrar alerta com as bases regionais", None, "pendente")],
              meetings=[{"id": "M-01", "title": "Rollout do painel com as bases",
                         "when": (now + timedelta(days=4)).replace(
                             hour=14, minute=0, second=0, microsecond=0),
                         "attendees": ["Renata Farias", "Bianca Melo"],
                         "link": "meet.google.com/nps-bas-212", "ai": True,
                         "created_by": "Renata Farias"}]),
        _proj("AZ-013", "Migração do Data Lake", "TI & Digital",
              "Migração dos dados operacionais para o novo data lake: pipelines "
              "reescritos, custo de armazenamento 40% menor e dados de voo "
              "disponíveis em minutos, não horas.",
              "Tiago Alves",
              ["Tiago Alves", "Lucas Ferreira", "Caio Nogueira"], 15,
              [_msg("Tiago Alves", "Fase 1 concluída: dados de pontualidade já "
                    "rodam no ambiente novo, 6x mais rápido. 🚀", 75),
               _msg("Caio Nogueira", "Pipelines de bagagem reescritos; validação "
                    "cruzada com o ambiente antigo termina quinta.", 18),
               _msg("Lucas Ferreira", "Atenção: os dashboards da operação ainda "
                    "apontam para o lake antigo — precisamos de um plano de "
                    "virada sem janela de apagão.", 4),
               _msg("Tiago Alves", "Validação cruzada: 99,97% de consistência. "
                    "Restam só 2 pipelines de exceção. 📐", 2),
               _msg("Lucas Ferreira", "Plano de virada rascunhado: dashboards "
                    "migram em 3 ondas, sempre na madrugada de terça.", 1)],
              [("arquitetura-data-lake.pdf", 3_100_000, "Tiago Alves", 72),
               ("plano-migracao-fase2.xlsx", 890_000, "Caio Nogueira", 17),
               ("plano-virada-3-ondas.pdf", 640_000, "Lucas Ferreira", 1)],
              [("Migrar dados de pontualidade", "Tiago Alves", "concluído"),
               ("Reescrever pipelines de bagagem", "Caio Nogueira", "concluído"),
               ("Validar consistência com o ambiente antigo", "Caio Nogueira",
                "em andamento"),
               ("Planejar virada dos dashboards da operação", "Lucas Ferreira",
                "em andamento"),
               ("Desligar o lake antigo", None, "pendente"),
               ("Tratar os 2 pipelines de exceção", "Caio Nogueira",
                "em andamento"),
               ("Comunicar janelas de virada às áreas", None, "pendente")],
              meetings=[{"id": "M-01", "title": "Go/no-go da fase 2",
                         "when": (now + timedelta(days=5)).replace(
                             hour=16, minute=0, second=0, microsecond=0),
                         "attendees": ["Tiago Alves", "Lucas Ferreira",
                                       "Caio Nogueira"],
                         "link": "meet.google.com/dtl-fs2-213", "ai": True,
                         "created_by": "Tiago Alves"}],
              conns={"github": {"connected": True, "detail": "azul/data-lake"}}),
        _proj("AZ-014", "Pacotes Carnaval Salvador", "Azul Viagens",
              "Pacotes de Carnaval 2027 em Salvador com a Bloco Alvorada "
              "Produções: camarote, traslado e voos extras no pico da folia.",
              "Fernanda Rocha",
              ["Fernanda Rocha", "Pedro Sanches", "Caio Nogueira"], 4,
              [_msg("Fernanda Rocha", "Bloco Alvorada Produções confirmou "
                    "exclusividade do camarote para nossos pacotes. 🎉", 20),
               _msg("Pedro Sanches", "Página de vendas em rascunho; sugiro abrir "
                    "pré-reserva antes do lançamento oficial.", 10),
               _msg("Fernanda Rocha", "Pré-reserva aberta primeiro para a base "
                    "de clientes do Nordeste — e-mail sai amanhã. 🎉", 6),
               _msg("Caio Nogueira", "Malha extra: 14 voos adicionais na semana "
                    "da folia. Aprovação da operação em análise.", 2)],
              [("proposta-camarote-alvorada.pdf", 2_100_000, "Fernanda Rocha", 19),
               ("simulacao-malha-folia.xlsx", 780_000, "Caio Nogueira", 2)],
              [("Fechar exclusividade do camarote", "Fernanda Rocha",
                "concluído"),
               ("Montar página de pré-reserva", "Pedro Sanches", "em andamento"),
               ("Definir malha extra do período", "Caio Nogueira", "pendente"),
               ("Precificar os três formatos de pacote", None, "pendente"),
               ("Abrir pré-reserva para a base do Nordeste", "Pedro Sanches",
                "concluído"),
               ("Aprovar 14 voos extras com a operação", "Caio Nogueira",
                "em andamento")],
              meetings=[{"id": "M-01", "title": "Fechamento dos formatos de pacote",
                         "when": (now + timedelta(days=5)).replace(
                             hour=10, minute=0, second=0, microsecond=0),
                         "attendees": ["Fernanda Rocha", "Pedro Sanches"],
                         "link": "meet.google.com/crn-slv-214", "ai": True,
                         "created_by": "Fernanda Rocha"}],
              conns={"gdrive": {"connected": True,
                                "detail": "Pasta • Carnaval Salvador"}}),
        _proj("AZ-015", "Manual da Marca 3.0", "Marketing",
              "Atualização do manual da marca: tom de voz por canal, uso do "
              "gradiente do céu, acessibilidade e exemplos prontos por vertical.",
              "Camila Duarte",
              ["Camila Duarte", "Sandra Oliveira", "Juliana Prado"], 11,
              [_msg("Camila Duarte", "Auditoria de uso da marca concluída: 60% "
                    "dos desvios vêm de materiais feitos fora do Marketing.", 60),
               _msg("Juliana Prado", "Capítulo de tom de voz em revisão — cada "
                    "vertical ganha exemplos prontos de post e e-mail.", 14),
               _msg("Sandra Oliveira", "Peço um capítulo curto de acessibilidade: "
                    "contraste, legenda e leitura de tela como padrão.", 6),
               _msg("Juliana Prado", "Versão 3.0 diagramada! Revisão final "
                    "circula amanhã para a diretoria. 📘", 3),
               _msg("Camila Duarte", "Depois da aprovação, roadshow pelas "
                    "verticais — 30 minutos por time, exemplos práticos.", 1)],
              [("auditoria-uso-da-marca.pdf", 5_400_000, "Camila Duarte", 58),
               ("manual-marca-v3-rascunho.pdf", 7_200_000, "Juliana Prado", 13),
               ("manual-v3-diagramado.pdf", 9_800_000, "Juliana Prado", 2)],
              [("Concluir auditoria de uso da marca", "Camila Duarte",
                "concluído"),
               ("Escrever capítulo de tom de voz por canal", "Juliana Prado",
                "concluído"),
               ("Incluir capítulo de acessibilidade", "Juliana Prado",
                "em andamento"),
               ("Validar manual com as seis verticais", "Sandra Oliveira",
                "pendente"),
               ("Diagramar a versão final do manual", "Juliana Prado",
                "concluído"),
               ("Agendar roadshow pelas verticais", "Sandra Oliveira",
                "pendente")],
              meetings=[{"id": "M-01", "title": "Revisão do capítulo de tom de voz",
                         "when": (now - timedelta(days=3)).replace(
                             hour=10, minute=0, second=0, microsecond=0),
                         "attendees": ["Camila Duarte", "Juliana Prado",
                                       "Sandra Oliveira"],
                         "link": "meet.google.com/mnl-tom-215", "ai": True,
                         "created_by": "Camila Duarte"}],
              conns={"figma": {"connected": True, "detail": "Marca • Azul 3.0"}}),
        _proj("AZ-016", "Sala VIP Recife", "Experiência do Cliente",
              "Nova sala VIP no terminal de Recife: 400 m², gastronomia regional "
              "e acesso pelas tarifas superiores e convites corporativos.",
              "Renata Farias",
              ["Renata Farias", "Pedro Sanches", "Bianca Melo"], 14,
              [_msg("Renata Farias", "Planta aprovada pela concessionária do "
                    "aeroporto — obra pode começar em agosto. 🏗️", 66),
               _msg("Pedro Sanches", "Sugestão: cardápio assinado por chef "
                    "pernambucano, vira história pra imprensa local.", 23),
               _msg("Renata Farias", "Construtora escolhida entre 3 propostas — "
                    "cronograma de 90 dias de obra. 🏗️", 10),
               _msg("Bianca Melo", "Moodboard da ambientação pronto: referências "
                    "regionais sem cair no clichê.", 4)],
              [("planta-sala-vip-recife.pdf", 3_900_000, "Renata Farias", 64),
               ("cronograma-obra-90-dias.pdf", 1_050_000, "Renata Farias", 9)],
              [("Aprovar planta com a concessionária", "Renata Farias",
                "concluído"),
               ("Fechar operador de gastronomia regional", "Renata Farias",
                "em andamento"),
               ("Definir critérios de acesso", "Pedro Sanches", "pendente"),
               ("Projetar sinalização e ambientação", "Bianca Melo", "pendente"),
               ("Escolher construtora da obra", "Renata Farias", "concluído"),
               ("Aprovar moodboard de ambientação", "Bianca Melo",
                "em andamento")],
              meetings=[{"id": "M-01", "title": "Kickoff da obra com a construtora",
                         "when": (now + timedelta(days=6)).replace(
                             hour=14, minute=0, second=0, microsecond=0),
                         "attendees": ["Renata Farias", "Bianca Melo"],
                         "link": "meet.google.com/vip-rec-216", "ai": True,
                         "created_by": "Renata Farias"}]),
        _proj("AZ-017", "Colheita de Milho Safra 2027", "Malha & Rotas",
              "Programa completo para plantio, colheita e escoamento de milho em "
              "terrenos arrendados ao lado de aeroportos regionais: maquinário, "
              "cronograma de safra e contrato com a Cooperativa Vale Dourado.",
              "Otávio Ramos",
              ["Otávio Ramos", "Agrônomo Consultor"], 5,
              [_msg("Otávio Ramos", "Os terrenos ao lado das pistas regionais "
                    "estão ociosos — arrendando para milho, viram receita na "
                    "entressafra da malha. Cronograma de plantio fechado. 🌽", 36),
               _msg("Agrônomo Consultor", "Solo analisado: produtividade estimada "
                    "de 9,5 t/ha. Maquinário da cooperativa disponível a partir "
                    "de setembro.", 12),
               _msg("Otávio Ramos", "Seguro agrícola cotado em 3 seguradoras — "
                    "fechamos com a de menor franquia. Tudo caminhando. ✅", 7),
               _msg("Agrônomo Consultor", "Janela ideal de plantio: 20/09 a "
                    "10/10. Maquinário reservado junto à cooperativa.", 2)],
              [("cronograma-safra-2027.xlsx", 720_000, "Otávio Ramos", 34),
               ("analise-solo-terrenos.pdf", 2_600_000, "Agrônomo Consultor", 11),
               ("cotacao-seguro-agricola.pdf", 940_000, "Otávio Ramos", 6)],
              [("Arrendar terrenos junto aos aeroportos regionais", "Otávio Ramos",
                "concluído"),
               ("Analisar solo e produtividade esperada", "Agrônomo Consultor",
                "concluído"),
               ("Assinar contrato com a Cooperativa Vale Dourado", "Otávio Ramos",
                "em andamento"),
               ("Comprar sementes e insumos da safra", None, "pendente"),
               ("Planejar escoamento da colheita", None, "pendente"),
               ("Contratar seguro agrícola da safra", "Otávio Ramos",
                "concluído"),
               ("Negociar venda antecipada da produção", None, "pendente")],
              meetings=[{"id": "M-01",
                         "title": "Visita técnica à Cooperativa Vale Dourado",
                         "when": (now - timedelta(days=2)).replace(
                             hour=8, minute=0, second=0, microsecond=0),
                         "attendees": ["Otávio Ramos", "Agrônomo Consultor"],
                         "link": "meet.google.com/mlh-cop-217", "ai": True,
                         "created_by": "Otávio Ramos"}]),
        _proj("AZ-018", "Bagagem Rastreada ao Vivo", "TI & Digital",
              "Rastreamento da mala em tempo real no app, do despacho à esteira, "
              "com notificação a cada etapa e alerta de conexão apertada.",
              "Tiago Alves",
              ["Tiago Alves", "Caio Nogueira"], 13,
              [_msg("Tiago Alves", "Leitores instalados em Campinas e Recife — "
                    "cobertura de 60% dos volumes já no piloto. 🧳", 58),
               _msg("Caio Nogueira", "Tela de trajeto da mala no app em revisão; "
                    "notificação de esteira sai nesta sprint.", 16),
               _msg("Tiago Alves", "Conexões apertadas: alerta prioriza malas "
                    "com menos de 40 minutos de janela. Regra documentada.", 8),
               _msg("Caio Nogueira", "Beta fechado com 500 clientes começa "
                    "segunda — convites saindo hoje. 🧳", 2)],
              [("cobertura-leitores.xlsx", 480_000, "Tiago Alves", 55),
               ("regras-alerta-conexao.pdf", 380_000, "Tiago Alves", 7)],
              [("Instalar leitores em Campinas e Recife", "Tiago Alves",
                "concluído"),
               ("Publicar tela de trajeto no app", "Caio Nogueira", "concluído"),
               ("Ativar notificações por etapa", "Caio Nogueira", "em andamento"),
               ("Expandir leitores para mais 6 bases", None, "pendente"),
               ("Definir regra de alerta de conexão apertada", "Tiago Alves",
                "concluído"),
               ("Rodar beta com 500 clientes", "Caio Nogueira", "em andamento")],
              meetings=[{"id": "M-01", "title": "Leitura dos resultados do beta",
                         "when": (now + timedelta(days=8)).replace(
                             hour=15, minute=0, second=0, microsecond=0),
                         "attendees": ["Tiago Alves", "Caio Nogueira"],
                         "link": "meet.google.com/bgg-bet-218", "ai": True,
                         "created_by": "Tiago Alves"}],
              conns={"github": {"connected": True, "detail": "azul/bagagem-live"}}),
        _proj("AZ-019", "Voos Noturnos Amazônia", "Malha & Rotas",
              "Frequências noturnas para capitais da Amazônia com apoio do "
              "Instituto Rio Negro: conectividade regional e carga essencial "
              "no porão.",
              "Otávio Ramos",
              ["Otávio Ramos", "Marina Costa"], 6,
              [_msg("Otávio Ramos", "Slots noturnos aprovados em Manaus e Belém. "
                    "Falta fechar o acordo de carga essencial com o Instituto.", 30),
               _msg("Marina Costa", "História linda pra marca: o voo que leva "
                    "vacina de dia vira o que traz açaí de madrugada. 📝", 10),
               _msg("Otávio Ramos", "Instituto Rio Negro assina semana que vem — "
                    "carga essencial ganha prioridade de porão.", 6),
               _msg("Marina Costa", "Release da rota noturna rascunhado; embargo "
                    "combinado até a assinatura.", 2)],
              [("estudo-slots-noturnos.pdf", 1_100_000, "Otávio Ramos", 28),
               ("minuta-acordo-instituto.docx", 460_000, "Otávio Ramos", 5)],
              [("Garantir slots noturnos em Manaus e Belém", "Otávio Ramos",
                "concluído"),
               ("Fechar acordo com o Instituto Rio Negro", "Otávio Ramos",
                "em andamento"),
               ("Planejar narrativa da rota para imprensa", "Marina Costa",
                "em andamento"),
               ("Precificar carga essencial no porão", None, "pendente"),
               ("Redigir release do lançamento", "Marina Costa", "em andamento"),
               ("Definir tabela de prioridade do porão", None, "pendente")],
              meetings=[{"id": "M-01", "title": "Assinatura com o Instituto Rio Negro",
                         "when": (now + timedelta(days=6)).replace(
                             hour=11, minute=0, second=0, microsecond=0),
                         "attendees": ["Otávio Ramos", "Marina Costa"],
                         "link": "meet.google.com/amz-ins-219", "ai": True,
                         "created_by": "Otávio Ramos"}]),
        _proj("AZ-020", "Parceria Locadoras de Carro", "Azul Viagens",
              "Reserva de carro junto com o voo: integração com a RodaLivre "
              "Locadora, tarifa combinada e retirada expressa no desembarque.",
              "Fernanda Rocha",
              ["Fernanda Rocha", "Juliana Prado", "Caio Nogueira"], 3,
              [_msg("Fernanda Rocha", "RodaLivre topou balcão expresso nos 5 "
                    "maiores destinos de lazer. Contrato em revisão. 🚗", 18),
               _msg("Juliana Prado", "Testei o fluxo concorrente: nosso combo "
                    "voo+carro pode fechar em 2 telas, contra 6 deles.", 8),
               _msg("Fernanda Rocha", "Contrato assinado com a RodaLivre! ✍️ "
                    "Integração técnica pode começar imediatamente.", 5),
               _msg("Caio Nogueira", "API de disponibilidade respondendo em "
                    "300ms no sandbox — dá pra mostrar carro real na busca.", 1)],
              [("contrato-rodalivre-minuta.docx", 540_000, "Fernanda Rocha", 17),
               ("contrato-rodalivre-assinado.pdf", 690_000, "Fernanda Rocha", 4)],
              [("Fechar contrato com a RodaLivre Locadora", "Fernanda Rocha",
                "concluído"),
               ("Desenhar fluxo de reserva em 2 telas", "Juliana Prado",
                "em andamento"),
               ("Integrar disponibilidade em tempo real", "Caio Nogueira",
                "pendente"),
               ("Definir comunicação do lançamento", None, "pendente"),
               ("Testar API da locadora no sandbox", "Caio Nogueira",
                "concluído"),
               ("Montar balcão expresso nos 5 destinos", None, "pendente")],
              meetings=[{"id": "M-01", "title": "Kickoff técnico da integração",
                         "when": (now + timedelta(days=2)).replace(
                             hour=9, minute=30, second=0, microsecond=0),
                         "attendees": ["Fernanda Rocha", "Caio Nogueira"],
                         "link": "meet.google.com/rdl-int-220", "ai": True,
                         "created_by": "Fernanda Rocha"}]),
        _proj("AZ-021", "Copa do Nordeste 2027", "Marketing",
              "Patrocínio da Copa do Nordeste: marca no gramado, aeronave "
              "adesivada com os times finalistas e ação de embarque nos jogos "
              "decisivos, com a Liga Nordeste de Futebol.",
              "Camila Duarte",
              ["Camila Duarte", "Pedro Sanches", "Marina Costa"], 9,
              [_msg("Camila Duarte", "Proposta da Liga Nordeste recebida: cota "
                    "master com aeronave adesivada. Avaliando contrapartidas. ⚽", 48),
               _msg("Marina Costa", "Levantei o alcance das últimas 3 edições — "
                    "audiência cresceu 25% ao ano. Números no drive.", 20),
               _msg("Camila Duarte", "Contrapartida extra conquistada: naming do "
                    "troféu de artilheiro. ⚽", 9),
               _msg("Pedro Sanches", "Orçamento da adesivagem em mãos: 2 "
                    "fornecedores, 18% de diferença entre eles.", 3)],
              [("proposta-cota-master.pdf", 2_300_000, "Camila Duarte", 45),
               ("alcance-edicoes-anteriores.xlsx", 610_000, "Marina Costa", 19),
               ("orcamento-adesivagem.xlsx", 520_000, "Pedro Sanches", 2)],
              [("Analisar proposta de cota master", "Camila Duarte", "concluído"),
               ("Levantar alcance das edições anteriores", "Marina Costa",
                "concluído"),
               ("Negociar contrapartidas de mídia", "Camila Duarte",
                "em andamento"),
               ("Orçar adesivagem da aeronave", "Pedro Sanches", "pendente"),
               ("Definir aeronave para adesivagem", "Pedro Sanches",
                "concluído"),
               ("Redigir contrato de patrocínio", None, "pendente")],
              meetings=[{"id": "M-01", "title": "Negociação com a Liga Nordeste",
                         "when": (now + timedelta(days=2)).replace(
                             hour=16, minute=30, second=0, microsecond=0),
                         "attendees": ["Camila Duarte", "Pedro Sanches"],
                         "link": "meet.google.com/cpn-lig-221", "ai": True,
                         "created_by": "Camila Duarte"}]),
        _proj("AZ-022", "E-mail Pós-Voo Inteligente", "Marketing",
              "Régua de comunicação pós-voo: agradecimento personalizado, "
              "pesquisa curta e sugestão do próximo destino conforme o perfil "
              "de viagem.",
              "Camila Duarte",
              ["Camila Duarte", "Rafael Lima"], 4,
              [_msg("Camila Duarte", "Hoje o cliente não recebe nada depois do "
                    "voo. Começamos simples: obrigado + pesquisa + 1 sugestão.", 24),
               _msg("Rafael Lima", "Rascunhei 3 variações de assunto — teste A/B "
                    "pronto pra rodar no primeiro disparo. ✉️", 7),
               _msg("Rafael Lima", "Teste interno rodado: 47% de abertura na "
                    "variação B. 🎯", 3),
               _msg("Camila Duarte", "Primeiro disparo piloto vai para 22 mil "
                    "clientes da ponte aérea — público perfeito pra medir.", 1)],
              [("regua-pos-voo-v1.pdf", 890_000, "Rafael Lima", 6),
               ("resultados-teste-interno.xlsx", 340_000, "Rafael Lima", 2)],
              [("Definir os 3 momentos da régua", "Camila Duarte", "concluído"),
               ("Escrever variações para teste A/B", "Rafael Lima",
                "em andamento"),
               ("Integrar dados de destino no disparo", None, "pendente"),
               ("Medir abertura e conversão do piloto", "Rafael Lima",
                "pendente"),
               ("Rodar teste interno de assunto", "Rafael Lima", "concluído"),
               ("Selecionar público do disparo piloto", "Camila Duarte",
                "em andamento")],
              meetings=[{"id": "M-01", "title": "Leitura do disparo piloto",
                         "when": (now + timedelta(days=4)).replace(
                             hour=16, minute=0, second=0, microsecond=0),
                         "attendees": ["Camila Duarte", "Rafael Lima"],
                         "link": "meet.google.com/eml-pil-222", "ai": True,
                         "created_by": "Camila Duarte"}]),
        _proj("AZ-023", "Frota Verde — SAF", "Azul Logística",
              "Uso de combustível sustentável de aviação nos voos cargueiros: "
              "acordo de fornecimento, certificação e selo verde para clientes "
              "corporativos.",
              "Carlos Menezes",
              ["Carlos Menezes", "Jurídico Logística"], 16,
              [_msg("Carlos Menezes", "Fornecedor de SAF confirmou volume para "
                    "10% dos voos cargueiros em 2027. Certificação em análise. 🌱",
                    72),
               _msg("Carlos Menezes", "Clientes corporativos perguntam do selo "
                    "verde toda semana — isso vira argumento comercial forte.", 26),
               _msg("Carlos Menezes", "Certificadora concluiu a auditoria "
                    "inicial — relatório completo em 10 dias. 🌱", 12),
               _msg("Jurídico Logística", "Contrato de fornecimento revisado; "
                    "incluímos cláusula de volume flexível por trimestre.", 5)],
              [("acordo-saf-minuta.pdf", 1_700_000, "Carlos Menezes", 70),
               ("relatorio-pre-auditoria.pdf", 1_250_000, "Carlos Menezes", 11)],
              [("Garantir volume de SAF para 2027", "Carlos Menezes", "concluído"),
               ("Obter certificação da operação", "Carlos Menezes",
                "em andamento"),
               ("Criar selo verde para clientes corporativos", None, "pendente"),
               ("Precificar o adicional sustentável", None, "pendente"),
               ("Passar pela auditoria inicial da certificadora", "Carlos Menezes",
                "concluído"),
               ("Assinar contrato de fornecimento", "Jurídico Logística",
                "em andamento")],
              meetings=[{"id": "M-01", "title": "Selo verde — revisão com clientes",
                         "when": (now + timedelta(days=9)).replace(
                             hour=14, minute=0, second=0, microsecond=0),
                         "attendees": ["Carlos Menezes", "Jurídico Logística"],
                         "link": "meet.google.com/saf-sel-223", "ai": True,
                         "created_by": "Carlos Menezes"}]),
        _proj("AZ-024", "Boas-vindas de Novos Membros", "Azul Fidelidade",
              "Jornada de boas-vindas dos primeiros 90 dias: e-mails de "
              "ativação, tour guiado no app e meta de primeira utilização em "
              "até 30 dias.",
              "Beatriz Nunes",
              ["Beatriz Nunes", "Rafael Lima"], 8,
              [_msg("Beatriz Nunes", "40% dos novos membros nunca fazem a "
                    "primeira utilização — a jornada ataca exatamente isso.", 40),
               _msg("Rafael Lima", "Tour guiado do app escrito; teste com 12 "
                    "clientes na quinta. 📱", 14),
               _msg("Beatriz Nunes", "Teste feito: 9 de 12 completaram o tour. "
                    "O atrito está concentrado na etapa 3.", 6),
               _msg("Rafael Lima", "Etapa 3 reescrita com metade dos passos — "
                    "nova rodada de teste marcada. ✍️", 2)],
              [("jornada-90-dias.pdf", 1_200_000, "Beatriz Nunes", 38),
               ("relatorio-teste-tour.pdf", 610_000, "Beatriz Nunes", 5)],
              [("Mapear os 3 momentos de abandono", "Beatriz Nunes", "concluído"),
               ("Escrever tour guiado do app", "Rafael Lima", "concluído"),
               ("Rodar teste com clientes reais", "Rafael Lima", "em andamento"),
               ("Automatizar régua de ativação", None, "pendente"),
               ("Reduzir atrito da etapa 3 do tour", "Rafael Lima", "concluído"),
               ("Definir meta de ativação em 30 dias", "Beatriz Nunes",
                "pendente")],
              meetings=[{"id": "M-01", "title": "Go-live da jornada de boas-vindas",
                         "when": (now + timedelta(days=7)).replace(
                             hour=10, minute=0, second=0, microsecond=0),
                         "attendees": ["Beatriz Nunes", "Rafael Lima"],
                         "link": "meet.google.com/bvn-glv-224", "ai": True,
                         "created_by": "Beatriz Nunes"}]),
        _proj("AZ-025", "Manutenção Preditiva com IA", "TI & Digital",
              "Sensores da frota alimentando modelos de predição de falhas: "
              "manutenção antes da quebra e menos cancelamentos por "
              "indisponibilidade de aeronave.",
              "Tiago Alves",
              ["Tiago Alves", "Lucas Ferreira"], 18,
              [_msg("Tiago Alves", "Modelo piloto previu 3 das 4 últimas trocas "
                    "de componente com 12 dias de antecedência. 📈", 80),
               _msg("Lucas Ferreira", "Pipeline de telemetria estável; próximo "
                    "passo é o alerta direto para a equipe de manutenção.", 21),
               _msg("Tiago Alves", "Manutenção topou o piloto assistido: alertas "
                    "revisados por humanos durante 60 dias antes do automático.", 10),
               _msg("Lucas Ferreira", "Dashboard de componentes críticos no ar "
                    "para o time de frota. 📈", 3)],
              [("resultados-modelo-piloto.pdf", 2_000_000, "Tiago Alves", 78),
               ("especificacao-dashboard.pdf", 480_000, "Lucas Ferreira", 2)],
              [("Treinar modelo com histórico de falhas", "Tiago Alves",
                "concluído"),
               ("Estabilizar pipeline de telemetria", "Lucas Ferreira",
                "em andamento"),
               ("Criar alerta para a equipe de manutenção", "Lucas Ferreira",
                "pendente"),
               ("Medir cancelamentos evitados no trimestre", None, "pendente"),
               ("Acordar piloto assistido com a manutenção", "Tiago Alves",
                "concluído"),
               ("Publicar dashboard de componentes críticos", "Lucas Ferreira",
                "em andamento")],
              meetings=[{"id": "M-01", "title": "Revisão do modelo com a manutenção",
                         "when": (now + timedelta(days=7)).replace(
                             hour=9, minute=0, second=0, microsecond=0),
                         "attendees": ["Tiago Alves", "Lucas Ferreira"],
                         "link": "meet.google.com/mnt-prd-225", "ai": True,
                         "created_by": "Tiago Alves"}],
              conns={"github": {"connected": True, "detail": "azul/preditiva"}}),
    ]
    # Seed one pending invite so the notification flow demos out of the box
    ss.ncounter = 1
    ss.notifications = [{
        "id": "N-001", "to": "Rafael Lima", "kind": "invite", "project": "AZ-001",
        "from": "Fernanda Rocha", "text": "", "status": "pending",
        "ts": datetime.now() - timedelta(hours=2),
    }]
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
             f"{msgs} mensage{'ns' if msgs != 1 else 'm'} em {len(p['channels'])} "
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
                     f"{m['author']}: “{trunc(m['text'], 110)}”")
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


def _ai_fail(e):
    """Record the failure so the dev popover can show why the fallback fired."""
    st.session_state.claude_ok = False
    st.session_state.last_ai_error = (f"{datetime.now().strftime('%H:%M:%S')} · "
                                      f"{type(e).__name__}: {str(e)[:220]}")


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


BRAND_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "identidade_azul.json")


def _load_brand():
    try:
        with open(BRAND_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


BRAND = _load_brand()


def brand_context():
    """Company identity block injected into every AI diagnosis — so a
    well-run corn harvest still raises a red flag at an airline."""
    if not BRAND:
        return ""
    return ("<identidade_da_empresa>\n"
            f"Empresa: {BRAND['empresa']}\n"
            f"Missão: {BRAND['missao']}\n"
            "História: " + " · ".join(BRAND["historia"]) + "\n"
            "Valores: " + "; ".join(BRAND["valores"]) + "\n"
            "Negócios core: " + "; ".join(BRAND["negocios_core"]) + "\n"
            "FORA do negócio (alerta): " + "; ".join(BRAND["fora_do_negocio"]) + "\n"
            "Prioridades 2026: " + "; ".join(BRAND["prioridades_2026"]) + "\n"
            f"Diretriz de diagnóstico: {BRAND['diretriz_para_anil']}\n"
            "</identidade_da_empresa>")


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
    return brand_context() + "\n\n" + "\n".join(L)[:9000]


TORRE_SYSTEM = (
    "Você é a Torre, a assistente de IA do espaço de projetos 'Torre de Controle Azul' "
    "(protótipo acadêmico inspirado na Azul; todos os dados são fictícios). Seu motor de "
    "IA se chama Anil. Você vive dentro de UM projeto e conhece tudo o que acontece nele "
    "pelo contexto abaixo.\n"
    "Regras: responda sempre em português do Brasil, tom caloroso e direto, no máximo ~120 "
    "palavras, use • para listas. Baseie-se EXCLUSIVAMENTE no contexto; se a informação não "
    "estiver lá, diga isso com naturalidade e sugira onde registrá-la no projeto. Nunca "
    "invente pessoas, decisões, datas ou arquivos. Considere a identidade da empresa "
    "(história, valores, negócios core) ao avaliar o projeto: se algo estiver fora da "
    "estratégia, diga com franqueza.\n\n<contexto_do_projeto>\n{ctx}\n"
    "</contexto_do_projeto>")


def claude_chat(p, question):
    # torre_chat NÃO contém a pergunta atual (torre_reply computa a resposta
    # antes de anexá-la); a API exige que a 1ª mensagem tenha role 'user'.
    hist = p["torre_chat"][-10:]
    if hist and hist[0]["who"] == "torre":
        hist = hist[1:]
    history = [{"role": "assistant" if m["who"] == "torre" else "user",
                "content": m["text"]} for m in hist]
    history.append({"role": "user", "content": question})
    msg = _client().messages.create(
        model=CLAUDE_MODEL, max_tokens=900,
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
        "alerta_estrategico": {"type": ["string", "null"]},
    },
    "required": ["resumo", "observacoes", "proximo_passo", "alerta_estrategico"],
    "additionalProperties": False,
}


def claude_overview(p):
    msg = _client().messages.create(
        model=CLAUDE_MODEL, max_tokens=1600,
        system=TORRE_SYSTEM.format(ctx=build_context(p)),
        output_config={"format": {"type": "json_schema", "schema": OVERVIEW_SCHEMA}},
        messages=[{"role": "user", "content":
                   "Gere a visão executiva deste projeto: 'resumo' (3 a 4 frases sobre "
                   "andamento e clima do projeto), 'observacoes' (exatamente 3 apontamentos "
                   "acionáveis e específicos, citando pessoas/itens reais do contexto), "
                   "'proximo_passo' (a única coisa mais importante a fazer agora) e "
                   "'alerta_estrategico' (null se o projeto adere à identidade e aos "
                   "negócios da empresa; senão, 1-2 frases diretas nomeando o conflito "
                   "com a estratégia/valores — mesmo que a execução esteja impecável)."}])
    data = json.loads(next(b.text for b in msg.content if b.type == "text"))
    return {"resumo": data["resumo"], "observacoes": data["observacoes"][:3],
            "proximo_passo": data["proximo_passo"],
            "alerta_estrategico": data.get("alerta_estrategico"),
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
        model=CLAUDE_MODEL, max_tokens=1600,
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


def torre_reply(p, q):
    """Computa a resposta da Torre a q SEM mutar estado (o append é feito
    depois, merge-safe). Retorna (texto, via)."""
    if get_api_key():
        try:
            r = claude_chat(p, q)
            st.session_state.claude_ok = True
            return r, "claude"
        except Exception as e:
            _ai_fail(e)
    return torre_answer(p, q), "local"


# ─────────────────────────────────────────────────────────────────────────────
# Radar da Torre — cross-project intelligence. Deterministic detection (entity
# collision + theme-cluster synergy) with optional Claude enrichment per finding.
# ─────────────────────────────────────────────────────────────────────────────

PAIR_STOPWORDS = set(norm(w) for w in """para com uma umas um uns dos das nos nas por
sobre entre este esta isso aquele aquela que quem qual quais onde quando como mais
menos muito toda todo todas todos projeto proposta area time equipe semana semanas
mes meses dia dias ano anos nossa nosso ainda tambem prevista proximas""".split())

LOYALTY_THEME = {"fidelidade", "pontos", "tiers", "resgate", "clube", "beneficios",
                 "cartao", "cartoes"}


def _proj_text(p):
    return f"{p['title']}. {p['desc']} " + " ".join(
        m["text"] for ms in p["channels"].values() for m in ms)


def _proj_tokens(p):
    words = re.findall(r"[\w]{5,}", norm(_proj_text(p)))
    return {w for w in words if w not in PAIR_STOPWORDS}


# Termos claramente fora dos negócios da Azul (espelham o fora_do_negocio de
# identidade_azul.json). Determinístico: um projeto que os cita é alerta
# vermelho no painel ANTES mesmo de alguém perguntar ao Anil — é o momento
# "por que a Azul colheria milho?" da demo, visível de cara.
OFF_STRATEGY_TERMS = {
    "milho", "milharal", "colheita", "colher", "plantio", "plantar", "safra",
    "lavoura", "cultivo", "sementes", "hectare", "hectares", "agricola",
    "agricultura", "agronegocio", "mineracao", "minerio", "imobiliario",
    "petroleo", "commodities", "arrendar", "arrendados",
}


def strategy_misfit(p):
    """True se o projeto foge dos negócios core da Azul (regra determinística;
    exige 2+ sinais para não dar falso positivo em projetos legítimos)."""
    return len(OFF_STRATEGY_TERMS & _proj_tokens(p)) >= 2


def _proj_entities(p):
    """Multi-word capitalized sequences ≈ partner names, keyed by first two words."""
    found = re.findall(
        r"[A-ZÁÉÍÓÚÂÊÔÃÕ][\wÀ-ÿ&]+(?:\s+(?:d[aeo]s?\s+)?[A-ZÁÉÍÓÚÂÊÔÃÕ][\wÀ-ÿ&]+)+",
        _proj_text(p))
    keys = {}
    for e in found:
        if len(e) <= 8:
            continue
        key = " ".join(norm(e).split()[:2])
        if key.split()[0] == "azul":
            continue
        keys.setdefault(key, e.strip())
    return keys


def _evidence(p, needles):
    """Quote the project message (or desc) that carries the matched terms."""
    for ch, msgs in p["channels"].items():
        for m in msgs:
            if any(t in norm(m["text"]) for t in needles):
                cut = m["text"][:150] + ("…" if len(m["text"]) > 150 else "")
                return f"{m['author']}, em #{ch}: “{cut}”"
    return f"descrição do projeto: “{p['desc'][:150]}…”"


def compute_findings():
    projs = st.session_state.projects
    findings = []
    ents = {p["id"]: _proj_entities(p) for p in projs}
    for i, pa in enumerate(projs):
        for pb in projs[i + 1:]:
            if pa["vertical"] == pb["vertical"]:
                continue
            shared = set(ents[pa["id"]]) & set(ents[pb["id"]])
            if shared:
                key = sorted(shared)[0]
                name = ents[pa["id"]][key]
                findings.append({
                    "id": f"col:{pa['id']}:{pb['id']}", "type": "colisao",
                    "severity": "alta", "projects": [pa["id"], pb["id"]],
                    "title": f"Negociações paralelas com {name}",
                    "detail": (f"{pa['id']} ({pa['vertical']}) e {pb['id']} "
                               f"({pb['vertical']}) tratam com a mesma contraparte — "
                               f"{name} — em frentes separadas, sem visibilidade mútua. "
                               "Risco de condições conflitantes e perda de alavancagem "
                               "de negociação."),
                    "evidence": [[pa["id"], _evidence(pa, [key])],
                                 [pb["id"], _evidence(pb, [key])]],
                    "recommendation": ("Unificar a frente de negociação antes de qualquer "
                                       "assinatura: uma mesa só, com as duas verticais e "
                                       "marketing presentes."),
                })
    # cartao/cartoes são o MESMO conceito — colapsados para não inflar o
    # limiar de 2 sinais com um projeto que só fala de cartão
    _concept = {"cartoes": "cartao"}
    hits = []
    for p in projs:
        matched = {_concept.get(t, t) for t in LOYALTY_THEME & _proj_tokens(p)}
        if len(matched) >= 2:
            hits.append((p, sorted(matched)))
    if len(hits) >= 2 and len({p["vertical"] for p, _ in hits}) >= 2:
        ids = [p["id"] for p, _ in hits]
        findings.append({
            "id": "syn:" + "-".join(sorted(ids)), "type": "sinergia",
            "severity": "média", "projects": ids,
            "title": f"{len(hits)} programas de pontos e benefícios nascendo em paralelo",
            "detail": ("Iniciativas com mecânica muito parecida (pontos, tiers, resgate) "
                       "estão sendo desenhadas em verticais diferentes — cada uma avaliando "
                       "a própria plataforma. Separadas, duplicam o custo de construção e "
                       "fragmentam a proposta da marca."),
            "evidence": [[p["id"], _evidence(p, matched)] for p, matched in hits],
            "recommendation": ("Uma arquitetura única de benefícios sob o guarda-chuva "
                               "Azul Fidelidade, com uma “skin” por público — e uma "
                               "plataforma só."),
        })
    return findings


def active_findings():
    meta = st.session_state.get("findings_meta", {})
    return [f for f in compute_findings()
            if not meta.get(f["id"], {}).get("dismissed")]


def can_see_radar(name):
    return role_of(name) in ("analista", "direcao")


def create_joint_meeting(f):
    projs = [get_project(pid) for pid in f["projects"] if get_project(pid)]
    pa = projs[0]
    leads = list(dict.fromkeys(p["created_by"] for p in projs))
    attendees = leads + ([CURRENT_USER] if CURRENT_USER not in leads else [])
    when = (datetime.now() + timedelta(days=1)).replace(hour=10, minute=0,
                                                        second=0, microsecond=0)
    nums = [int(m["id"].split("-")[1]) for m in pa["meetings"]]
    mid = f"M-{(max(nums) + 1 if nums else 1):02d}"
    pa["meetings"].append({
        "id": mid, "title": f"Alinhamento conjunto: {' × '.join(f['projects'])}",
        "when": when, "attendees": attendees, "link": meet_link(), "ai": True,
        "created_by": CURRENT_USER,
    })
    for lead in leads:
        if lead != CURRENT_USER:
            notif_add(lead, "info", project=pa["id"], frm=CURRENT_USER,
                      text=(f"{CURRENT_USER} marcou reunião conjunta sobre "
                            f"“{trunc(f['title'], 60)}” — amanhã às 10:00, no {pa['id']}. 🤝"))
    st.session_state.findings_meta.setdefault(f["id"], {})["meeting"] = \
        f"{pa['id']} · {mid}"


FINDING_SCHEMA = {
    "type": "object",
    "properties": {"analise": {"type": "string"}, "impacto": {"type": "string"},
                   "recomendacao": {"type": "string"}},
    "required": ["analise", "impacto", "recomendacao"],
    "additionalProperties": False,
}


def claude_finding(f):
    ctx = []
    for pid in f["projects"]:
        p = get_project(pid)
        msgs = " | ".join(m["text"][:120] for ms in p["channels"].values()
                          for m in ms[-4:])
        ctx.append(f"- {pid} ({p['vertical']}, líder {p['created_by']}): "
                   f"{p['desc'][:220]} Conversas recentes: {msgs}")
    msg = _client().messages.create(
        model=CLAUDE_MODEL, max_tokens=1400,
        output_config={"format": {"type": "json_schema", "schema": FINDING_SCHEMA}},
        messages=[{"role": "user", "content":
                   "Você é a Torre, a IA de gestão de marca de uma companhia aérea "
                   "(protótipo; dados fictícios).\n" + brand_context() +
                   "\nO radar detectou um achado entre "
                   f"projetos.\nTipo: {f['type']} · Título: {f['title']}\nProjetos:\n"
                   + "\n".join(ctx) +
                   "\n\nResponda em português: 'analise' (2-3 frases citando os projetos "
                   "e o que cada lado está fazendo), 'impacto' (1 frase, efeito em "
                   "negócio/marca se nada for feito), 'recomendacao' (1-2 frases, ação "
                   "concreta com quem envolver)."}])
    data = json.loads(next(b.text for b in msg.content if b.type == "text"))
    return {"analise": data["analise"], "impacto": data["impacto"],
            "recomendacao": data["recomendacao"], "ts": datetime.now()}


# ─────────────────────────────────────────────────────────────────────────────
# Direção lens: analyst counts, severity dots and the platform briefing
# ─────────────────────────────────────────────────────────────────────────────

def analysts_on(p):
    return sum(1 for n in p["collaborators"] if role_of(n) == "analista")


def project_severity(p, findings=None):
    """(color, label) from radar findings + Anil's strategy alert."""
    findings = active_findings() if findings is None else findings
    mine = [f for f in findings if p["id"] in f["projects"]]
    if any(f["type"] == "colisao" for f in mine):
        return "#B3261E", "🔴 colisão ativa no radar"
    if strategy_misfit(p) or (p.get("ai_overview") or {}).get("alerta_estrategico"):
        return "#B3261E", "🔴 fora da estratégia da marca"
    if mine:
        return "#E8A317", "🟡 sinergia apontada no radar"
    return "#1E7A46", "🟢 sem achados no radar"


def landing_for(name):
    r = role_of(name)
    if r == "direcao":
        return "painel"
    if r == "analista":
        return "radar"
    return "home"


def platform_context():
    """Compact snapshot of the whole platform for the direção briefing."""
    projs = st.session_state.projects
    finds = active_findings()
    L = [f"Hoje é {datetime.now().strftime('%d/%m/%Y %H:%M')}. "
         f"Plataforma com {len(projs)} projetos."]
    for p in projs:
        objs, done, pct = obj_progress(p)
        nm = next_meeting(p)
        lm = last_message(p)
        L.append(f"- {p['id']} {p['title']} ({p['vertical']}, líder {p['created_by']}): "
                 f"{p['desc'][:140]} | {len(p['collaborators'])} pessoas "
                 f"({analysts_on(p)} analistas de marketing) | checklist {pct}% | "
                 + (f"próxima reunião {nm['when'].strftime('%d/%m %H:%M')} | " if nm else "sem reunião marcada | ")
                 + (f"última conversa {day_label(lm[1]['ts'])}" if lm else "sem conversas"))
    for f in finds:
        L.append(f"RADAR {'⚠️ COLISÃO' if f['type'] == 'colisao' else '🤝 SINERGIA'} "
                 f"(severidade {f['severity']}): {f['title']} — envolve "
                 f"{', '.join(f['projects'])}. {f['detail'][:160]}")
    pend = sum(1 for n in st.session_state.notifications
               if n["kind"] == "invite" and n["status"] == "pending")
    L.append(f"Convites pendentes na plataforma: {pend}.")
    return brand_context() + "\n\n" + "\n".join(L)[:8000]


def claude_briefing():
    msg = _client().messages.create(
        model=CLAUDE_MODEL, max_tokens=2500,
        output_config={"format": {"type": "json_schema", "schema": OVERVIEW_SCHEMA}},
        messages=[{"role": "user", "content":
                   "Você é a Torre, IA de gestão de marca de uma companhia aérea "
                   "(protótipo; dados fictícios). Gere o briefing executivo da plataforma "
                   "para a direção com base no panorama abaixo. Responda em português: "
                   "'resumo' (3-4 frases: panorama geral, maior risco, maior oportunidade), "
                   "'observacoes' (exatamente 3 apontamentos acionáveis citando projetos e "
                   "pessoas reais), 'proximo_passo' (a ação mais importante agora) e "
                   "'alerta_estrategico' (null se o portfólio adere à identidade da "
                   "empresa; senão, 1-2 frases nomeando qual projeto foge da estratégia "
                   "e por quê).\n\n" + platform_context()}])
    data = json.loads(next(b.text for b in msg.content if b.type == "text"))
    return {"resumo": data["resumo"], "observacoes": data["observacoes"][:3],
            "proximo_passo": data["proximo_passo"],
            "alerta_estrategico": data.get("alerta_estrategico"),
            "via": "claude", "ts": datetime.now()}


def local_briefing():
    projs = st.session_state.projects
    finds = active_findings()
    cols = [f for f in finds if f["type"] == "colisao"]
    with_mkt = [p for p in projs if analysts_on(p) >= 1]
    pct_mkt = round(100 * len(with_mkt) / len(projs)) if projs else 0
    all_objs = [o for p in projs for o in p.get("objectives", [])]
    done = sum(1 for o in all_objs if o["status"] == "concluído")
    pct_obj = round(100 * done / len(all_objs)) if all_objs else 0
    verts = {p["vertical"] for p in projs}
    achados = (f"{len(finds)} achados ativos" if len(finds) != 1 else "1 achado ativo")
    resumo = (f"A plataforma acompanha {len(projs)} projetos em {len(verts)} verticais. "
              f"O checklist geral está {pct_obj}% concluído e {pct_mkt}% dos projetos têm "
              f"marketing a bordo. O radar mantém {achados}"
              + (f" — atenção especial para “{cols[0]['title']}”." if cols else "."))
    obs = []
    for f in finds[:2]:
        icon = "⚠️" if f["type"] == "colisao" else "🤝"
        rec = trunc(f["recommendation"], 120)
        obs.append(f"{icon} {f['title']} ({' × '.join(f['projects'][:3])}) — {rec}")
    sem_mkt = [p["id"] for p in projs if analysts_on(p) == 0]
    if sem_mkt:
        obs.append(f"📣 Projetos sem analista de marketing a bordo: {', '.join(sem_mkt)} "
                   "— considere convites para antecipar a marca nas decisões.")
    pend = sum(1 for n in st.session_state.notifications
               if n["kind"] == "invite" and n["status"] == "pending")
    if pend:
        obs.append(f"🔔 {pend} convite(s) aguardando aceite na plataforma.")
    proximo = (cols[0]["recommendation"] if cols
               else "Manter o ritmo: revisar os checklists e confirmar as próximas reuniões.")
    return {"resumo": resumo, "observacoes": obs[:3], "proximo_passo": proximo,
            "via": "local", "ts": datetime.now()}


def render_briefing(where):
    """The direção 'request AI' block — shown on home and on the painel."""
    br = st.session_state.get("briefing")
    if br:
        if br.get("alerta_estrategico"):
            H(f'<div style="background:#FDF4F3;border-left:4px solid #B3261E;'
              f'border-radius:12px;padding:12px 16px;margin-bottom:10px;">'
              f'<div style="color:#B3261E;font-weight:700;font-size:12.5px;'
              f'letter-spacing:.4px;">🚩 ALERTA DE ESTRATÉGIA · apontado por Anil</div>'
              f'<div class="fdetail" style="margin-top:3px;">'
              f'{esc(br["alerta_estrategico"])}</div></div>')
        via = "por Anil" if br["via"] == "claude" else "por regras locais"
        obs = "".join(f'<div class="insight"><span style="font-size:15px;">✨</span>'
                      f'<span>{esc(t)}</span></div>' for t in br["observacoes"])
        H(f'<div class="torre-hero">'
          f'<span class="torre-chip">✨ BRIEFING DA TORRE · {esc(via)} · '
          f'{br["ts"].strftime("%H:%M")}</span>'
          f'<div class="torre-sum">{esc(br["resumo"])}</div></div>')
        if obs:
            H(obs)
        H(f'<div class="insight" style="border-left:3px solid #1B6FE0;">'
          f'<span style="font-size:15px;">🎯</span><span><b>Próximo passo:</b> '
          f'{esc(br["proximo_passo"])}</span></div>')
        lbl, kind = "🔄 Atualizar briefing", "secondary"
    else:
        lbl, kind = "✨ Pedir briefing à Torre", "primary"
    c1, _ = st.columns([2, 4])
    if c1.button(lbl, key=f"brief_{where}", type=kind, use_container_width=True,
                 help="A Torre lê todos os projetos e o radar e resume para a direção."):
        with st.spinner("A Torre está lendo todos os projetos e o radar…"):
            result = None
            if get_api_key():
                try:
                    result = claude_briefing()
                    st.session_state.claude_ok = True
                except Exception as e:
                    _ai_fail(e)
            st.session_state.briefing = result or local_briefing()
            save_data()
        st.rerun()


# ─────────────────────────────────────────────────────────────────────────────
# Shared UI
# ─────────────────────────────────────────────────────────────────────────────

def topbar():
    me = PEOPLE[CURRENT_USER]
    H(f'<div class="topbar">'
      f'<div class="brand"><div class="brand-logo">{brand_mark(40)}</div>'
      f'<div><div class="brand-name">Torre de Controle Azul</div>'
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

    if can_create_projects(CURRENT_USER):
        with st.expander("➕  Embarcar novo projeto",
                         expanded=not st.session_state.projects):
            with st.form("new_project", clear_on_submit=True):
                c1, c2 = st.columns([2.2, 1])
                title = c1.text_input("Nome do projeto *",
                                      placeholder="ex.: Parceria de milhas com varejo")
                c2.text_input("Vertical", value=me["area"], disabled=True)
                desc = st.text_area("Descrição", height=90,
                                    placeholder="Sobre o que é este projeto? (objetivo, parceiros, prazos…)")
                collabs = st.multiselect(
                    "Convidar colaboradores", [n for n in PEOPLE if n != CURRENT_USER],
                    placeholder="Quem você quer convidar? (eles recebem o convite nas 🔔)",
                    format_func=lambda n: f"{n} — {PEOPLE[n]['area']}")
                ok = st.form_submit_button("Embarcar projeto 🛫", type="primary")
            if ok:
                if not title.strip():
                    st.error("Dê um nome ao projeto para embarcar.")
                else:
                    sync_from_disk()   # pcounter fresco → sem IDs duplicados
                    pid = f"AZ-{st.session_state.pcounter:03d}"
                    st.session_state.pcounter += 1
                    st.session_state.projects.insert(0, {
                        "id": pid, "title": title.strip(), "vertical": me["area"],
                        "desc": desc.strip() or "Sem descrição por enquanto.",
                        "created_by": CURRENT_USER, "created_at": datetime.now(),
                        "collaborators": [CURRENT_USER],
                        "channels": {"geral": [_msg(
                            CURRENT_USER,
                            f"Bem-vindos ao {title.strip()}! 🛫 Este é o canal geral do projeto.", 0)]},
                        "files": [], "objectives": [], "meetings": [], "torre_chat": [],
                        "connectors": default_connectors(),
                    })
                    for person in collabs:
                        notif_add(person, "invite", project=pid, frm=CURRENT_USER)
                    extra = (f" Convites enviados a {len(collabs)} pessoa(s). 🔔"
                             if collabs else "")
                    save_data()
                    st.toast(f"Projeto {pid} embarcado!{extra} 🛫", icon="✈️")
                    st.session_state.view = pid
                    st.rerun()
    else:
        H('<div class="honesty" style="background:#F7FAFF;border:1px solid #E3ECF8;'
          'border-radius:14px;padding:12px 16px;color:#47546B;font-size:13px;">'
          '🎫 Projetos nascem com as lideranças de vertical — você embarca por convite. '
          'Fique de olho nas <b>🔔 Notificações</b>.</div>')

    if sees_all_projects(CURRENT_USER):
        st.write("")
        render_briefing("home")

    st.write("")
    visible = [p for p in st.session_state.projects
               if can_see_project(p, CURRENT_USER)]
    scope = ("visão de direção — todos os projetos" if sees_all_projects(CURRENT_USER)
             else "projetos em que você está a bordo")
    H(f'<div style="display:flex;justify-content:space-between;align-items:baseline;">'
      f'<span class="h2">Projetos embarcados</span>'
      f'<span class="note">{len(visible)} projeto{"s" if len(visible) != 1 else ""} · '
      f'{esc(scope)}</span></div>')
    st.write("")

    if not visible:
        if can_create_projects(CURRENT_USER):
            H('<div class="empty"><div class="big">✈️</div>Nenhum projeto ainda.<br>'
              'Crie o primeiro acima — leva menos de um minuto.</div>')
        else:
            H('<div class="empty"><div class="big">✈️</div>Você ainda não está em '
              'nenhum projeto.<br>Quando te convidarem, o convite aparece nas '
              '🔔 Notificações.</div>')
        return

    direcao = sees_all_projects(CURRENT_USER)
    finds = active_findings() if direcao else []
    cols = st.columns(2)
    for i, p in enumerate(visible):
        msgs = sum(len(v) for v in p["channels"].values())
        objs, done, _ = obj_progress(p)
        obj_meta = f'<span>✅ {len(done)}/{len(objs)}</span>' if objs else ""
        conn_n = sum(1 for c in p.get("connectors", {}).values() if c["connected"])
        obj_meta += f'<span>🔌 {conn_n}</span>' if conn_n else ""
        if direcao:
            a_n = analysts_on(p)
            color, sev_label = project_severity(p, finds)
            obj_meta += (f'<span title="analistas de marketing a bordo">📣 {a_n}</span>'
                         f'<span class="sevdot" style="background:{color};" '
                         f'title="{esc(sev_label)}"></span>')
        with cols[i % 2]:
            H(f'<div class="card">'
              f'<div class="card-strip"><span class="card-code">✈ {esc(p["id"])}</span>'
              f'<span class="badge">{esc(p["vertical"])}</span></div>'
              f'<div class="card-body">'
              f'<div class="card-title" title="{esc(p["title"])}">{esc(p["title"])}</div>'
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

@st.fragment(run_every=2)
def _conversas_live(pid):
    """Conversas em tempo real: a cada tick sincroniza do disco — duas
    sessões (dois jurados) trocam mensagens e veem chegar sem recarregar."""
    sync_from_disk()
    # identidade DENTRO do fragment vem do session_state (isolado por sessão);
    # o global CURRENT_USER pertence à última execução COMPLETA de qualquer
    # sessão do processo e vazaria a autoria entre dois jurados.
    me = st.session_state.user
    p = get_project(pid)
    if p is None:
        st.info("Este projeto não está mais nesta base (demo restaurada). "
                "Volte para 🎫 Projetos.")
        return

    ch_col, new_col = st.columns([4, 1.1])
    channels = list(p["channels"].keys())
    with ch_col:
        channel = st.radio("canais", channels, horizontal=True,
                           format_func=lambda c: f"#  {c}",
                           key=f"ch_{p['id']}", label_visibility="collapsed")
    if channel not in p["channels"]:
        channel = channels[0]
    with new_col:
        with st.popover("＋ canal", use_container_width=True):
            with st.form(f"newch_{p['id']}", clear_on_submit=True, border=False):
                cname = st.text_input("Nome do canal", placeholder="ex.: contratos")
                ch_ok = st.form_submit_button("Criar canal", type="primary")
            if ch_ok:
                slug = slugify(cname)
                if slug and slug not in p["channels"]:
                    commit_append(p["id"],
                                  lambda fp: fp["channels"].setdefault(slug, []))
                    st.toast(f"Canal #{slug} criado.", icon="💬")
                    st.rerun(scope="fragment")

    if p["connectors"]["slack"]["connected"]:
        st.caption(f"💬 Canais espelhados no Slack do time "
                   f"({p['connectors']['slack']['detail']}) — sincronização simulada.")

    msgs = p["channels"][channel]
    if not msgs:
        H('<div class="empty"><div class="big">💬</div>Canal novinho em folha.<br>'
          'Dê o pontapé inicial abaixo. ✈️</div>')
    else:
        items = []
        last_day = None
        for m in msgs:
            d = day_label(m["ts"])
            if d != last_day:
                items.append(f'<div class="daysep"><hr><span>{esc(d)}</span><hr></div>')
                last_day = d
            you = ('<span class="myou">(você)</span>'
                   if m["author"] == me else "")
            items.append(
                f'<div class="msg">{avatar(m["author"], 34, 12)}<div>'
                f'<div class="mhead"><span class="mname">{esc(m["author"])}</span>{you}'
                f'<span class="mtime">{m["ts"].strftime("%H:%M")}</span></div>'
                f'<div class="mtext">{esc(m["text"])}</div></div></div>')
        # .feed usa column-reverse (preso na última mensagem) → itens invertidos
        H(f'<div class="feed">{"".join(reversed(items))}</div>')

    with st.form(f"send_{p['id']}_{channel}", clear_on_submit=True, border=False):
        c1, c2 = st.columns([6, 1])
        txt = c1.text_input("Mensagem", key=f"msg_{p['id']}_{channel}",
                            placeholder=f"Mensagem para #{channel}",
                            label_visibility="collapsed")
        sent = c2.form_submit_button("Enviar ➤", type="primary",
                                     use_container_width=True)
    if sent and txt.strip():
        body = txt.strip()
        commit_append(p["id"], lambda fp: fp["channels"].setdefault(
            channel, []).append(_msg(me, body, 0)))
        st.rerun(scope="fragment")


@st.fragment(run_every=3)
def _torre_chat_live(pid):
    """Chat da Torre em tempo real (mesma mecânica das Conversas)."""
    sync_from_disk()
    me = st.session_state.user   # isolado por sessão (ver _conversas_live)
    p = get_project(pid)
    if p is None:
        return

    if p["torre_chat"]:
        items = []
        for m in p["torre_chat"]:
            if m["who"] == "torre":
                src = ("✨ Anil" if m.get("via") == "claude" else "regras locais")
                who = ('<span class="mname">Torre</span>'
                       f'<span class="myou">{src}</span>')
                avt = ('<span class="avt avt-torre" style="width:34px;height:34px;'
                       'font-size:14px;">✈</span>')
            else:
                who = (f'<span class="mname">{esc(m["author"])}</span>'
                       + ('<span class="myou">(você)</span>'
                          if m["author"] == me else ""))
                avt = avatar(m["author"], 34, 12)
            body = esc(m["text"]).replace("\n", "<br>")
            items.append(f'<div class="msg">{avt}<div>'
                         f'<div class="mhead">{who}'
                         f'<span class="mtime">{m["ts"].strftime("%H:%M")}</span></div>'
                         f'<div class="mtext">{body}</div></div></div>')
        H(f'<div class="feed">{"".join(reversed(items))}</div>')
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
        think = ("Anil está pensando… ✨" if get_api_key()
                 else "A Torre está analisando o projeto…")
        with st.spinner(think):
            if not get_api_key():
                time.sleep(0.5)
            sync_from_disk()
            snap = get_project(p["id"])
            if snap is not None:
                # computa a resposta sobre um snapshot só-leitura; só então
                # sincroniza e anexa (janela de clobber = apenas o append)
                ans, via = torre_reply(snap, question)
                now = datetime.now()
                commit_append(p["id"], lambda fp: fp["torre_chat"].extend([
                    {"who": "user", "author": me, "text": question, "ts": now},
                    {"who": "torre", "text": ans, "ts": now, "via": via},
                ]))
        st.rerun(scope="fragment")


def view_project(p):
    can_edit = (CURRENT_USER == p["created_by"]
                or role_of(CURRENT_USER) == "direcao")
    c_back, _sp, c_edit = st.columns([0.6, 4.1, 0.9])
    if c_back.button("←  Projetos", key="back"):
        st.session_state.view = "home"
        st.rerun()
    if can_edit:
        with c_edit.popover("✏️ Editar", use_container_width=True):
            st.caption("Só quem criou o projeto e a direção podem editar.")
            with st.form(f"edit_{p['id']}", border=False):
                nt = st.text_input("Nome do projeto", value=p["title"],
                                   max_chars=80, key=f"edt_{p['id']}")
                nd = st.text_area("Descrição", value=p["desc"], height=90,
                                  max_chars=400, key=f"edd_{p['id']}")
                if st.form_submit_button("Salvar alterações", type="primary",
                                         use_container_width=True):
                    if nt.strip():
                        commit_append(p["id"], lambda fp: fp.update(
                            {"title": nt.strip(), "desc": nd.strip()}))
                        st.toast("Projeto atualizado. ✏️", icon="✅")
                        st.rerun()
                    else:
                        st.toast("O nome não pode ficar vazio.", icon="⚠️")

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
        for f in active_findings():
            if p["id"] not in f["projects"]:
                continue
            is_col = f["type"] == "colisao"
            others = [pid for pid in f["projects"] if pid != p["id"]]
            hint = ("veja os detalhes no 📡 Radar" if can_see_radar(CURRENT_USER)
                    else "a Torre já alertou marketing e direção")
            H(f'<div class="finding {"col" if is_col else "syn"}" '
              f'style="padding:12px 16px;margin-bottom:10px;">'
              f'<div class="fhead" style="color:{"#B3261E" if is_col else "#1E7A46"};">'
              f'{"⚠️ COLISÃO ENTRE PROJETOS" if is_col else "🤝 SINERGIA ENTRE PROJETOS"}'
              f' · com {esc(", ".join(others))}</div>'
              f'<div class="fdetail"><b>{esc(f["title"])}.</b> '
              f'{esc(f["recommendation"])} <i>({esc(hint)})</i></div></div>')
        ov = p.get("ai_overview")
        ai_alert = ov.get("alerta_estrategico") if ov else None
        # faixa vermelha: o parecer do Anil quando existe; senão, o aviso
        # determinístico (aparece de cara, sem precisar gerar a visão)
        if ai_alert or strategy_misfit(p):
            src = "apontado por Anil" if ai_alert else "detectado pela Torre"
            body = (ai_alert if ai_alert else
                    "Este projeto parece fora dos negócios core da Azul — aviação, "
                    "viagens, logística aérea, fidelidade e experiência do cliente. "
                    "Gere a visão com Anil para o parecer completo.")
            H(f'<div style="background:#FDF4F3;border-left:4px solid #B3261E;'
              f'border-radius:12px;padding:12px 16px;margin-bottom:10px;">'
              f'<div style="color:#B3261E;font-weight:700;font-size:12.5px;'
              f'letter-spacing:.4px;">🚩 ALERTA DE ESTRATÉGIA · {src}</div>'
              f'<div class="fdetail" style="margin-top:3px;">{esc(body)}</div></div>')
        if ov:
            H(f'<div class="torre-hero">'
              f'<span class="torre-chip">✨ VISÃO DA TORRE · por Anil · '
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
              f'<div class="sn">{len(p["channels"])} '
              f'{"canal" if len(p["channels"]) == 1 else "canais"}</div></div>')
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
              f'<div class="sn">{esc(trunc(nm["title"], 34)) if nm else "nada agendado"}</div></div>')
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
            ov_lbl = "🔄 Atualizar visão com Anil" if ov else "✨ Gerar visão com Anil"
            bcol, _ = st.columns([2, 4])
            if bcol.button(ov_lbl, key=f"ovbtn_{p['id']}", type="primary",
                           use_container_width=True):
                with st.spinner("Anil está lendo tudo o que aconteceu no projeto…"):
                    try:
                        ov_new = claude_overview(p)
                        st.session_state.claude_ok = True
                        commit_append(p["id"],
                                      lambda fp: fp.update({"ai_overview": ov_new}))
                    except Exception as e:
                        _ai_fail(e)
                        st.toast("Não consegui falar com o Anil agora — mantive a visão local.",
                                 icon="⚠️")
                st.rerun()
        else:
            st.caption("✨ Conecte o Anil na página **✨ IA da Torre** para gerar a visão executiva "
                       "e as respostas com IA de verdade.")

        st.divider()
        chat_note = ("Respostas por **Anil ✨**, a IA da Torre, com base em tudo que acontece "
                     "no projeto — com fallback local automático se a chamada falhar."
                     if get_api_key() else
                     "Sem o Anil nesta sessão: respostas por regras locais sobre os dados "
                     "reais do projeto. Conecte na página **✨ IA da Torre**.")
        H('<div class="h3">Pergunte à Torre 🛰</div>')
        st.caption(chat_note)

        _torre_chat_live(p["id"])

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
                oid = o["id"]
                commit_append(p["id"], lambda fp: [ob.update({"status": nxt})
                              for ob in fp["objectives"] if ob["id"] == oid])
                st.toast(f"“{trunc(o['title'], 40)}” → {nxt}",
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
                save_data()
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
            save_data()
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
                save_data()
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
                save_data()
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
                                except Exception as e:
                                    _ai_fail(e)
                            m["ata"] = result or fallback_ata(p, m)
                        save_data()
                        st.rerun()
                else:
                    src = "por Anil ✨" if ata["via"] == "claude" else "por regras locais"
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
                            save_data()
                            st.toast(f"{added} objetivo(s) enviados ao checklist. 🎯",
                                     icon="✅" if added else "ℹ️")
                            st.rerun()
                    if cb.button("🔄 Regerar", key=f"atare_{p['id']}_{m['id']}",
                                 use_container_width=True):
                        m["ata"] = None
                        save_data()
                        st.rerun()
            st.write("")

    # ── Conversas (Slack-like) ────────────────────────────────────────────
    with tab_chat:
        _conversas_live(p["id"])

    # ── Arquivos (Drive-like) ─────────────────────────────────────────────
    with tab_files:
        up = st.file_uploader("Enviar arquivos para o projeto", accept_multiple_files=True,
                              key=f"up_{p['id']}")
        if up:
            # o uploader devolve os MESMOS arquivos em todo rerun; sem rastrear
            # o file_id, um arquivo removido seria reinserido no rerun seguinte
            done_ids = st.session_state.setdefault(f"updone_{p['id']}", set())
            added = 0
            for f in up:
                if f.file_id in done_ids:
                    continue
                done_ids.add(f.file_id)
                if f.name not in {x["name"] for x in p["files"]}:
                    p["files"].insert(0, {"name": f.name, "size": f.size,
                                          "by": CURRENT_USER, "ts": datetime.now()})
                    added += 1
            if added:
                save_data()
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
                save_data()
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
                if can_edit and name != p["created_by"]:
                    if cc2.button("✕", key=f"rm_{p['id']}_{name}", help=f"Remover {name}"):
                        p["collaborators"].remove(name)
                        save_data()
                        st.toast(f"{name} desembarcou do projeto.", icon="👋")
                        st.rerun()
            for inv in pending_invites_for(p["id"]):
                cc1, cc2 = st.columns([6, 0.7])
                with cc1:
                    H(f'<div class="prow" style="opacity:.75;border-style:dashed;">'
                      f'{avatar(inv["to"], 36, 13)}'
                      f'<div style="flex:1;"><div class="pname">{esc(inv["to"])} '
                      f'<span class="opill op-pendente">CONVITE PENDENTE</span></div>'
                      f'<div class="pmeta">convidado(a) por {esc(inv["from"])} · '
                      f'{day_label(inv["ts"]).lower()}</div></div></div>')
                if can_edit and cc2.button("✕", key=f"rvk_{p['id']}_{inv['id']}",
                                           help="Cancelar convite"):
                    inv["status"] = "revoked"
                    save_data()
                    st.toast("Convite cancelado.", icon="↩️")
                    st.rerun()
        with c2:
            if not can_edit:
                H('<div class="panel"><div class="h3">Convidar pessoas</div>'
                  '<div class="note" style="margin-top:6px;">Só quem criou o projeto e '
                  'a direção podem convidar ou remover pessoas. 🔒</div></div>')
            else:
                H('<div class="panel"><div class="h3">Convidar pessoas</div>'
                  '<div class="note" style="margin-bottom:6px;">Como no GitHub: quem é '
                  'convidado recebe uma 🔔 notificação e escolhe aceitar.</div></div>')
                st.write("")
                already_invited = {n["to"] for n in pending_invites_for(p["id"])}
                options = [n for n in PEOPLE
                           if n not in p["collaborators"] and n not in already_invited]
                with st.form(f"addpeople_{p['id']}", clear_on_submit=True, border=False):
                    picks = st.multiselect("Do diretório", options,
                                           placeholder="Buscar pessoa…",
                                           format_func=lambda n: f"{n} — {PEOPLE[n]['area']}")
                    guest = st.text_input("Ou convidado externo (entra direto)",
                                          placeholder="nome do(a) convidado(a)")
                    add_ok = st.form_submit_button("Enviar convites ✈️", type="primary",
                                                   use_container_width=True)
                if add_ok:
                    sent = 0
                    for person in picks:
                        notif_add(person, "invite", project=p["id"], frm=CURRENT_USER)
                        sent += 1
                    direct = guest.strip()
                    if direct and direct not in p["collaborators"]:
                        p["collaborators"].append(direct)
                    if sent or direct:
                        bits = []
                        if sent:
                            bits.append(f"{sent} convite(s) enviado(s) 🔔")
                        if direct:
                            bits.append(f"{direct} embarcou como convidado(a)")
                        save_data()
                        st.toast(" · ".join(bits), icon="✈️")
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
                        save_data()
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
                            save_data()
                            st.toast(f"{name} conectado ao {p['id']}! (simulado)", icon="🔌")
                            st.rerun()
                st.write("")
        H('<div class="note" style="margin-top:4px;">🧠 A IA da Torre (Anil ✨) é conectada uma '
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
      '<div class="sub">O Anil ✨ é o cérebro de todos os projetos — conectado uma única vez, '
      'aqui. As ferramentas de cada time (Slack, Drive, Agenda…) se conectam dentro de cada '
      'projeto.</div></div>')
    st.write("")

    # ── Anil (real AI) — featured card ────────────────────────────────────
    state, label = claude_status()
    css = {"on": "cs-on", "ready": "cs-ready", "warn": "cs-warn", "off": "cs-off"}[state]
    H(f'<div class="conn"><div class="chead">'
      f'<div class="cicon hero">✨</div>'
      f'<div style="flex:1;"><div class="cname">Anil — a IA da Torre</div>'
      f'<div class="note">azul-anil, como o céu — chat do projeto, visões, atas e radar</div></div>'
      f'<span class="cstat {css}">{esc(label.upper())}</span></div>'
      f'<div class="cdesc">Com o Anil conectado, a Torre responde com IA generativa usando o '
      f'contexto real de cada projeto. Sem ele, tudo continua funcionando com regras locais. '
      f'Motor: <b>Anthropic · {esc(CLAUDE_MODEL)}</b>.</div></div>')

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
            with st.spinner("Chamando o Anil…"):
                try:
                    _client().messages.create(
                        model=CLAUDE_MODEL, max_tokens=10,
                        messages=[{"role": "user", "content": "Responda apenas: ok"}])
                    st.session_state.claude_ok = True
                    st.toast("Anil respondeu — conexão ativa! ✨", icon="✅")
                except Exception as e:
                    _ai_fail(e)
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
      'neste protótipo; a integração de IA do Anil é real.</div>')


# ─────────────────────────────────────────────────────────────────────────────
# Painel da Direção — Torre de Controle
# ─────────────────────────────────────────────────────────────────────────────

def view_painel():
    H('<div style="border-left:4px solid #1B6FE0;padding-left:16px;margin-bottom:14px;">'
      '<div class="kicker">Painel da Direção</div>'
      '<div class="h2">Torre de Controle</div>'
      '<div class="sub">A marca monolítica, em forma de dados — saúde por vertical e '
      'por time, nunca por pessoa.</div></div>')

    render_briefing("painel")
    st.write("")

    projs = st.session_state.projects
    finds = active_findings()
    meta_all = st.session_state.findings_meta
    with_mkt = [p for p in projs if analysts_on(p) >= 1]
    pct_mkt = round(100 * len(with_mkt) / len(projs)) if projs else 0
    all_objs = [o for p in projs for o in p.get("objectives", [])]
    obj_done = sum(1 for o in all_objs if o["status"] == "concluído")
    pct_obj = round(100 * obj_done / len(all_objs)) if all_objs else 0
    all_meets = [(p, m) for p in projs for m in p.get("meetings", [])]
    held = [(p, m) for p, m in all_meets if m["when"] < datetime.now()]
    with_ata = [(p, m) for p, m in held if m.get("ata")]
    cols_f = [f for f in finds if f["type"] == "colisao"]
    addressed = sum(1 for f in finds if meta_all.get(f["id"], {}).get("meeting"))
    pend = sum(1 for n in st.session_state.notifications
               if n["kind"] == "invite" and n["status"] == "pending")

    n_col = len(cols_f)
    col_txt = f"{n_col} colisão" if n_col == 1 else f"{n_col} colisões"
    held_txt = f"{len(held)} realizada" + ("" if len(held) == 1 else "s")
    pend_txt = f"{pend} pendente" + ("" if pend == 1 else "s")
    verts_n = len({p["vertical"] for p in projs})
    H(f'<div class="kpi-grid">'
      f'<div class="kpi-hero">'
      f'<div class="bignum">{pct_mkt}%</div>'
      f'<div style="color:#33415C;font-weight:600;font-size:13.5px;margin-top:6px;">'
      f'dos projetos com marketing a bordo</div>'
      f'<div class="note" style="margin-top:3px;">{len(with_mkt)} de {len(projs)} '
      f'projetos — o KPI que muda o jogo: marca antes da decisão</div></div>'
      f'<div class="stat"><div class="sl">🎫 Projetos ativos</div>'
      f'<div class="sv">{len(projs)}</div>'
      f'<div class="sn">{verts_n} vertica{"l" if verts_n == 1 else "is"}</div></div>'
      f'<div class="stat"><div class="sl">✅ Objetivos concluídos</div>'
      f'<div class="sv">{pct_obj}%</div>'
      f'<div class="sn">{obj_done} de {len(all_objs)} na plataforma</div></div>'
      f'<div class="stat"><div class="sl">📡 Achados do radar</div>'
      f'<div class="sv">{len(finds)}</div>'
      f'<div class="sn">{col_txt} · {addressed} com reunião marcada</div></div>'
      f'<div class="stat"><div class="sl">📹 Reuniões · 🔔 Convites</div>'
      f'<div class="sv">{len(all_meets)} · {pend}</div>'
      f'<div class="sn">{held_txt} · {len(with_ata)} com ata · convites: {pend_txt}'
      f'</div></div></div>')
    st.write("")

    c1, c2 = st.columns([1.15, 1])
    with c1:
        counts = {}
        for p in projs:
            counts[p["vertical"]] = counts.get(p["vertical"], 0) + 1
        rows = sorted(counts.items(), key=lambda x: -x[1])
        mx = max((v for _, v in rows), default=1)
        bars = "".join(
            f'<div class="bar-row" title="{esc(v)}: {n} projeto{"" if n == 1 else "s"}">'
            f'<div class="bar-label">{esc(v)}</div>'
            f'<div class="bar-track"><div class="bar-fill" '
            f'style="width:{max(4, round(n / mx * 100))}%;"></div>'
            f'<span class="bar-val">{n}</span></div></div>'
            for v, n in rows)
        H(f'<div class="panel"><div class="h3" style="margin-bottom:10px;">Projetos por '
          f'vertical</div>{bars}</div>')
    with c2:
        H('<div class="panel"><div class="h3" style="margin-bottom:8px;">Radar agora</div>'
          + ("".join(
              f'<div class="fdetail" style="margin-bottom:7px;">'
              f'{"⚠️" if f["type"] == "colisao" else "🤝"} <b>{esc(trunc(f["title"], 52))}</b>'
              f'<br><span class="note">{esc(" × ".join(f["projects"]))} · severidade '
              f'{esc(f["severity"])}'
              + (" · 🤝 reunião marcada" if meta_all.get(f["id"], {}).get("meeting") else "")
              + '</span></div>'
              for f in finds) if finds else
             '<div class="note">Céu limpo — nenhum achado ativo.</div>')
          + '</div>')
    st.write("")

    H('<div class="h3" style="margin-bottom:8px;">Saúde por projeto</div>')
    sev_rank = {"#B3261E": 0, "#E8A317": 1}
    for p in sorted(projs, key=lambda p: (sev_rank.get(project_severity(p, finds)[0], 2),
                                          p["id"])):
        objs, done, pct = obj_progress(p)
        nm = next_meeting(p)
        color, sev_label = project_severity(p, finds)
        a_n = analysts_on(p)
        mkt_chip = (f'<span class="chip" title="analistas de marketing a bordo">'
                    f'📣 {a_n} analista{"s" if a_n != 1 else ""}</span>' if a_n else
                    '<span class="chip" style="background:#FFF3CE;color:#6B5400;" '
                    'title="nenhum analista de marketing a bordo">📣 sem marketing</span>')
        meet_txt = (f"📹 {day_label(nm['when'])} {nm['when'].strftime('%H:%M')}"
                    if nm else "📹 sem reunião marcada")
        H(f'<div class="prow">'
          f'<span class="sevdot" style="background:{color};" title="{esc(sev_label)}"></span>'
          f'<div style="flex:1;"><div class="pname">✈ {esc(p["id"])} · {esc(p["title"])} '
          f'<span class="badge">{esc(p["vertical"])}</span></div>'
          f'<div class="pmeta" style="margin-top:4px;">👥 {len(p["collaborators"])} '
          f'{mkt_chip} · <span class="mini-pbar"><span class="pfill" '
          f'style="width:{pct}%;display:block;"></span></span> {pct}% · {esc(meet_txt)}'
          f'</div></div></div>')

    H('<div class="note" style="margin-top:10px;">🔒 Princípio inegociável: métricas de '
      'saúde por vertical/time — nunca desempenho individual. Uma torre não ranqueia '
      'pilotos; ela evita colisões e sequencia decolagens.</div>')


# ─────────────────────────────────────────────────────────────────────────────
# Radar da Torre — page
# ─────────────────────────────────────────────────────────────────────────────

def _finding_card(f, meta):
    is_col = f["type"] == "colisao"
    css = "col" if is_col else "syn"
    color = "#B3261E" if is_col else "#1E7A46"
    icon = "⚠️ COLISÃO" if is_col else "🤝 SINERGIA"
    chips = ""
    for pid in f["projects"]:
        p = get_project(pid)
        if p:
            chips += (f'<span class="chip" style="background:rgba(255,255,255,.85);">'
                      f'✈ {esc(pid)} · {esc(trunc(p["title"], 26))} · '
                      f'<b>{esc(p["vertical"])}</b></span> ')
    quotes = "".join(f'<div class="fquote"><b>{esc(pid)}</b> — {esc(q)}</div>'
                     for pid, q in f["evidence"])
    ai = meta.get("claude")
    ai_html = ""
    if ai:
        ai_html = (f'<div class="fclaude"><b>✨ Análise da Torre (Anil)</b><br>'
                   f'{esc(ai["analise"])}<br>'
                   f'<b>Impacto:</b> {esc(ai["impacto"])}<br>'
                   f'<b>Recomendação:</b> {esc(ai["recomendacao"])}</div>')
    meet_note = (f'<div class="freco">🤝 Reunião conjunta criada: {esc(meta["meeting"])} ✓</div>'
                 if meta.get("meeting") else "")
    H(f'<div class="finding {css}">'
      f'<div class="fhead" style="color:{color};">{icon} · SEVERIDADE '
      f'{esc(f["severity"].upper())} · detectada pela Torre</div>'
      f'<div class="ftitle">{esc(f["title"])}</div>'
      f'<div style="margin:2px 0 8px 0;">{chips}</div>'
      f'<div class="fdetail">{esc(f["detail"])}</div>'
      f'{quotes}'
      f'<div class="freco">✅ Recomendação: {esc(f["recommendation"])}</div>'
      f'{meet_note}{ai_html}</div>')


def view_radar():
    findings = compute_findings()
    meta_all = st.session_state.findings_meta

    # Deferred Anil analysis: the button only marks the finding and reruns —
    # blocking mid-layout would leave the previous run's buttons visible
    # below the spinner, looking like a duplicated menu.
    pending = st.session_state.pop("_anil_finding", None)
    if pending and get_api_key():
        f = next((x for x in findings if x["id"] == pending), None)
        if f:
            with st.spinner("Anil está lendo os dois lados…"):
                try:
                    meta_all.setdefault(f["id"], {})["claude"] = claude_finding(f)
                    st.session_state.claude_ok = True
                    save_data()
                except Exception as e:
                    _ai_fail(e)
                    st.toast("Não consegui falar com o Anil agora.", icon="⚠️")

    H('<div style="border-left:4px solid #1B6FE0;padding-left:16px;margin-bottom:14px;">'
      '<div class="kicker">Radar da Torre</div>'
      '<div class="h2">O que acontece entre os projetos</div>'
      '<div class="sub">A Torre compara todos os projetos de todas as verticais — e '
      'aponta o que nenhum time consegue ver sozinho.</div></div>')
    active = [f for f in findings if not meta_all.get(f["id"], {}).get("dismissed")]
    dismissed = [f for f in findings if meta_all.get(f["id"], {}).get("dismissed")]
    n_proj = len(st.session_state.projects)
    n_pairs = n_proj * (n_proj - 1) // 2
    st.caption(f"📡 {n_proj} projetos · {n_pairs} pares comparados · "
               f"{len(active)} achado{'s' if len(active) != 1 else ''} ativo"
               f"{'s' if len(active) != 1 else ''}")
    st.write("")

    if not active:
        H('<div class="empty"><div class="big">📡</div>Céu limpo — nenhuma colisão ou '
          'sinergia ativa entre os projetos.</div>')

    for f in active:
        meta = meta_all.setdefault(f["id"], {})
        _finding_card(f, meta)
        b1, b2, b3, b4 = st.columns([1.6, 1.6, 1.4, 0.9])
        if not meta.get("meeting"):
            if b1.button("🤝 Criar reunião conjunta", key=f"jm_{f['id']}",
                         type="primary", use_container_width=True,
                         help="Convoca os líderes envolvidos + você, amanhã às 10:00"):
                create_joint_meeting(f)
                save_data()
                st.toast("Reunião conjunta marcada — líderes notificados. 🤝", icon="📅")
                st.rerun()
        if role_of(CURRENT_USER) == "analista":
            missing = [pid for pid in f["projects"]
                       if CURRENT_USER not in (get_project(pid) or {}).get("collaborators", [])]
            if missing and b2.button("✋ Entrar nos projetos", key=f"selfj_{f['id']}",
                                     use_container_width=True,
                                     help="Marketing não espera convite para achados da Torre"):
                for pid in missing:
                    get_project(pid)["collaborators"].append(CURRENT_USER)
                save_data()
                st.toast(f"Você embarcou em {', '.join(missing)}. ✋", icon="🎯")
                st.rerun()
        else:
            with b2.popover("🔔 Convidar analista", use_container_width=True):
                pick = st.selectbox("Quem embarca nos projetos?",
                                    ["Marina Costa", "Rafael Lima", "Juliana Prado"],
                                    key=f"pickan_{f['id']}")
                if st.button("Enviar convites", key=f"pickok_{f['id']}", type="primary",
                             use_container_width=True):
                    sent = 0
                    for pid in f["projects"]:
                        p = get_project(pid)
                        if (p and pick not in p["collaborators"]
                                and not any(n["to"] == pick
                                            for n in pending_invites_for(pid))):
                            notif_add(pick, "invite", project=pid, frm=CURRENT_USER)
                            sent += 1
                    save_data()
                    st.toast(f"{sent} convite(s) enviado(s) a {pick}. 🔔", icon="✈️")
                    st.rerun()
        if get_api_key() and not meta.get("claude"):
            if b3.button("✨ Analisar com Anil", key=f"fai_{f['id']}",
                         use_container_width=True):
                st.session_state["_anil_finding"] = f["id"]
                st.rerun()
        if b4.button("✕ Dispensar", key=f"fdis_{f['id']}", use_container_width=True):
            meta["dismissed"] = True
            save_data()
            st.toast("Achado dispensado — fica no histórico.", icon="🗂")
            st.rerun()
        st.write("")

    if dismissed:
        with st.expander(f"🗂  Dispensados ({len(dismissed)})"):
            for f in dismissed:
                c1, c2 = st.columns([5, 1])
                c1.caption(f"{'⚠️' if f['type'] == 'colisao' else '🤝'} {f['title']} — "
                           f"{' × '.join(f['projects'])}")
                if c2.button("Reativar", key=f"react_{f['id']}"):
                    meta_all[f["id"]]["dismissed"] = False
                    save_data()
                    st.rerun()

    H('<div class="note" style="margin-top:10px;">🛰 Detecção local e determinística '
      'sobre o conteúdo real dos projetos; a análise ✨ usa o Anil quando conectado. '
      'Visível para analistas de marketing e direção.</div>')


# ─────────────────────────────────────────────────────────────────────────────
# Notificações — invites (GitHub-style) + infos
# ─────────────────────────────────────────────────────────────────────────────

def view_notifications():
    H('<div style="border-left:4px solid #1B6FE0;padding-left:16px;margin-bottom:14px;">'
      '<div class="kicker">Caixa de entrada</div>'
      '<div class="h2">Notificações</div>'
      '<div class="sub">Convites para projetos e novidades — quem convida espera; '
      'quem é convidado decide.</div></div>')

    mine = sorted([n for n in st.session_state.notifications if n["to"] == CURRENT_USER],
                  key=lambda n: n["ts"], reverse=True)
    invites = [n for n in mine if n["kind"] == "invite" and n["status"] == "pending"]
    infos = [n for n in mine if n["kind"] == "info" and n["status"] == "unread"]
    history = [n for n in mine if n not in invites and n not in infos][:8]

    if not mine:
        H('<div class="empty"><div class="big">🔔</div>Nada por aqui.<br>'
          'Convites para projetos e novidades vão aparecer nesta caixa.</div>')
        return

    if invites:
        H('<div class="h3" style="margin-bottom:8px;">Convites aguardando você</div>')
    for n in invites:
        p = get_project(n["project"])
        title = p["title"] if p else n["project"]
        desc = trunc(p["desc"], 110) if p else ""
        H(f'<div class="conn"><div class="chead">'
          f'{avatar(n["from"], 40, 14)}'
          f'<div style="flex:1;"><div class="cname">✈ {esc(n["project"])} · {esc(title)}</div>'
          f'<div class="note">{esc(n["from"])} convidou você · '
          f'{day_label(n["ts"]).lower()} às {n["ts"].strftime("%H:%M")}</div></div>'
          f'<span class="cstat cs-ready">CONVITE</span></div>'
          f'<div class="cdesc">{esc(desc)}</div></div>')
        b1, b2, _ = st.columns([1.2, 1.2, 3.6])
        if b1.button("Aceitar e embarcar ✈️", key=f"acc_{n['id']}", type="primary",
                     use_container_width=True):
            if p and CURRENT_USER not in p["collaborators"]:
                p["collaborators"].append(CURRENT_USER)
            n["status"] = "accepted"
            notif_add(n["from"], "info", project=n["project"], frm=CURRENT_USER,
                      text=f"{CURRENT_USER} aceitou seu convite para o {n['project']}. ✈️")
            save_data()
            st.toast(f"Bem-vindo(a) a bordo do {n['project']}! 🛫", icon="✈️")
            if p:
                st.session_state.view = p["id"]
            st.rerun()
        if b2.button("Recusar", key=f"dec_{n['id']}", use_container_width=True):
            n["status"] = "declined"
            notif_add(n["from"], "info", project=n["project"], frm=CURRENT_USER,
                      text=f"{CURRENT_USER} recusou o convite para o {n['project']}.")
            save_data()
            st.toast("Convite recusado.", icon="↩️")
            st.rerun()
        st.write("")

    if infos:
        H('<div class="h3" style="margin:6px 0 8px 0;">Novidades</div>')
    for n in infos:
        H(f'<div class="prow">{avatar(n["from"] or "Torre", 34, 12)}'
          f'<div style="flex:1;"><div class="pname">{esc(n["text"])}</div>'
          f'<div class="pmeta">{day_label(n["ts"]).lower()} às '
          f'{n["ts"].strftime("%H:%M")}</div></div></div>')
        n["status"] = "read"  # seen once rendered

    if history:
        st.write("")
        with st.expander(f"🗂  Histórico ({len(history)})"):
            for n in history:
                label = {"accepted": "✅ aceito", "declined": "↩️ recusado",
                         "revoked": "🚫 cancelado", "read": "· lido"}.get(n["status"], "")
                text = (n["text"] if n["kind"] == "info"
                        else f"Convite de {n['from']} para o {n['project']}")
                H(f'<div class="note" style="padding:4px 2px;">{esc(text)} — '
                  f'{day_label(n["ts"]).lower()} {label}</div>')


# ─────────────────────────────────────────────────────────────────────────────
# Login — character select
# ─────────────────────────────────────────────────────────────────────────────

def view_login():
    H('<div class="hero" style="text-align:center;padding:40px 30px 34px 30px;">'
      '<div class="plane">✈</div>'
      f'<div style="display:inline-flex;background:#fff;border-radius:16px;'
      f'padding:10px;margin-bottom:14px;box-shadow:0 8px 24px rgba(7,36,82,.22);">'
      f'{brand_mark(76, radius=8)}</div>'
      '<div class="kicker">Torre de Controle Azul</div>'
      '<h1 style="font-size:34px;">Quem está embarcando hoje?</h1>'
      '<p style="margin:0 auto;">Escolha seu assento. Líderes e direção criam projetos, a '
      'direção enxerga o céu inteiro — e todo mundo embarca por convite. 🔔</p></div>')
    for icon, group, members in LOGIN_ROSTER:
        H(f'<div class="role-kick"><span>{icon}&nbsp; {esc(group)}</span>'
          f'<span class="rline"></span></div>')
        cols = st.columns(3)
        for i, name in enumerate(members):
            info = PEOPLE[name]
            with cols[i % 3]:
                H(f'<div class="persona"><div>{avatar(name, 54, 19)}</div>'
                  f'<div class="pn">{esc(name)}</div>'
                  f'<div class="pt">{esc(info["title"])} · {esc(info["area"])}</div></div>')
                if st.button("Entrar ✈️", key=f"login_{name}", use_container_width=True):
                    st.session_state.user = name
                    st.session_state.view = landing_for(name)
                    st.toast(f"Bem-vindo(a) a bordo, {name.split()[0]}! 🛫", icon="✈️")
                    st.rerun()
        st.write("")
    H('<div class="note" style="text-align:center;margin-top:8px;">Protótipo: a seleção de '
      'personagem simula o login corporativo (SSO entra no roadmap).</div>')


# ─────────────────────────────────────────────────────────────────────────────
# App shell
# ─────────────────────────────────────────────────────────────────────────────

st.set_page_config(page_title="Torre de Controle Azul", page_icon="🛫",
                   layout="wide", initial_sidebar_state="collapsed")
H(CSS)

if "projects" not in st.session_state:
    if not load_data():          # restore from torre_data.json when it exists
        seed_state()
        save_data()
st.session_state.setdefault("view", "home")


def scroll_top_on_nav():
    """Streamlit keeps scroll position across reruns; jump to the top
    whenever the user lands on a different page (not on in-page actions)."""
    key = f"{st.session_state.get('user')}|{st.session_state.get('view')}"
    if st.session_state.get("_scroll_key") != key:
        st.session_state["_scroll_key"] = key
        # Streamlit restores the previous scroll position after the rerun,
        # so fire twice (after its restore) and make the markup unique per
        # navigation so the component always remounts and re-executes.
        components.html(
            f"<!-- {html.escape(key)} --><script>"
            "const s = () => {const m = window.parent.document.querySelector("
            "'section[data-testid=\"stMain\"]');"
            "if (m) m.scrollTo({top: 0, behavior: 'instant'});};"
            "setTimeout(s, 80); setTimeout(s, 380);</script>", height=0)


scroll_top_on_nav()
sync_from_disk()   # pick up what other sessions saved (multi-user realtime)

if not st.session_state.get("user"):
    view_login()
    st.stop()
CURRENT_USER = st.session_state.user

topbar()

view = st.session_state.view
n1, nr, np_, n2, nb, _sp, n3, n4 = st.columns(
    [0.85, 0.85, 0.85, 1.0, 0.95, 0.35, 1.1, 0.45])
if n1.button("🎫 Projetos", use_container_width=True,
             type="primary" if view == "home" else "secondary"):
    st.session_state.view = "home"
    st.rerun()
if can_see_radar(CURRENT_USER):
    n_find = len(active_findings())
    if nr.button(f"📡 Radar{f' · {n_find}' if n_find else ''}",
                 use_container_width=True,
                 type="primary" if view == "radar" else "secondary"):
        st.session_state.view = "radar"
        st.rerun()
if sees_all_projects(CURRENT_USER):
    if np_.button("🏗 Painel", use_container_width=True,
                  type="primary" if view == "painel" else "secondary"):
        st.session_state.view = "painel"
        st.rerun()
ia_on = " ✓" if get_api_key() else ""
if n2.button(f"✨ IA da Torre{ia_on}", use_container_width=True,
             type="primary" if view == "connectors" else "secondary"):
    st.session_state.view = "connectors"
    st.rerun()
badge = notif_badge(CURRENT_USER)
if nb.button(f"🔔 Notificações{f' · {badge}' if badge else ''}",
             use_container_width=True,
             type="primary" if view == "notifications" or badge else "secondary"):
    st.session_state.view = "notifications"
    st.rerun()
if n3.button("👤 Trocar usuário", use_container_width=True):
    st.session_state.user = None
    st.rerun()
with n4.popover("🧪", use_container_width=True):
    st.caption("Ferramentas de desenvolvimento — somem na versão final.")
    st.caption(f"Dados persistidos em `{os.path.basename(DATA_FILE)}`.")
    if st.session_state.get("last_ai_error"):
        st.caption(f"⚠️ Último erro de IA: `{st.session_state.last_ai_error}`")
    if st.button("↺ Restaurar demo original", type="primary", use_container_width=True):
        seed_state()
        save_data()
        st.toast("Projetos e conexões restaurados ao estado original da demo. ↺",
                 icon="🧪")
        st.rerun()
st.write("")

if view == "home":
    view_home()
elif view == "connectors":
    view_connectors()
elif view == "notifications":
    view_notifications()
elif view == "radar":
    if can_see_radar(CURRENT_USER):
        view_radar()
    else:
        st.session_state.view = "home"
        st.rerun()
elif view == "painel":
    if sees_all_projects(CURRENT_USER):
        view_painel()
    else:
        st.session_state.view = "home"
        st.rerun()
else:
    proj = get_project(view)
    if proj is None or not can_see_project(proj, CURRENT_USER):
        if proj is not None:
            st.toast("Você ainda não está neste projeto — peça um convite. 🔒",
                     icon="🔒")
        st.session_state.view = "home"
        st.rerun()
    view_project(proj)

# só grava se ESTA run mudou o estado — uma run read-only (navegação) não pode
# sobrescrever mensagens/mutações que outra sessão gravou no meio do caminho
if state_changed():
    save_data()
