# ROADMAP — 5 etapas até sexta (2026-07-17)

> Everything here ships BEFORE the presentation. Aftermath comes later.
> Start each stage in a fresh agent session with: *"Read CONTEXT.md and ROADMAP.md,
> execute stage N."* Update CONTEXT.md at the end of every stage.

## Etapa 1 — 📡 Radar da Torre (inteligência entre projetos) · qua manhã

What's missing product-wise: the Torre only sees INSIDE one project; Azul's pain is
between verticais. Reference code in `archive/app_v1_full.py`.

- Seed a **Logística project** (Carlos Menezes — "Hub de Distribuição Nordeste", citing
  Mar Azul Hotéis & Resorts) + one **Fidelidade project** (Beatriz) for volume, with
  channels/objectives so direção's view looks alive.
- New **📡 Radar** page (analistas + direção only): finding cards — **⚠️ Colisão**
  (Mar Azul: duas mesas, mesma contraparte, com evidência citando mensagens de cada
  projeto) e **🤝 Sinergia** — severidade + recomendação. Claude when connected,
  deterministic entity/keyword fallback ported from v1 (`heuristic_pair_check`).
- Finding actions: **criar reunião conjunta** (1 clique, leads dos dois projetos +
  marketing) e **convidar marketing** (reusa o sistema de 🔔 convites).
- Strip "⚠️ alertas entre projetos" inside the affected projects' ✨ Torre tab.
- Done when: Camila vê a colisão no Radar; 1 clique cria reunião; Marina é convidada;
  Fernanda vê o alerta dentro do AZ-001.

## Etapa 2 — 🏗 Painel da Direção + destinos por papel · qua tarde

- Direção-only **Torre de Controle** page: projetos por vertical, saúde dos checklists,
  colisões detectadas × endereçadas, reuniões realizadas × com ata, convites pendentes,
  e o KPI do case: **% de projetos com marketing a bordo**. Live from state; dataviz
  per design tokens; métricas só de times/verticais (nunca pessoas).
- **Role-aware landing**: Sandra/Camila entram no painel; analistas entram no Radar;
  devs/líder entram nos Projetos. Nav mostra só o que o papel pode ver.
- Done when: cada login cai numa tela diferente e os números reagem à demo (aceitar um
  convite move o KPI).

## Etapa 3 — ✨ IA de verdade, afinada · qui manhã

- **Live-test do Claude** (chave em ✨ IA da Torre → Testar conexão): chat, visão
  executiva, ata, radar. Este caminho NUNCA rodou com chave real — corrigir o que
  aparecer (provavelmente one-liners).
- UX de latência: spinners com texto vivo, resposta parcial/streaming feel, cache da
  visão executiva, tempos aceitáveis no projetor.
- Torre proativa (pequena): finding novo no Radar gera 🔔 notificação para analistas.
- Done when: toda superfície de IA responde com chave real, rotulada, sem travar a demo
  (fallback intacto se a rede cair no auditório).

## Etapa 4 — 💅 Polimento total da interface · qui meio-dia

"O melhor design ganha." Passada fina em TUDO com os tokens Azul:

- Consistência: espaçamentos, ícones, chips, hovers, empty states, toasts, microcopy
  aviação PT-BR; login screen impecável (primeira impressão do júri).
- Projetor: testar em 16:9 ~1280px e no notebook da apresentação; tamanhos de fonte;
  contraste; nada de chrome do Streamlit vazando.
- Detalhes que vendem: transições suaves, barcode dos cartões, avatares, badge do 🔔,
  loading states — zero tela "crua".
- Done when: navegar por todas as telas com todos os papéis sem encontrar nada feio,
  cortado ou sem estado vazio tratado.

## Etapa 5 — 🎬 Pacote de demo + FREEZE · qui tarde

- Ajuste final dos seeds para contar a história completa em ~7 min: dev (mundo vazio →
  convite) → aceitar → tour do projeto → Torre IA → Meet + ata → Radar (colisão Mar
  Azul) → reunião conjunta → painel da direção fechando com o KPI.
- Roteiro escrito (quem loga, o que clica, frase de efeito por tela).
- 2 ensaios completos usando o 🧪 reset entre eles; gravar **vídeo de backup** fora do
  repositório; congelar features — depois disso, só correção de bug que quebre a demo.
- Done when: o arco roda 2× sem tocar em código e o vídeo está salvo.

---
Standing rules: IA propõe / humano confirma; fallback determinístico sempre; métricas
nunca individuais; honestidade de protótipo rotulada; tokens de design Azul;
UI PT-BR / código EN. Aftermath (captura, pouso, staffing, produção real) fica para
depois de sexta.
