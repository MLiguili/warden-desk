# Briefing PM → Arquiteto de Software — Warden Desk

| Campo | Valor |
|---|---|
| **De / Para** | PM → Arquiteto de Software |
| **Fonte da verdade** | [PRD v2](../PRD-v2-warden-desk.md) (seções 2, 4, 5 e 6 são críticas) |
| **Trabalha em paralelo com** | Designer ([briefing](01-briefing-designer.md)) |
| **Prazo-alvo** | Fim da M0 (~1–2 semanas) |
| **Pasta de entrega** | `docs/architecture/` (ADRs em `docs/architecture/adr/`) |

---

## 1. Contexto e restrições de produto (não negociáveis no MVP)

- **Local** (`localhost`), **um usuário só, sem login, sem nuvem.** Mesa presencial: o áudio sai **do navegador** no notebook do Warden.
- **Stack:** FastAPI (Python) no backend; HTML/CSS/JS no front-end; Chrome/Edge desktop.
- **Equipe:** 1 desenvolvedor com apoio de IA, nas horas vagas. **Simplicidade e poucas dependências valem mais que escalabilidade.** Dê preferência a soluções **sem etapa de build** no front-end, salvo justificativa forte.
- **Áudio fica fora do Git**, em uma pasta configurável. Os metadados de licença são obrigatórios (Créditos).
- O front-end fica **desacoplado** do backend (o backend só expõe API JSON e serve mídia), para permitir no futuro empacotamento Desktop (pywebview/Tauri) e **controle remoto pelo celular na LAN** (Fase 2).

---

## 2. Decisões esperadas (ADRs)

Cada ADR deve trazer: contexto, opções consideradas, decisão, consequências. Formato curto (1 página).

| ADR | Tema | Pontos que o PM precisa ver respondidos |
|---|---|---|
| 001 | **Estrutura do repositório e camadas** | Organização `app/api`, `app/models`, `app/services`, `web/` (ou equivalente). Python 3.12+, gerenciador (`uv`/`pip`), como rodar com 1 comando |
| 002 | **Persistência** | SQLite + SQLModel/SQLAlchemy vs. JSON. Migrações (Alembic?), backup simples do arquivo de dados |
| 003 | **Motor de áudio no navegador** | Grafo Web Audio (barramentos Música/Ambiente/SFX → Master), **AudioBuffer vs. HTMLMediaElement** por tipo de asset, **loops sem emenda**, crossfade, pool/polifonia de SFX, orçamento de memória, política de autoplay |
| 004 | **Servir arquivos de áudio** | Rota de mídia com suporte a *Range requests*, headers de cache, **proteção contra path traversal**, formatos recomendados (OGG/Opus? MP3?) |
| 005 | **Catálogo da biblioteca** | Manifest (`library.yaml`) vs. cadastro no banco vs. híbrido; como sincronizar a pasta com o catálogo; validação de assets ausentes (E4) |
| 006 | **Fonte da verdade do estado da sessão** | O estado do mix fica no front-end, no backend ou nos dois? Frequência de persistência para recuperar após F5 (NF6). **Avaliar o impacto no controle remoto da Fase 2** (WebSocket?), sem implementar agora |
| 007 | **Arquitetura do front-end** | Vanilla ES Modules vs. lib leve (Alpine/Lit/Preact via ESM). Organização dos módulos: `audio-engine`, `state-store`, `ui/*`, `api-client` |
| 008 | **Configuração e execução** | `pydantic-settings`/`.env` (pasta de áudio, porta, duração do crossfade), script de inicialização, abrir o navegador automaticamente? |

---

## 3. Entregáveis

