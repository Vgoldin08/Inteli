# ✈ Torre de Controle da Marca — espaço de projetos

Plataforma interna (conceito, case Azul) onde cada projeto nasce e vive em um lugar só —
como uma pasta de Drive e um servidor de Slack que nasceram juntos.

**Escopo atual (etapas 1–2):** um(a) líder de vertical cria projetos, embarca colaboradores e
trabalha dentro do projeto em seis abas:

| Aba | O que faz |
|---|---|
| ✨ **Torre** | Visão geral gerada automaticamente (resumo, indicadores, observações) + chatbot que responde sobre o projeto lendo conversas, arquivos, objetivos e reuniões |
| 💬 **Conversas** | Canais por assunto (#geral, #decisões…), feed com separadores de data, novo canal em um clique |
| ✅ **Objetivos** | Checklist estilo Cowork: ○ pendente → ◐ em andamento → ✓ concluído, com responsável e barra de progresso |
| 📹 **Reuniões** | Agendamento estilo Google Meet com link gerado na hora e opção "Torre na chamada para resumir" (em breve) |
| 📁 **Arquivos** | Upload e listagem de briefings, planilhas e contratos, com autor e data |
| 👥 **Pessoas** | Colaboradores a bordo, adição pelo diretório ou convidado externo, remoção |

## A IA é de verdade (com fallback que nunca quebra)

Com uma chave da API Anthropic, a Torre usa o **Claude** (`claude-opus-4-8`) de verdade:

- **Chat do projeto** — respostas geradas por IA com o contexto real (conversas, arquivos,
  objetivos, reuniões), com histórico de conversa;
- **Visão da Torre** — resumo executivo, 3 observações acionáveis e próximo passo, em JSON
  estruturado;
- **Ata de reunião** — para reuniões realizadas, a Torre redige ata com decisões e próximos
  passos (com dono), que podem ser enviados ao checklist em um clique. *Demonstração: sem a
  transcrição real do Meet nesta etapa.*

Sem chave — ou se qualquer chamada falhar — tudo cai **automaticamente** nas regras locais
determinísticas, rotuladas na interface. A demo nunca quebra.

**Para conectar o Claude** (qualquer uma das opções):
1. Página **🔌 Conexões** → colar a chave (vale para a sessão);
2. `.streamlit/secrets.toml` com `ANTHROPIC_API_KEY = "sk-ant-…"` (ver `secrets.toml.example`);
3. variável de ambiente `ANTHROPIC_API_KEY` antes de iniciar.

## Conexões por projeto

Cada projeto tem sua aba **🔌 Conexões**: o time que prefere continuar no Slack conecta o
próprio workspace ao projeto (idem Drive, Agenda + Meet, SharePoint, Jira, GitHub, Figma —
simulados nesta etapa). As conexões refletem nas outras abas: canais "espelhados" no Slack,
convite pela Agenda ao criar reunião, pasta do Drive na aba Arquivos — e a Torre sabe responder
o que está conectado.

A página **✨ IA da Torre** (navegação superior) é o único ponto global: lá se conecta o Claude
para a plataforma inteira e se vê o resumo de conexões de todos os projetos.

Próximas etapas: login por papel com permissões (dev, assessor, líder, diretora, executivo),
radar da Torre entre projetos, captura de decisões. A versão anterior completa está preservada
em `archive/app_v1_full.py`.

## Como rodar

**macOS** — dois cliques em `Iniciar.command` (primeira vez: botão direito → *Abrir*).
**Windows** — dois cliques em `Iniciar-Windows.bat`.

```bash
# ou pelo terminal
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Abre em `http://localhost:8501`. Requer Python 3.10+.

## Notas de honestidade

Dados e pessoas são fictícios; a persistência é somente da sessão (recarregar = reiniciar);
arquivos são registrados por nome/tamanho (conteúdo não é armazenado). Identidade visual
**inspirada** na Azul para fins acadêmicos — sem logotipo ou ativos registrados da companhia.

## Estrutura

```
app.py                  # aplicação (Streamlit, arquivo único)
archive/app_v1_full.py  # versão anterior (radar, reuniões, staffing, dashboard)
requirements.txt        # streamlit, pandas, anthropic
.streamlit/config.toml  # tema claro com as cores da identidade
Iniciar.command         # atalho macOS (cria venv na 1ª execução)
Iniciar-Windows.bat     # atalho Windows
```
# Inteli
Projeto feito para a InteliCamp de Julho de 2026.

# Spec
-Problema Central:
Falta de notificação e comunicação com a vertical de marketing sobre projetos em desenvolvimento de outras verticais.

-Quem usa:
Marketing: Analists / Leads
Others: Dev / Team Leads
Viewers: Managers

-Input:
Registros e arquivos de projetos em desenvolvimentos da Azul.

-Output:
Dados avaliativos da necessidade de revisão da equipe de marketing.
Notificações gradualmente respectivas a qualidade desses dados.

-O que não é:
Central de Mensagens
Repositório completo dos projetos
Plataforma pública

-Funcionará se:
Se o produto ter um feedback da vertical de marketing (Exemplo: Projeto aderiu a identidade visual)
