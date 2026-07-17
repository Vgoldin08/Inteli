# ✈ Torre de Controle Azul — espaço de projetos

-Equipe G6:

Gabriela Saikali  
Júlia Dantas  
Pedro Paz  
Matteus Fiorani  
Martin Fernandes  
Gabriel Oliveira  
Jodiberto Dall Oglio  
Vicente Goldin  
Diego Esposito  
Gabriel Yshiy  


Plataforma interna (conceito, case Azul) onde cada projeto nasce e vive em um lugar só —
como uma pasta de Drive e um servidor de Slack que nasceram juntos. A IA da casa se chama
**Anil ✨** — azul-anil, como o céu.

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

**Anil** é o nome da IA da Torre na interface. Por baixo, com uma chave da API Anthropic,
ele roda o **Claude** (`claude-sonnet-5`) de verdade — e conhece a identidade da empresa
(`identidade_azul.json`: missão, história, valores, negócios core): um projeto impecável
de colheita de milho ainda leva 🚩 alerta vermelho, porque milho não é negócio de
companhia aérea.

- **Chat do projeto** — respostas geradas por IA com o contexto real (conversas, arquivos,
  objetivos, reuniões), com histórico de conversa;
- **Visão da Torre** — resumo executivo, 3 observações acionáveis e próximo passo, em JSON
  estruturado;
- **Ata de reunião** — para reuniões realizadas, a Torre redige ata com decisões e próximos
  passos (com dono), que podem ser enviados ao checklist em um clique. *Demonstração: sem a
  transcrição real do Meet nesta etapa.*

Sem chave — ou se qualquer chamada falhar — tudo cai **automaticamente** nas regras locais
determinísticas, rotuladas na interface. A demo nunca quebra.

**Para conectar o Anil** (qualquer uma das opções):
1. Página **✨ IA da Torre** → colar a chave (vale para a sessão);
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

Já a bordo: login por personagem com permissões por papel (dev, analista, líder, direção),
convites estilo GitHub com aba 🔔 Notificações, 📡 Radar da Torre entre projetos (colisões e
sinergias com evidências), 🏗 Painel da Direção com briefing por IA. A versão anterior
completa está preservada em `archive/app_v1_full.py`.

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

Dados e pessoas são fictícios; projetos e conexões persistem em `torre_data.json` (o botão
🧪 restaura a demo original); arquivos são registrados por nome/tamanho (conteúdo não é
armazenado). Identidade visual **inspirada** na Azul para fins acadêmicos — sem logotipo ou
ativos registrados da companhia.

## Estrutura

```
app.py                  # aplicação (Streamlit, arquivo único)
archive/app_v1_full.py  # versão anterior (radar, reuniões, staffing, dashboard)
requirements.txt        # streamlit, pandas, anthropic
.streamlit/config.toml  # tema claro com as cores da identidade
Iniciar.command         # atalho macOS (cria venv na 1ª execução)
Iniciar-Windows.bat     # atalho Windows
```
