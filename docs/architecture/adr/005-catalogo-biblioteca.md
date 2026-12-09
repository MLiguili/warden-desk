# ADR-005: Catálogo da Biblioteca de Áudio

| Campo | Valor |
|---|---|
| **Status** | ✅ Aprovado |
| **Data** | 2026-12-08 |
| **Decisores** | Arquiteto de Software · PM |
| **Relacionados** | ADR-002, ADR-004, ADR-008 |

## Contexto

O Warden Desk consome áudios gratuitos/CC fora do Git e exige metadados obrigatórios (tipo, zona/categoria, tags, **autor, fonte URL, licença**) para gerar a tela de Créditos (E3) e validar arquivos ausentes ou corrompidos ao iniciar sem travar o app (E4). Além disso, o usuário pode favoritar ambientes e SFX durante o uso (B1, C2).

## Opções Consideradas

1. **Híbrido: Manifest declarativo (`library.yaml`) como fonte da verdade dos assets + SQLite para preferências do usuário (`favoritos`)**
   - `library.yaml` fica dentro da pasta de áudio configurável (`WARDEN_AUDIO_DIR/library.yaml`), junto aos arquivos.
   - O backend carrega e valida o YAML na inicialização (e sob demanda via `POST /api/library/reload`), mantendo um índice em memória.
   - Favoritos (`is_favorite`) e referências em presets ficam no SQLite referenciando o `asset_id` / `environment_id` estável.
2. **Apenas manifest YAML (incluindo favoritos editados no YAML)**
   - Reescrever YAML a partir do app destrói comentários e formatação manual do usuário.
3. **Tudo cadastrado no banco SQLite via UI desde a M1**
   - Exige construir telas completas de cadastro/upload antes de ter o Sound Manager tocando na M1, atrasando o valor principal.

## Decisão

Adotar a **Opção 1 (Modelo Híbrido)**: **`library.yaml` declarativo como fonte da verdade do catálogo** + **SQLite apenas para preferências mutáveis (favoritos)** e presets.

### Estrutura do `library.yaml`
O arquivo fica na raiz de `WARDEN_AUDIO_DIR` (ex.: `C:\Audio\warden-kit\library.yaml`) e declara:
- `schema_version: 1`
- `zones`: metadados das 9 zonas de mood + zona especial `combat` (id, nome, cor/token, ordem na roda).
- `environments`: definição de cada Ambiente (id, nome, categoria, ícone, variantes `normal`/`emergency`/`no_power` apontando para `asset_id`, e até 5 `elements` apontando para `asset_id`).
- `assets`: lista completa de `AudioAsset` (`id`, `title`, `file`, `type`, `zone_id` ou `category`, `tags`, `loop_start`, `loop_end`, `credit: { author, source_url, license }`).

### Sincronização Pasta ↔ Catálogo e Validação (E4)
- **Ao iniciar o backend (lifespan)** e ao chamar `POST /api/library/reload`:
  1. Faz parse do `library.yaml` com Pydantic. Se o arquivo não existir, inicia em modo degradado com aviso claro (sem crash).
  2. Para cada asset, verifica: (a) segurança do caminho (ADR-004), (b) existência física no disco, (c) tamanho > 0 bytes, (d) extensão suportada, (e) aviso se loop estiver em `.mp3`, (f) presença de campos obrigatórios de licença (`author`, `license`).
  3. Escaneia a pasta em busca de arquivos de áudio **órfãos** (presentes no disco mas ausentes no `library.yaml`) para ajudar na curadoria.
  4. Expõe o diagnóstico completo em `GET /api/library/validation`, indicando `status: "ok" | "warning" | "error"` por asset.
- **Resiliência:** assets ausentes são marcados como `available: false` no JSON da biblioteca. A UI os exibe com estado "asset ausente" (E6 do Designer) e o motor ignora-os ao sortear faixas de playlist.

## Consequências

- **Positivas:** O kit de áudio + `library.yaml` forma um pacote portátil fácil de editar em texto, versionar separadamente ou gerar com `scripts/prepare_audio.py`; zero bloqueio de UI de cadastro na M1; favoritos do usuário sobrevivem a atualizações do YAML.
- **Negativas / Trade-offs:** Renomear um `id` manualmente no YAML pode deixar uma referência órfã em um Preset salvo no SQLite (tratado graciosamente pela validação com fallback seguro).
