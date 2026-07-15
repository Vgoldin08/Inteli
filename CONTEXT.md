# CONTEXT.md — Torre de Controle Azul (handoff for AI agents)

> **Rebrand (2026-07-15):** product renamed "Torre de Controle da Marca" → **"Torre de
> Controle Azul"**, and ALL user-facing AI mentions renamed from "Claude" to **"Anil"**
> (PT for indigo — "céu de anil"). Code identifiers intentionally KEPT as `claude_*` /
> `CLAUDE_MODEL` / `st.session_state.claude_ok` etc. — only UI strings changed. The IA da
> Torre page keeps one honest tech line: "Motor: Anthropic · claude-sonnet-5". Page bg is
> now #F3F8FF (notch punches in `.card-foot::before/::after` must match it), plus a
> responsive block at the CSS tail (tab-list scrolls horizontally; hero/plane/brand-sub
> adapt at 980px/640px).

> Read this before touching anything. It is the single source of truth for what this
> project is, what exists, what is real vs. simulated, and the rules that must survive
> any edit. Last updated: 2026-07-14.

## 1. What this is

Academic prototype (Inteli student project) for a business case with **Azul** (Brazilian
airline). It will be **presented to Azul on Friday, 2026-07-17**, in a competition where
**the best interface wins** — visual polish and demo smoothness are first-class requirements.

**Product in one sentence:** an internal platform where every company project is born and
lives in one place — like a Drive folder and a Slack server merged — with an AI layer
("a Torre" / the Tower) that knows everything happening inside each project.

**Case background (why it matters):** Azul is a strong monolithic brand fragmenting into
semi-independent business units ("verticais": Azul Viagens, Azul Logística, Azul Fidelidade,
Malha & Rotas, Experiência do Cliente, TI & Digital). Marketing only receives projects at the
end, acting as executor; verticals don't talk to each other (real example from Azul: Viagens
and Logística both negotiating with the same hotel group independently). The Tower metaphor:
Azul has a control tower for flights; this is the control tower for the brand.

## 2. Build strategy (important)

A full v1 was built first (radar with AI triage tiers ⚪🔵🟡🟠🔴, cross-vertical
collision/synergy detection, meeting proposals, transcript capture, follow-through
escalation, staffing, executive dashboard). The user then **restarted step-by-step**,
keeping v1 as reference: **`archive/app_v1_full.py`** — reuse code from there when
re-adding those modules.

Steps completed so far (all in `app.py`, single file, Streamlit):
1. Projects + collaborators + files + channel chat (Drive × Slack workspace)
2. Torre layer per project: AI overview, project chatbot, Cowork-style objectives
   checklist, Google-Meet-style meetings
3. Real Claude API integration + per-project connectors

Next steps: see **ROADMAP.md** — 5 stages, ALL before Friday: 1 radar entre projetos ·
2 painel da direção + role landings · 3 IA ao vivo afinada · 4 polimento total ·
5 pacote de demo + freeze. Login/permissions/invites/persistence are DONE.

## 3. Current app structure (`app.py`, ~1,700 lines)

- **Login = character select** (`view_login()`): 9 personas in 4 groups (`LOGIN_ROSTER`):
  3 devs (Lucas Ferreira, Bianca Melo, Caio Nogueira), 1 team lead (Fernanda Rocha),
  3 marketing analysts (Marina Costa, Rafael Lima, Juliana Prado), direction (Camila
  Duarte — Diretora de Marketing; Sandra Oliveira — Gestora Executiva). The choice sets
  `st.session_state.user` → module global `CURRENT_USER` (assigned in the shell each run).
  "👤 Trocar usuário" in the nav returns to the login screen. Full directory in `PEOPLE`.
- **Permissions** (`role_of()` derives dev/analista/lead/direcao from the title):
  devs and analysts CANNOT create projects (friendly note instead of the form); only
  lead + direção create. Everyone sees ONLY projects where they are a collaborator
  (`can_see_project`), except **direção, who sees all** ("visão de direção" tag).
  Direct project routes are guarded in the shell (bounce home + 🔒 toast).