| # | Entregável | Critério de aceite |
|---|---|---|
| A1 | **ADRs 001–008** | Aprovados pelo PM (decisões de produto) e pelo Tech Lead (viabilidade) |
| A2 | **Diagrama de componentes** (C4 nível 2) + **diagrama do grafo de áudio** | Mermaid em `docs/architecture/overview.md` |
| A3 | **Modelo de dados detalhado** | ER com campos e tipos, cobrindo todas as entidades da seção 2 do PRD (Campanha, PresetCena, ZonaMood, Faixa, Ambiente, Variante, Elemento, Camada, SFX, AudioAsset, Tripulante, Criatura, NotaSessão, EstadoSessão) |
| A4 | **Contrato de API** | Schemas Pydantic + lista de endpoints. Mínimo: `library` (assets, zonas, ambientes, sfx), `presets`, `session-state`, `campaigns`, `crew`, `bestiary`, `notes`, `library/validation`, rota de mídia. O OpenAPI do FastAPI serve como documentação viva |
| A5 | **Spike técnico de áudio** (código descartável + relatório) | Ver seção 4. Relatório em `docs/architecture/spike-audio.md` |
| A6 | **Esqueleto do repositório** | FastAPI servindo uma página estática e `/api/health`, lint/format (ruff), pytest com 1 teste, README "como rodar" |
| A7 | **Script de preparação de áudio** | Utilitário (ex.: ffmpeg `loudnorm`) que normaliza loudness (NF9) e converte para o formato escolhido, ajudando o PM na curadoria do kit |

---

## 4. Spike técnico de áudio (A5) — hipóteses e critérios de aprovação

Use **arquivos reais** (alguns loops/faixas CC baixados). O spike responde:

| Hipótese | Critério de aprovação |
|---|---|
| H1 — Crossfade entre 2 faixas de música sem gap ou queda de volume perceptível | Curva *equal-power*, 2–4 s, validação auditiva |
| H2 — Loops de ambiente/elementos repetem **sem emenda audível** | 10 repetições sem clique/gap |
| H3 — Latência do SFX | < 50 ms do clique ao som (NF1) |
| H4 — Polifonia | 2 músicas + 2 ambientes + 5 elementos + 4 camadas + 8 SFX sem estalos (NF3) |
| H5 — Panic Mute | ≤ 100 ms, retomada com fade de 1 s (NF4) |
| H6 — Sessão longa | Memória estável em 1 h de teste acelerado (projetar para 4 h, NF5) |
| H7 — Orçamento de memória | Estimativa de RAM para o kit mínimo do PRD §6 decodificado |

Resultado esperado: **recomendação fechada para o ADR-003.**

---

## 5. Requisitos não funcionais a garantir

NF1–NF9 do PRD (§5). Atenção especial a: **NF2/H2 (loops sem emenda)**, **NF5 (sessão de 4 h)** e **NF6 (recuperação após F5)**.

---

## 6. Pontos de sincronia com o Designer

1. **Receber do Designer** a lista de dados por tela (após os wireframes v0) e confirmar que o motor/API os expõe, por exemplo: progresso do crossfade, faixa atual, % de carregamento, erros da biblioteca, estado "preset modificado".
2. **Definir junto** a estrutura de pastas do front-end e a convenção de CSS/tokens, porque o protótipo do Designer vira código da M1.
3. **Expor eventos do motor** (ex.: `zoneChanged`, `crossfadeProgress`, `trackChanged`, `assetError`) que a interface consome.

---

## 7. Fora do escopo do Arquiteto (nesta etapa)

Implementar features da M1 · Auth/multiusuário · Deploy em nuvem · Controle remoto pela LAN (só **não bloquear**) · Blend contínuo de stems.

---

## 8. Riscos que o PM quer ver tratados

| Risco | Pergunta ao Arquiteto |
|---|---|
| Loops com emenda | `HTMLMediaElement.loop` tem gap. O plano é usar AudioBuffer para loops? |
| Memória com muitos buffers | Qual é o limite de assets decodificados e qual a estratégia de descarte? |
| Autoplay | Como o motor se comporta antes do gesto do usuário e depois de um F5? |
| Evolução para Desktop/LAN | O que muda se o estado precisar ser compartilhado entre 2 clientes? |
