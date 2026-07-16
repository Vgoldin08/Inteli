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

## Servidor em São Paulo — Fly.io (opcional, ~R$ 1/dia)

O Render não tem região no Brasil (o app roda em Oregon → ~200 ms por interação).
Para a apresentação, o **Fly.io na região GRU (São Paulo)** deixa a interface
instantânea. Cobra **por segundo de máquina ligada** (~US$ 0,19/dia nesta
configuração) e você destrói tudo depois com um comando. `Dockerfile`, `fly.toml`
(região `gru`, sempre acordado) e `.dockerignore` já estão no repositório.

```bash
# 1. instalar o CLI (sem Homebrew)
curl -L https://fly.io/install.sh | sh

# 2. criar conta (abre o navegador; pede cartão — cobrança por uso)
fly auth signup            # ou: fly auth login

# 3. na pasta do projeto: subir
cd ~/Desktop/camp
fly launch --copy-config --no-deploy   # aceita o app "torre-controle-azul"
fly deploy

# 4. ligar o Anil (cole SUA chave)
fly secrets set ANTHROPIC_API_KEY=sk-ant-SUACHAVE

# 5. abrir
fly open        # https://torre-controle-azul.fly.dev
```

Se o nome `torre-controle-azul` já existir no Fly, troque a linha `app = ...`
no `fly.toml` (ex.: `torre-azul-vicente`) e repita o `fly deploy`.

**Depois da apresentação (encerrar a cobrança):**

```bash
fly apps destroy torre-controle-azul -y
```

O Render pode ficar no ar como reserva (é grátis) ou ser suspenso no painel.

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