- **Invites & notifications (GitHub-style):** adding someone (project creation picks or
  Pessoas tab) creates a PENDING INVITE, not a membership. The invitee sees it on the
  "🔔 Notificações" nav page (badge counts pending invites + unread infos) and accepts
  ("Aceitar e embarcar" → joins + lands in the project; inviter gets an info notification)
  or declines. Pessoas tab shows dashed "CONVITE PENDENTE" rows with revoke (✕).
  External guests (free-text) join directly — they can't log in. Notification records:
  `{id "N-###", to, kind invite|info, project, from, text, ts, status
  pending|accepted|declined|revoked|unread|read}` in `st.session_state.notifications`
  (persisted). Seed: Rafael Lima starts with a pending invite to AZ-001 — the demo path.
- **Views** (`st.session_state.view`): `"home"`, `"connectors"` (page "✨ IA da Torre"),
  `"notifications"`, `"radar"`, `"painel"`, or a project id (workspace).
- **🏗 Painel da Direção (stage 2 — DONE):** direção-only dashboard (`view_painel`), and
  **role landings** (`landing_for`): direção → painel, analista → radar, others → home.
  Contents: platform **briefing "request AI"** (`render_briefing` — button "✨ Pedir
  briefing à Torre"; `claude_briefing()` over `platform_context()` with deterministic
  `local_briefing()` fallback; cached in `ss.briefing`, persisted; shown on painel AND
  on home for direção), KPI hero **% de projetos com marketing a bordo**, stat tiles,
  projetos-por-vertical bar chart, "Radar agora" panel, and **Saúde por projeto** rows.
  **Direção lens on home cards + saúde rows:** 📣 analyst count (`analysts_on`) and a
  severity dot (`project_severity`): 🔴 active collision, 🟡 synergy, 🟢 clean — with
  tooltip labels; amber "📣 sem marketing" chip when zero analysts. Visible only to
  direção.
- **📡 Radar da Torre (stage 1 — DONE):** cross-project intelligence page, visible only
  to analistas + direção (`can_see_radar`). `compute_findings()` runs deterministically
  every render: **collisions** = same external entity (first-two-words normalized,
  `_proj_entities`) in projects of different verticals, with evidence quotes pulled from
  each project's real messages; **synergies** = theme cluster (`LOYALTY_THEME`, ≥2 token
  matches per project, ≥2 verticals) grouped into ONE multi-project card. Actions per
  finding: 🤝 criar reunião conjunta (meeting in first project + 🔔 info to leads),
  ✋ self-join for analysts / 🔔 invite-analyst popover for direção, ✨ Claude deep-dive
  (`claude_finding`, cached in meta), ✕ dispensar (+reactivate). State in
  `ss.findings_meta` {fid: {dismissed, meeting, claude}} — persisted. Affected projects
  show a compact alert strip at the top of their ✨ Torre tab (role-aware hint).
  Seeds: 6 projects across 4 verticals — AZ-001/002 Viagens (Fernanda), AZ-003 Hub
  Logística (Carlos, cites Mar Azul → **collision with AZ-001**), AZ-004 Fidelidade B2B
  Logística, AZ-005 Cartão Co-branded Fidelidade (Beatriz), AZ-006 Remarcação App
  Experiência (Renata + devs) → **synergy cluster AZ-002×AZ-004×AZ-005**; varied
  connectors (jira/gdrive/github/figma) and members per persona.
- **Persistence:** projects (with chats, files-metadata, objectives, meetings, torre_chat,
  connectors, ai_overview/atas) are saved to **`torre_data.json`** next to app.py —
  `save_data()` runs at the end of every script run; `load_data()` restores at boot
  (fallback: reseed). Datetimes round-trip via `{"__dt__": iso}`. Login and API keys are
  intentionally session-only. The 🧪 popover in the nav (dev-stage only) has
  "↺ Restaurar demo original" → reseeds memory AND the file.
