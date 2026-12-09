# ADR-001: Estrutura do Repositório e Camadas

| Campo | Valor |
|---|---|
| **Status** | ✅ Aprovado |
| **Data** | 2026-12-08 |
| **Decisores** | Arquiteto de Software · PM |
| **Relacionados** | ADR-002, ADR-007, ADR-008 |

## Contexto

O Warden Desk é um aplicativo local (`localhost`) desenvolvido por 1 pessoa com apoio de IA, usando FastAPI (Python) no backend e HTML/CSS/JS no front-end, sem etapa de build obrigatória. A estrutura precisa ser simples de navegar, manter o front-end desacoplado do backend (para futura evolução para Desktop via pywebview/Tauri ou controle remoto na LAN) e permitir subir o projeto com um único comando.

## Opções Consideradas

1. **Monorepo enxuto (`app/` + `web/` + `scripts/` + `tests/`) com `uv`**
   - Backend em `app/` separado em camadas (`api/`, `models/`, `services/`, `core/`).
   - Front-end estático em `web/` servido pelo FastAPI em produção local, mas comunicando-se exclusivamente via API REST (`/api/*`).
   - Gerenciamento de ambiente e dependências com `uv` (Python 3.12+) e `pyproject.toml`.
2. **Dois repositórios separados (`backend` e `frontend`)**
   - Maior isolamento, porém adiciona sobrecarga operacional desnecessária para 1 desenvolvedor e exige coordenar versões/CORS desde a M0.
3. **Estrutura flat sem camadas (`main.py` único + `pip` + `requirements.txt`)**
   - Início rápido, mas degrada rapidamente na M2/M3 ao misturar persistência, validação de biblioteca, streaming de áudio e rotas HTTP.

## Decisão

Adotar a **Opção 1**: monorepo enxuto gerenciado com **`uv` (Python 3.12+)**, com separação clara entre camadas no backend e desacoplamento estrito do front-end via HTTP/JSON.

```text
rpg-os/
├── app/
│   ├── main.py             # Factory FastAPI, mount de estáticos e lifespan
│   ├── config.py           # Settings (pydantic-settings)
│   ├── api/                # Routers HTTP (health, library, presets, session, media, warden)
│   ├── models/             # Entidades SQLModel e schemas Pydantic (DTOs)
│   ├── services/           # Regras de negócio (catálogo, validação, persistência, mídia)
│   └── db.py               # Engine SQLite e sessões
├── web/                    # Front-end estático (ES Modules, sem build)
│   ├── index.html
│   ├── css/                # tokens.css, base.css, components.css
│   └── js/                 # main.js, api-client.js, state-store.js, audio-engine/, ui/
├── scripts/                # Utilitários CLI (prepare_audio.py, run.py)
├── spikes/                 # Código descartável de validação técnica (M0)
├── tests/                  # Testes automatizados (pytest + httpx)
├── docs/                   # PRD, briefings, arquitetura e design
├── data/                   # Banco SQLite local (ignorado no Git)
├── pyproject.toml          # Dependências, ruff, pytest e entrypoint
└── .env.example            # Modelo de configuração local
```

- **Execução com 1 comando:** `uv run warden-desk` (entrypoint definido em `[project.scripts]` do `pyproject.toml`, que sobe o Uvicorn com host/porta configuráveis).
- **Qualidade:** `ruff` para lint e formatação; `pytest` para testes de API e serviços.
- **Áudio e dados locais fora do Git:** `data/*.db`, `.env` e qualquer pasta de áudio ficam no `.gitignore`.

## Consequências

- **Positivas:** Setup reproduzível em segundos com `uv sync`; fronteira clara entre UI e API permite empacotar em `pywebview`/Tauri ou expor na LAN sem refatoração estrutural; baixa curva cognitiva para desenvolvimento assistido por IA.
- **Negativas / Trade-offs:** Exige disciplina para não acoplar templates server-side (Jinja2) no backend; toda renderização de UI fica no `web/`.
