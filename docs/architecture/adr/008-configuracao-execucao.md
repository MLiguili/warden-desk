# ADR-008: Configuração e Execução Local

| Campo | Valor |
|---|---|
| **Status** | ✅ Aprovado |
| **Data** | 2026-12-08 |
| **Decisores** | Arquiteto de Software · PM |
| **Relacionados** | ADR-001, ADR-002, ADR-004 |

## Contexto

O aplicativo roda localmente no notebook do Warden durante sessões presenciais. A configuração (pasta de áudio fora do Git, porta HTTP, duração padrão de crossfade, abertura automática do navegador) precisa ser simples, explícita, validada na subida e fácil de iniciar com **1 único comando**.

## Opções Consideradas

1. **`pydantic-settings` lendo `.env` + variáveis de ambiente (`WARDEN_*`) + CLI entrypoint (`uv run warden-desk`)**
   - Validação de tipos e caminhos logo na inicialização.
   - Um único `.env` na raiz do projeto (versionado apenas como `.env.example`).
   - Endpoint `GET /api/config` expõe as preferências de runtime seguras ao front-end (ex.: `crossfade_seconds`, `combat_crossfade_seconds`).
2. **Arquivo `config.yaml` manual lido com PyYAML**
   - Funciona, mas perde integração padrão com variáveis de ambiente para testes automatizados (`pytest`) e exige código extra de validação.
3. **Flags CLI puras (`uvicorn app.main:app --port ...`)**
   - Difícil lembrar parâmetros (como caminho da pasta de áudio) a cada sessão.

## Decisão

Adotar a **Opção 1**: **`pydantic-settings`** com prefixo `WARDEN_` carregando `.env`, combinado com um **launcher Python (`app/cli.py` exposto como `warden-desk`)**.

### Variáveis de Configuração (`.env.example`)
| Variável | Padrão | Descrição |
|---|---|---|
| `WARDEN_HOST` | `127.0.0.1` | Host de bind (`0.0.0.0` apenas quando quiser abrir na LAN na Fase 2) |
| `WARDEN_PORT` | `8420` | Porta HTTP local (evita conflito com 8000/8080/3000) |
| `WARDEN_AUDIO_DIR` | `./audio-library` | Pasta externa com áudios e `library.yaml` |
| `WARDEN_DB_PATH` | `./data/warden_desk.db` | Caminho do arquivo SQLite |
| `WARDEN_CROSSFADE_SECONDS` | `3.0` | Duração padrão do crossfade música/ambiente (2.0–4.0 s) |
| `WARDEN_COMBAT_CROSSFADE_SECONDS` | `1.2` | Duração do crossfade ao entrar em Combate (≤ 1.5 s) |
| `WARDEN_AUTO_OPEN_BROWSER` | `true` | Abre `http://127.0.0.1:8420` automaticamente ao iniciar |
| `WARDEN_RELOAD` | `false` | Hot-reload do Uvicorn (ativar apenas em desenvolvimento) |

### Execução com 1 Comando e Abertura do Navegador
- Comando principal: **`uv run warden-desk`**
- Comportamento:
  1. Valida settings via `pydantic-settings`.
  2. Se `WARDEN_AUTO_OPEN_BROWSER=true` (e não estiver em modo reload secundário), agenda `webbrowser.open(url)` em uma thread com pequeno atraso (~0,8 s) após o servidor iniciar o bind, para que o Warden não precise digitar URLs antes da sessão.
  3. Permite sobrescrever por CLI (`uv run warden-desk --no-browser --reload`) durante desenvolvimento.

## Consequências

- **Positivas:** Subida em 1 comando; zero configuração hardcoded no código; fácil override em testes (`monkeypatch.setenv`); pronto para empacotamento Desktop futuro (basta passar `auto_open_browser=False` e apontar o `pywebview` para `http://127.0.0.1:{port}`).
- **Negativas / Trade-offs:** O usuário precisa copiar `.env.example` para `.env` na primeira instalação e apontar `WARDEN_AUDIO_DIR` (documentado no `README.md`).