- **Project workspace tabs** (all render per rerun — never put API calls outside buttons):
  | Tab | Contents |
  |---|---|
  | ✨ Torre | AI overview (hero + 4 stat tiles + observations) and project chatbot with quick-question chips. Every Torre reply is tagged "✨ Claude" or "regras locais" |
  | 💬 Conversas | Slack-like channels (#geral, #decisões…), date separators, composer form, "+ canal" popover |
  | ✅ Objetivos | Cowork checklist: click circle cycles ○ pendente → ◐ em andamento → ✓ concluído; owner chips; progress bar; add/delete |
  | 📹 Reuniões | Meet-style scheduler (fake `meet.google.com/xxx-xxxx-xxx` links), attendee multiselect, "Torre na chamada para resumir (em breve)" toggle; past meetings get AI-generated **ata** with "Levar passos para o checklist" |
  | 📁 Arquivos | Upload (name/size only — content NOT stored), typed icons, uploader + date |
  | 👥 Pessoas | Collaborator rows, CRIADOR(A) tag, add from directory or external guest |
  | 🔌 Conexões | **Per-project** connectors (see §5) |

## 4. The AI (real, with a fallback that never breaks)

- Model: `claude-sonnet-5` (override via env `TORRE_MODEL`). SDK: `anthropic` (installed in `.venv`).
- Key resolution order (`get_api_key()`): session paste (IA da Torre page) →
  `st.secrets["ANTHROPIC_API_KEY"]` (`.streamlit/secrets.toml`, gitignored; see
  `secrets.toml.example`) → env `ANTHROPIC_API_KEY`.
- Live functions (all `timeout=30`, `max_retries=1`; JSON ones use
  `output_config={"format": {"type": "json_schema", …}}` and schemas MUST carry
  `"additionalProperties": False` — the API 400s without it):
  - `claude_chat(p, q)` — chatbot; system `TORRE_SYSTEM` + `build_context(p)`; max_tokens 900.
  - `claude_overview(p)` — `{resumo, observacoes[3], proximo_passo}`, cached in
    `p["ai_overview"]`; max_tokens 1600.
  - `claude_ata(p, meeting)` — `{resumo, decisoes[], proximos_passos[{titulo,dono}]}`;
    max_tokens 1600. NOTE: no real transcript exists — generated from project context,
    UI labels it "demonstração (sem transcrição real nesta etapa)".
  - `claude_finding(f)` — radar deep-dive `{analise, impacto, recomendacao}`; max_tokens 1400.
  - `claude_briefing()` — direção briefing over `platform_context()`; max_tokens 2500.
  - **Brand knowledge base (2026-07-15):** `identidade_azul.json` at the repo root
    (deployed with the app — do NOT gitignore) holds the company's mission, history,
    values, core businesses, out-of-scope examples and diagnosis directive.
    `brand_context()` injects it into `build_context()` (chat/overview/ata),
    `platform_context()` (briefing) and `claude_finding()` — prepended BEFORE the char
    cap so it never gets truncated. `OVERVIEW_SCHEMA` gained a required nullable
    `alerta_estrategico` field: overview + briefing prompts fill it when a project
    conflicts with the identity (e.g. a well-run corn-harvest program at an airline →
    red flag). UI: red "🚩 ALERTA DE ESTRATÉGIA" strip in the Torre tab and in
    `render_briefing`; `project_severity()` returns red "fora da estratégia (Anil)"
    when the cached overview carries the alert (drives direção dots + painel sort).
    Live-verified: corn project flagged twice consistently; legit project (AZ-002)
    produced `null` — no false positive. Local fallback engine does NOT do strategy
    fit (AI-tier feature by design).
    ⚠️ max_tokens were RAISED after a real bug: at 1000 the briefing JSON hit the cap and
    truncated mid-string → `JSONDecodeError` → silent fallback. Don't lower them.
- **Every call falls back silently** to the deterministic engine on ANY failure:
  `torre_answer()` (intent rules + content search), `project_digest()`, `torre_insights()`,
  `fallback_ata()`, `local_briefing()`. `st.session_state.claude_ok` tracks last-call health;
  `claude_status()` → off/ready/on/warn drives status chips. On failure `_ai_fail(e)` also
  records `st.session_state.last_ai_error` — shown inside the 🧪 dev popover for debugging.
- ✅ **Live path verified end-to-end on 2026-07-15** with the user's key in
  `.streamlit/secrets.toml`, on `claude-sonnet-5`: test-connection, chat, overview, ata,
  radar deep-dive and briefing all returned live content (tagged "por Claude"). Do not
  remove the fallback paths under any circumstance — the Friday demo depends on them.

## 5. Connectors (user's mental model — respect it)

- **Tools connect PER PROJECT** (user decision): teams that want to keep using Slack
  connect *their* workspace to *their* project. `p["connectors"]` holds
  slack/gcal/gdrive/sharepoint/jira/github/figma, all **simulated** (fake OAuth popover).
- Connected state reflects inside the project: Conversas caption ("canais espelhados no
  Slack …"), Arquivos caption (Drive folder), meeting-created toast ("pelo Google
  Agenda ✓"), Torre chatbot answers "o que está conectado?", home cards show 🔌 count.
- **Claude is the only platform-level connection**, on the global page "✨ IA da Torre"
  (route `"connectors"`), which also shows a per-project connections overview.
- Seeds: AZ-001 has Slack + Drive connected; AZ-002 has none (contrast for demo).

## 6. Design system (Azul-inspired — do not deviate)

- Palette: navy `#0B2A5B`, blue `#1B6FE0`, sky `#4EA3FF`, cloud `#F2F7FE`/`#EEF3FB`,
  border `#E3ECF8`, body `#47546B`, muted `#6A7A93`; **amber `#B4690E` reserved for
  deadlines/urgency only**; semantic red `#B3261E` / green `#1E7A46` always with icon+label.
- Type: Space Grotesk (headings, negative letter-spacing) + Inter (body), via Google Fonts.
- Signature elements (Azul-airline pass, 2026-07-15): hero gradient
  `linear-gradient(118deg,#072452,#0A5BC4 52%,#009FE0 88%,#35C7F0)` (azure sky) with faint
  ✈ watermark + dashed "flight path" overlay (`.hero::after`); boarding-pass cards
  (flight-code strip `✈ AZ-001`, vertical badge, dashed tear line with **punched notches**
  `.card-foot::before/::after`, CSS barcode); login roster dividers are dashed flight paths
  ending in ✈ (`.role-kick .rline`); initials avatars (brand-blue hues); pill chips;
  hover-lift cards; primary buttons `linear-gradient(135deg,#0A5FC7,#0E86D8)`; nav/channel
  pills built by restyling `st.radio`; file uploader localized to PT via CSS pseudo-elements
  (native component is English-only).
- Copy: **UI 100% PT-BR, warm aviation vocabulary** ("embarcar projeto 🛫", "a bordo",
  "pousar", "a Torre"); **code + comments in English**.
- All Streamlit chrome hidden; custom HTML via `H()` helper; **always escape user text
  with `esc()`**; never leave leading indentation in HTML strings (markdown code-block trap).

## 7. Non-negotiable product principles (from the original spec)

1. AI proposes; humans confirm. Every AI capability has a manual path (AI is accelerator,
   never gatekeeper).
2. Reliability layer (tracking/reminders in v1) is deterministic rules, NOT AI.
3. Metrics measure process health per team/vertical — never individuals, no leaderboards.
4. Transparent AI: label what is AI-generated vs local rules; preserve originals when
   humans edit.
5. Prototype honesty: session-only persistence, simulated integrations, name-only file
   ingestion — all labeled in-app, never claimed as built. All demo data fictional
   (Mar Azul Hotéis, Banco Horizonte, all people). Azul-INSPIRED identity only — no real
   logo/trademarks.

## 8. Data model (session-state, resets on reload)

```python
project = {id "AZ-001", title, vertical, desc, created_by, created_at,
  collaborators[names], channels {name: [{author,text,ts}]},
  files [{name,size,by,ts}], objectives [{id,title,owner,status}],
  meetings [{id,title,when,attendees,link,ai,created_by, ata?}],
  torre_chat [{who:"user"/"torre",author?,text,ts,via?}],
  ai_overview {resumo,observacoes,proximo_passo,via,ts}?,
  connectors {cid: {connected,detail}}}
```

## 9. Running & repo

- Run: `.venv/bin/python -m streamlit run app.py` (port 8501), or `Iniciar.command` (macOS)
  / `Iniciar-Windows.bat` (auto-creates venv). Claude Code launch config: name `"torre"`
  in `.claude/launch.json` (it also contains an unrelated `geometry-dash` entry — a side
  experiment; ignore it for Torre work).
- Theme in `.streamlit/config.toml`. Deps: `requirements.txt` (streamlit, pandas, anthropic).
- Version control: git **re-initialized 2026-07-15 for deployment** (it had been
  intentionally removed on 2026-07-14). `.gitignore` excludes `.venv/`, `__pycache__/`,
  `.streamlit/secrets.toml` (NEVER commit keys), `torre_data.json`, `FullyFunc/` and
  `.claude/settings.local.json`. Deploy target: **Render** web service (start command
  `streamlit run app.py --server.port $PORT --server.address 0.0.0.0`, key via
  `ANTHROPIC_API_KEY` env var, Python pinned by `.python-version` = 3.12) with a custom
  domain — full walkthrough in `DEPLOY.md`. Vercel was ruled out (no long-running
  Python/WebSocket processes). Server filesystem is ephemeral → torre_data.json reseeds
  on each deploy/restart (desired for the demo).

## 10. Gotchas for agents editing this code

- Streamlit reruns the whole script per interaction: `st.tabs` renders ALL tabs — never
  trigger AI calls on render, only behind buttons/forms.
- Text inputs commit on blur/Enter only — **wrap input+button flows in `st.form`**
  (established pattern everywhere; keep it).
- Widget keys must be unique and stable — prefix with project id (`f"x_{p['id']}_{item_id}"`).
- IDs: meetings use max-based numbering (`M-03`), objectives max-based ints — don't switch
  to len()-based (delete/recreate collides).
- Data now persists on disk (`torre_data.json`) — a page reload keeps projects but asks
  for login again (identity is per-session). Never store secrets inside project data:
  the whole file is plain JSON. To reset state, use the 🧪 dev popover, or delete the file.
- The seeded demo story: AZ-001 "Pacotes Nordeste Verão 2027" contains the Mar Azul
  double-negotiation narrative in its messages (Carlos warns Logística is also negotiating
  with the same hotel group). Future radar work should build on this exact scenario —
  it mirrors the example Azul gave in the case. Keep it intact.
- `seed_state()` (🧪 restore) also clears `ss.briefing` and `ss.last_ai_error` — a stale
  direção briefing referencing deleted projects survived restores until 2026-07-15; keep
  any new cross-project cached AI output on that reset list.
- Text truncation: use the `trunc(s, n)` helper (word-boundary + ellipsis) — never bare
  `s[:n]` on user-visible strings.
- `FullyFunc/` is a frozen full-app backup taken 2026-07-15 (pre-theming polish), at the
  user's request ("save the current files as copies"). Don't edit it; don't "sync" it.
- Painel "Saúde por projeto" sorts red → yellow → green (severity first), then by id.
