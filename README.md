# Warden Desk — Sound Manager & Mothership Cockpit

Cockpit local (`localhost`) para o Warden de *Mothership* controlar música por Roda de Mood, ambientes com variantes/elementos/camadas, SFX/Stinger e apoio de mesa (cena, tripulação e bestiário).

📖 **Novo por aqui?** Leia o **[Manual de Uso Completo (com prints de tela)](docs/manual/MANUAL-WARDEN-DESK.md)**.  
🧭 **Para agentes e contribuidores:** siga a **[Metodologia de Trabalho & Princípio KISS](docs/METODOLOGIA.md)**.

## Pré-requisitos

- **Python 3.12+**
- **[uv](https://docs.astral.sh/uv/)** (gerenciador de ambiente e dependências)
- **FFmpeg** no `PATH` (necessário apenas para o script de preparação de áudio e geração de fixtures do spike)
- **Chrome ou Edge** desktop (≥ 1366×768)

## Como rodar (1 comando)

1. Instale as dependências:
   ```powershell
   uv sync
   ```
2. (Opcional) Copie `.env.example` para `.env` e ajuste `WARDEN_AUDIO_DIR` para a sua pasta local de áudios:
   ```powershell
   Copy-Item .env.example .env
   ```
3. Inicie o servidor local:
   ```powershell
   uv run warden-desk
   ```
   O servidor sobe em `http://127.0.0.1:8420` e abre o navegador automaticamente (use `--no-browser` ou `--reload` em desenvolvimento).
   A documentação OpenAPI fica disponível em `http://127.0.0.1:8420/docs`.

## Lint e Testes

```powershell
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

## Preparação e Normalização de Áudio (Curadoria do Kit)

Para normalizar o volume (NF9: −16 LUFS música/ambiente, −14 LUFS SFX), converter para **OGG Opus** (loops sem emenda) e gerar um rascunho de `library.yaml`:

```powershell
uv run python scripts/prepare_audio.py --input .\raw-audio --output .\audio-library --generate-manifest
```

## Spike Técnico de Áudio (M0)

```powershell
uv run python spikes/audio-spike/generate_fixtures.py
uv run python -m http.server 8421 --directory spikes/audio-spike
```
Abra `http://127.0.0.1:8421` no Chrome/Edge para executar os testes H1–H7.

## Documentação

- [PRD v2](docs/PRD-v2-warden-desk.md)
- [Visão Geral da Arquitetura & Grafo de Áudio](docs/architecture/overview.md)
- [ADRs 001–008](docs/architecture/adr/)
- [Modelo de Dados](docs/architecture/data-model.md)
- [Contrato da API](docs/architecture/api-contract.md)
- [Relatório do Spike de Áudio](docs/architecture/spike-audio.md)
