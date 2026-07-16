# 🚀 Deploy — Torre de Controle Azul (Render + domínio próprio)

> Por que não Vercel? A Vercel roda sites estáticos e funções serverless — o Streamlit
> é um servidor Python contínuo com WebSockets, que ela não executa. O equivalente que
> funciona é o **Render** (deploy por git, HTTPS automático, domínio próprio).

O repositório git local já está pronto (segredos fora, dependências pinadas,
`.python-version` = 3.12). Faltam 4 passos, todos no navegador.

---

## Passo 1 — Enviar para o GitHub (repo `Vgoldin08/Inteli`) (~5 min)

O repositório local já está pronto e conectado ao `Inteli` (o histórico antigo foi
absorvido — o push é simples, sem force). Só falta autenticar, **uma vez**:

**Caminho A — GitHub Desktop (recomendado, sem tokens):**
1. Baixe em `desktop.github.com`, abra e faça **Sign in** com o navegador.
2. *File → Add Local Repository…* → escolha `~/Desktop/camp`.
3. Clique **Push origin**. Pronto.

**Caminho B — Terminal + token:**
1. Crie um token em `github.com/settings/tokens` (*Generate new token (classic)*,
   escopo `repo`).
2. No Terminal: `cd ~/Desktop/camp && git push -u origin main`
   → usuário: `Vgoldin08` · senha: **cole o token**. O macOS guarda no Keychain
   para as próximas vezes.

> O repo `Inteli` é **público** — o código fica visível (sem problema: os segredos
> estão fora dele). Se preferir, mude para privado em *Settings → Danger Zone →
> Change visibility*; o Render funciona igual.

## Passo 2 — Criar o serviço no Render (~10 min)

1. Crie conta em **dashboard.render.com** (pode entrar com o GitHub).
2. **New → Web Service** → conecte o repositório `Vgoldin08/Inteli` (branch `main`).
3. Configure:
   - **Runtime:** Python 3 (detecta sozinho; a versão vem do `.python-version`)
   - **Build command:** `pip install -r requirements.txt`
   - **Start command:** `streamlit run app.py --server.port $PORT --server.address 0.0.0.0`
   - **Instance type:** *Free* (dorme após ~15 min sem visitas — acorde antes da
     apresentação) ou *Starter* (US$ 7/mês, sempre acordado; dá para cancelar depois
     da sexta).
4. Em **Environment Variables**, adicione:
   - `ANTHROPIC_API_KEY` = a mesma chave que está no seu `.streamlit/secrets.toml`
     (cole só o valor `sk-ant-…`). Sem ela o site funciona com as regras locais.
5. **Deploy** e teste a URL `https://torre-controle-azul.onrender.com` (o nome pode
   variar). Logue como a Camila, peça um briefing ao Anil ✨.

## Passo 3 — Comprar o domínio (~15 min)

Qualquer um destes funciona; escolha o nome e o bolso:

| Onde | Custo típico | Nota |
|---|---|---|
| **Porkbun / Namecheap / Cloudflare** | US$ 3–12/ano | `.com`, `.app`, `.tech`… rápido e sem pegadinha |
| **registro.br** | ~R$ 40/ano | `.com.br` — ótimo para banca brasileira |
| **GitHub Student Pack** | grátis 1 ano | `.me` (Namecheap) — você é estudante Inteli, aproveite |

Ideias: `torreazul.app` · `torredecontroleazul.com.br` · `torreazul.tech`.

## Passo 4 — Apontar o domínio para o Render (~10 min + propagação)

1. No Render: seu serviço → **Settings → Custom Domains → Add Custom Domain** —
   adicione `www.seudominio.com` **e** `seudominio.com`.
2. O Render mostra os registros DNS exatos. No painel DNS do registrador crie:
   - `CNAME`  `www` → `torre-controle-azul.onrender.com`
   - Registro do domínio raiz (`@`): use o **A/ALIAS indicado na tela do Render**.
3. Aguarde 5–30 min (às vezes mais). O Render emite o certificado HTTPS sozinho —
   quando aparecer o cadeado, está no ar. ✈

---

## Servidor em São Paulo — Cloud Run conectado ao GitHub (como o Render)

O Render não tem região no Brasil (o app roda em Oregon → ~200 ms por interação).
O **Google Cloud Run** tem São Paulo (`southamerica-east1`), conecta no GitHub e
**redeploya a cada push**, igual ao Render. Contas novas ganham **US$ 300 de
crédito** (trial de 90 dias) — a apresentação sai de graça; a config sempre-acordada
custa ~R$ 5–10/dia depois. O `Dockerfile` do repositório já está pronto para ele.

Tudo pelo navegador:

1. **Conta e projeto** — [console.cloud.google.com](https://console.cloud.google.com)
   → criar conta (pede cartão, mas o trial não cobra sozinho) → *New Project* →
   nome `torre-azul`.
2. **Criar o serviço** — menu ☰ → **Cloud Run** → *Create service* → marque
   **"Continuously deploy from a repository"** → *Set up with Cloud Build* →
   conecte sua conta GitHub e escolha **`Vgoldin08/Inteli`**, branch `main`,
   Build type: **Dockerfile**.
3. **Região** — `southamerica-east1 (São Paulo)`.
4. **Acesso** — *Allow unauthenticated invocations* (site público).
5. **Configurações do container** (expanda *Container(s), volumes…*):
   - Container port: **8501**
   - Memory: **1 GiB** · CPU: **1**
   - *Revision scaling*: **Minimum instances = 1** (sempre acordado — sem cold
     start no palco) · Maximum = 1
   - Aba *Variables & Secrets*: adicione `ANTHROPIC_API_KEY` = sua chave
     `sk-ant-…` (liga o Anil).
6. **Create** — o primeiro build leva ~5 min. A URL sai tipo
   `https://torre-azul-xxxxxxx.southamerica-east1.run.app`.
7. **Fluxo diário**: push no GitHub → Cloud Build builda → nova revisão no ar.
   O Render continua funcionando em paralelo como reserva (é grátis).

**Depois da apresentação (parar a cobrança):** Cloud Run → serviço →
*Delete service* (ou reduza *Minimum instances* para 0 — aí só paga quando
alguém acessa). Os créditos do trial cobrem tudo isso com folga.

*(Plano C sem git: os arquivos `fly.toml` + `Dockerfile` também funcionam no
Fly.io região GRU via CLI — `fly launch && fly deploy`.)*

## No dia da apresentação

- **Free tier dorme:** abra o site ~5 min antes de apresentar para acordá-lo.
- O estado (`torre_data.json`) é **efêmero no servidor**: cada deploy/restart volta
  às seeds limpas — perfeito para a banca ver a demo original. O botão 🧪 continua
  funcionando.
- Tenha o plano B local: `Iniciar.command` roda a mesma demo sem internet.
- **Depois da sexta:** o link é público e cada visita usa a SUA chave da API.
  Remova a env var `ANTHROPIC_API_KEY` no Render (ou suspenda o serviço) quando a
  banca terminar.

## Se algo falhar

| Sintoma | Causa provável | Conserto |
|---|---|---|
| Build vermelho no Render | versão de Python/pacote | confira se `.python-version` (3.12) e `requirements.txt` subiram no repo |
| Página carrega infinito | start command errado | precisa ser exatamente o do Passo 2.3 |
| Domínio abre sem cadeado | certificado ainda emitindo | espere alguns minutos e recarregue |
| "This service has been suspended" | free tier hibernou | abra a URL e aguarde ~1 min |
