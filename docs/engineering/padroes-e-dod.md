# Padrões de Código, Testes e DoR/DoD — Warden Desk

> **Contexto:** Equipe enxuta (1 dev + IA). Processo leve, focado em qualidade de código, zero retrabalho e entrega contínua em fatias verticais.

---

## 1. Padrões Técnicos

### 1.1 Python (Backend e Scripts)
- **Versão & Gerenciador:** Python 3.12+ com `uv`.
- **Arquitetura em camadas (`app/`):**
  - `app/api/`: apenas parsing de request/query, injeção de dependências, validação DTO e mapeamento HTTP.
  - `app/models/`: modelos SQLModel (`db_models.py`) e schemas Pydantic/DTOs (`schemas.py`).
  - `app/services/`: regras de negócio isoladas (`catalog_service.py`, `media_service.py`), sem acoplamento a `Request`.
- **Documentação obrigatória:** toda classe, método e função deve possuir **docstring em PT-BR** explicando propósito (e parâmetros/retorno quando não triviais).
- **Erros HTTP:** usar helper centralizado retornando `{ "detail": { "code": "...", "message": "..." } }`.
- **Lint e Formatação:** `uv run ruff check .` e `uv run ruff format --check .` devem passar com 0 erros antes de cada commit.

### 1.2 Front-end (HTML / CSS / Vanilla JS ESM)
- **Zero etapa de build:** apenas ES Modules nativos (`<script type="module">`) em `web/js/`.
- **Design Tokens:** `web/css/tokens.css` é a única fonte de verdade para cores. **É proibido** usar cores hex literais (`#...`) fora de `tokens.css`.
- **Slugs vs. Rótulos:** slugs técnicos sempre em **EN** (`routine`, `mystery`, `hunt`, `panic`, `horror`, `tragedy`, `isolation`, `paranoia`, `silence`, `combat`; `normal`, `emergency`, `no_power`); rótulos exibidos ao usuário em **PT-BR**.
- **Eventos e Atributos:** preservar contratos `data-action`, `data-slot`, `data-overlay`, `body[data-mood]`, `body[data-combat]` e eventos unificados `engine:*`.
- **Documentação JS:** funções exportadas, classes e métodos devem possuir JSDoc em PT-BR.
- **Ergonomia:** alvo mínimo de clique `≥ 32 px` e zero scroll no Sound Manager em `1366×768`.

### 1.3 Motor Web Audio (`ADR-003`)
- `AudioContext({ sampleRate: 48000 })` com fallback seguro.
- Nunca chamar `setValueCurveAtTime` sobre curva ativa: usar `scheduleSafeCurve()` com `cancelAndHoldAtTime(now)`.
- Instanciar os 2 `<audio>` + `createMediaElementSource()` uma única vez no boot.
- Desconectar nós descartáveis sempre dentro de `onended` (nunca logo após `.stop()`).
- Cache LRU de 256 MB nunca evicta buffers com `pinned === true` ou `activeVoices > 0`.

---

## 2. Convenção de Git
- **Branch de trabalho:** trabalhar em branch derivada de `main` (ex.: `feat/mvp-m1-m3`).
- **Commits atômicos (Conventional Commits):** `feat(escopo): ...`, `fix(escopo): ...`, `docs(escopo): ...`, `test(escopo): ...`.
- **Arquivos proibidos no Git:** **nunca** commitar `.ogg`, `.opus`, `.mp3`, `.wav`, `.flac`, `.m4a`, `.mp4`, `.env` ou `data/*.db*`.

---

## 3. Estratégia de Testes
1. **Automatizados (`pytest` + `httpx`/`TestClient`):**
   - Toda rota REST nova precisa de testes cobrindo caso feliz e erros críticos (`400`/`403` *path traversal*, `404` recurso/asset ausente, `422` validações como `stress >= 2` e limites de config).
   - Bancos de teste usam `tmp_path` isolado e fazem `engine.dispose()` no teardown.
   - Scripts CLI (`prepare_audio.py`) testados com mocks determinísticos de FFmpeg/ffprobe.
2. **Validação Estática e Smoke Test:**
   - `uv run ruff check .` e `uv run ruff format --check .`
   - Verificação automática de ausência de hex literais fora de `web/css/tokens.css`.
   - Smoke test HTTP contra o mini-kit real (`C:\Audio\warden-poc-kit\processed`) validando catálogo, créditos TASL e Range `206`.
3. **Checklist Manual no Navegador (Chrome/Edge ≥ 1366×768):**
   - Fluxo de sessão (Iniciar/Retomar Sessão, Roda de Mood, Combate, Ambiente/Variantes/Elementos/Camadas, SFX/Stinger, Presets, Painel Warden).
   - **H6 Soak Test (M2):** validar estabilidade de memória JS Heap por 1 h com o kit real antes do piloto.

---

## 4. Definition of Ready (DoR) & Definition of Done (DoD)

### Definition of Ready (DoR)
- Escopo da fatia mapeado contra o PRD v2 e Contrato de API/Design System.
- Dependências técnicas da fatia já concluídas na branch.
- Critérios de aceite claros e testáveis definidos.

### Definition of Done (DoD)
- Código implementado de forma modular com docstrings/JSDoc em PT-BR.
- Testes automatizados criados/atualizados e `uv run pytest` 100% verde.
- `uv run ruff check .` e `uv run ruff format --check .` passando sem erros.
- Nenhum hex literal fora de `web/css/tokens.css`; nenhum arquivo proibido staged no Git.
- Checkbox da fatia atualizado em `docs/engineering/backlog-m1-m3.md` e commit atômico realizado.
