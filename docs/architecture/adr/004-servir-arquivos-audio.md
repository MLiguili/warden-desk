# ADR-004: Servir Arquivos de Áudio e Formatos Recomendados

| Campo | Valor |
|---|---|
| **Status** | ✅ Aprovado |
| **Data** | 2026-12-08 |
| **Decisores** | Arquiteto de Software · PM |
| **Relacionados** | ADR-003, ADR-005, ADR-008 |

## Contexto

Os arquivos de áudio ficam **fora do repositório Git**, em uma pasta configurável (`WARDEN_AUDIO_DIR`). O navegador precisa consumir esses arquivos tanto via `fetch()` → `decodeAudioData()` (loops e SFX) quanto via streaming `<audio>` (música), exigindo suporte a *HTTP Range Requests*, cache eficiente para sessões longas e proteção estrita contra acesso indevido a arquivos do sistema operacional (*path traversal*).

## Opções Consideradas

1. **Rota dedicada `GET /api/media/{asset_id}` resolvendo pelo catálogo (sem expor caminhos de disco)**
   - O cliente nunca envia um caminho de arquivo; envia apenas o `asset_id` validado contra o catálogo em memória (`library.yaml`).
   - O backend resolve o caminho relativo contra `WARDEN_AUDIO_DIR`, valida com `Path.resolve().is_relative_to(base_dir)` e entrega via `FileResponse` do Starlette/FastAPI (que implementa nativamente `Accept-Ranges: bytes`, status `206 Partial Content`, `ETag` e `Last-Modified`).
2. **`StaticFiles` montado diretamente em `/media` apontando para `WARDEN_AUDIO_DIR`**
   - Mais simples, mas expõe a estrutura de diretórios do disco na URL, dificulta validação centralizada de assets ausentes e não permite mapear IDs estáveis caso o arquivo seja movido ou renomeado no manifest.

## Decisão

Adotar a **Opção 1**: endpoint dedicado **`GET /api/media/{asset_id}`** com resolução exclusiva via catálogo, suporte nativo a *Range Requests* e proteção dupla contra *path traversal*.

### Segurança (*Path Traversal*)
1. O parâmetro `{asset_id}` aceita apenas identificadores registrados no catálogo (`^[a-z0-9][a-z0-9_-]*$`).
2. Ao carregar o manifest, cada caminho relativo `file` é resolvido com `(audio_dir / rel_path).resolve()` e verificado via `resolved.is_relative_to(audio_dir.resolve())`. Qualquer tentativa de escapar da pasta raiz (`..`, symlinks externos, caminhos absolutos) marca o asset como inválido e nunca é servida.

### Streaming e Cache
- **Range Requests:** `starlette.responses.FileResponse` (usado pelo FastAPI) já suporta `Range: bytes=start-end` retornando `206 Partial Content` e `Content-Range`, essencial para seek e streaming suave de faixas musicais em `<audio>`.
- **Headers de Cache:** `Cache-Control: public, max-age=86400` + `ETag` + `Last-Modified` (fornecidos pelo `FileResponse`). Como o catálogo é local e muda raramente durante a sessão, o cache HTTP evita releituras desnecessárias após F5. Caso o arquivo seja editado no disco, o `ETag` muda automaticamente.

### Formatos de Áudio Recomendados
- **Formato padrão recomendado: OGG Opus (`.ogg` / `.opus`, 96–128 kbps para música/ambiente, 96 kbps para SFX).**
  - Suporte nativo excelente no Chrome e Edge desktop.
  - Melhor relação qualidade/tamanho (~50% menor que MP3 na mesma qualidade).
  - **Crítico para B6:** ao contrário do MP3 (que introduz *encoder delay* / padding de silêncio no início e fim, causando cliques/gaps em loops), o OGG Opus / OGG Vorbis preserva metadados de *pre-skip* e decodifica com precisão de sample no `decodeAudioData()` do Chromium.
- **Formatos aceitos (fallback):** `.ogg`, `.opus`, `.wav`, `.flac`, `.mp3`, `.m4a` — com aviso no validador caso um asset do tipo `ambience`, `variant`, `element` ou `layer` esteja em `.mp3` (risco de emenda audível no loop).

## Consequências

- **Positivas:** Elimina risco de *path traversal*; URLs estáveis por `asset_id` independentes da organização física das pastas; streaming fluido com `206 Partial Content`; loops sem artefatos de padding ao padronizar em OGG/Opus.
- **Negativas / Trade-offs:** Exige que o script de curadoria (`scripts/prepare_audio.py`) converta arquivos baixados em MP3/WAV para OGG Opus ao montar o kit.
