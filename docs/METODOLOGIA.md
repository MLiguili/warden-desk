# Metodologia de Trabalho & Princípios — Warden Desk

> **Objetivo:** garantir que **todos os agentes e contribuidores** (PM, Designer, Arquiteto, Discovery, Tech Lead e QA) falem a mesma língua, tomem decisões coerentes e trabalhem em paralelo sem conflitos.

---

## 1. Princípio-Mãe: Método KISS (*Keep It Simple, Stupid*)

No **Warden Desk**, simplicidade não é fazer "incompleto" — é **entregar o máximo de valor real na mesa de RPG com o mínimo de complexidade acidental**.

1. **Todo botão e feature paga aluguel na tela:** se dois controles resolvem quase a mesma dor, um deles sai (ex.: remoção de `PAUSA` mantendo apenas `PANIC MUTE` na Issue `#16`). Menos opção sob pressão = menos erro durante a sessão.
2. **Não resolva problemas que você ainda não tem:** preferimos `localhost` sem login, SQLite local, Vanilla JS sem etapa de build e soluções com poucas dependências.
3. **Complexidade só entra quando validada pelo uso real:** antes de construir algo sofisticado ou incerto, rodamos uma **POC curta** (como a POC 4 de Combate Adaptativo). Se o ganho perceptível não compensar o custo, descartamos ou adiamos sem apego.
4. **Fatias verticais funcionais:** entregar algo real, testável e utilizável cedo vale mais do que arquitetura especulativa.

---

## 2. Funil de Produto (Gestão no GitHub)

Toda demanda passa por um funil enxuto em [Issues do GitHub](https://github.com/MLiguili/warden-desk/issues):

```mermaid
flowchart LR
    I["💡 status:idea<br/>(sem milestone · triagem)"] --> D["🔬 discovery<br/>(POC / pesquisa se houver dúvida)"]
    I --> R["📋 Issue Refinada<br/>(milestone + role:* + critérios de aceite)"]
    D -->|Aprovada| R
    D -->|Não compensa agora| C["📦 Fechada c/ registro<br/>(aprendizado preservado)"]
    R --> DEV["⚙️ Branch curta<br/>(Tech Lead / Conteúdo)"]
    DEV --> QA["🧪 Validação QA<br/>(se impacto de UI/áudio/fluxo)"]
    QA -->|APROVADO| MAIN["🚀 Merge na main<br/>+ fecha issue"]
```

- **`status:idea`:** ideias soltas (2–4 linhas: o que é e qual dor resolve). Não vão para desenvolvimento antes do refinamento.
- **`discovery`:** pesquisas técnicas, benchmarks ou POCs auditivas com timebox curto e veredito objetivo.
- **Issue Refinada:** só entra para execução quando tem **critérios de aceite testáveis**, **milestone**, **prioridade** (`P0-critico`, `P1-alto`, `P2-medio`) e **responsável** (`role:*`).

---

## 3. Papéis e Fronteiras de Escrita (Trabalho em Paralelo Seguro)

Para permitir que múltiplos agentes trabalhem ao mesmo tempo sem sobrescrever arquivos uns dos outros, cada papel respeita sua fronteira:

| Papel | Responsabilidade Principal | Onde Escreve | Regra de Ouro |
|---|---|---|---|
| **PM** (`role:pm`) | Visão, PRD, triagem do funil (`status:idea`), refinamento de issues, priorização de bugs, merge na `main` e encerramento de milestones | `docs/PRD*`, `docs/handoff/`, `docs/manual/`, `docs/METODOLOGIA.md` | Decide *o quê* e *por quê*; protege o escopo contra *scope creep* |
| **Designer** (`role:designer`) | Fluxos, wireframes, especificação de interação, estados da UI e Design System | `docs/design/` | Nenhum estado depende só de cor; alvos `≥ 32 px`; zero scroll em `1366×768` |
| **Arquiteto** (`role:arquiteto`) | ADRs, modelo de dados, contrato REST, spikes técnicos | `docs/architecture/`, `spikes/` | Simplicidade, desacoplamento front/back e baixo custo de manutenção |
| **Discovery / POCs** (`discovery`) | Pesquisas de mercado/GitHub, curadoria de fontes e protótipos descartáveis | `docs/discovery/` | **Nunca altera código de produção** (`app/`, `web/`, `scripts/`) |
| **Tech Lead** (`role:tech-lead`) | Quebra técnica, implementação em fatias verticais, testes automatizados e correção de bugs | `app/`, `web/`, `scripts/`, `tests/`, `docs/engineering/` | Sempre trabalha em branch curta a partir da `main` e entrega `pytest` + `ruff` verdes |
| **QA** (`role:qa`) | Validação E2E no Chromium, contratos REST, layout/ergonomia e classificação de bugs (`P0`/`P1`/`P2`) | `docs/qa/` | **Modo somente-leitura no código de produção**; sempre limpa processos/arquivos temporários |

---

## 4. Regras Inegociáveis de Qualidade & Git

### Código e Interface
- **Idioma:** respostas, documentação e **docstrings** (obrigatórias em funções e classes Python) em **PT-BR**; slugs técnicos da API/CSS em **inglês** com rótulos visíveis em PT-BR.
- **Python (FastAPI):** código modularizado (`app/api/`, `app/models/`, `app/services/`), com `.venv\Scripts\ruff.exe check .`, `.venv\Scripts\ruff.exe format --check .` e `.venv\Scripts\pytest.exe -v` **100% verdes** antes de cada commit.
- **Front-end (HTML/CSS/JS):** Vanilla ES Modules **sem etapa de build**, **zero hex literais** fora de `web/css/tokens.css`, **zero scroll** no Sound Manager em `1366×768` e alvos de clique `≥ 32 px`.

### Versionamento e Dados Locais
- **Fora do Git (sempre):** arquivos de áudio (`*.ogg`, `*.opus`, `*.mp3`, `*.wav`, etc.), vídeos de referência (`*.mp4`), banco SQLite (`data/*.db*`), logs (`data/*.log*`) e `.env`.
- **Branches e Commits:** branches curtas por feature/fix (`feat/*`, `fix/*`, `refactor/*`), commits convencionais referenciando a issue (`Closes #<n>`) e merge `--no-ff` na `main` mantendo o histórico limpo.
- **Observabilidade:** erros de servidor e do navegador (`[CLIENT]`) gravados em `data/warden_desk.log` para diagnóstico rápido pós-sessão.

---

## 5. Checklist Rápido Antes de Propor ou Construir Algo Novo

Antes de abrir uma issue de desenvolvimento ou escrever código, todo agente deve responder:
1. *Qual dor real na mesa de RPG isso resolve?*
2. *Existe uma forma mais simples (KISS) de resolver 80% dessa dor agora?*
3. *Há alguma incerteza de áudio/UX que mereça uma POC rápida antes de codar?*
4. *Isso respeita zero build, zero scroll em `1366×768` e áudios fora do Git?*
