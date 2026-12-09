# POC 3 — Pipeline Ponta a Ponta com Áudio Real (Mini-Kit *Mothership*)

| Campo | Valor |
|---|---|
| **Projeto** | Warden Desk (*Mothership RPG* — cockpit local em `localhost`) |
| **Escopo** | Coleta automatizada sem login, processamento via `scripts/prepare_audio.py`, validação DSP em OGG Opus 48 kHz e guia de escuta real no `spikes/audio-spike/` |
| **Pasta de Áudios (fora do Git)** | `C:\Audio\warden-poc-kit\raw\` → `C:\Audio\warden-poc-kit\processed\` (e `loop-test\`) |
| **Protótipos em `poc-code/`** | [fetch_sample_kit.py](poc-code/fetch_sample_kit.py) · [inspect_processed_kit.py](poc-code/inspect_processed_kit.py) · [serve_poc_spike.py](poc-code/serve_poc_spike.py) |

---

## 1. Resumo Executivo da POC 3

**Veredito: O pipeline ponta a ponta funciona de ponta a ponta em menos de 40 segundos para um mini-kit de 7 áudios reais**, validando a arquitetura de curadoria externa (`WARDEN_AUDIO_DIR`) + FFmpeg `loudnorm` em OGG Opus `48 kHz` + geração de `library.yaml`.

Entretanto, o teste com **áudio real** expôs **4 lacunas práticas** que não apareciam nas fixtures sintéticas e precisam entrar no backlog de melhoria do `scripts/prepare_audio.py`:
1. **Silêncio residual na entrada de SFX viola NF1 (< 50 ms):** `sfx/01_signal_b_wav.ogg` manteve **95,3 ms** de silêncio inicial vindo do MP3 de origem — mesmo com disparo instantâneo no Web Audio, o jogador ouviria quase 100 ms de atraso sem aparo automático (`--trim-silence`).
2. **Desvio e *overshoot* de True Peak no `loudnorm` para SFX curtos (< 3 s) e `libopus`:** `sfx/02_door_slam_2_wav.ogg` (1,41 s) caiu para **−15,67 LUFS** (alvo −14,0 LUFS) e atingiu **+0,18 dBTP** pós-codificação Opus; 3 faixas de −16 LUFS também ultrapassaram levemente `-1.5 dBTP` (entre `-1.06` e `-0.46 dBTP`).
3. **Armadilhas reais de FFmpeg no corte de loops:** O filtro ingênuo `silenceremove=stop_periods=-1` e `atrim` + `acrossfade` sobre o mesmo stream `[0:a]` geram arquivo vazio (`135 bytes`) em builds atuais do FFmpeg. A receita segura validada nesta POC usa `areverse,silenceremove=start_periods=1,areverse` em WAV intermediário + **2 inputs** com `asetpts=PTS-STARTPTS`.
4. **Catálogo `library.yaml` ainda não importa metadados de proveniência nem TASL completo:** O `ManifestDraftBuilder` preenche `TODO` nos créditos, omite `license_url`, `modified` e `gain_db`, e fixa `zone_id: paranoia` em todas as músicas.

---

## 2. Mini-Kit Real Coletado (7 Arquivos, Sem Login/API Key)

Coletado via [fetch_sample_kit.py](poc-code/fetch_sample_kit.py) usando **Openverse API v1** (`license=cc0,by`, índice Freesound) e **Internet Archive API** (*NASA Audio Collection* — Domínio Público), sem exigir login nem `FREESOUND_API_KEY` (embora o script já aceite `FREESOUND_API_KEY` via variável de ambiente quando configurada).

| Cat. | Arquivo Processado (`C:\Audio\warden-poc-kit\processed\`) | Fonte / Provedor | URL Real da Fonte | Autor | Licença | Dur. (s) | Bruto (KB) | OGG Opus (KB) | Economia Disco | Loudness Antes → Depois | True Peak Pós (dBTP) | RAM AudioBuffer (MB) |
|---|---|---|---:|---|---|---:|---:|---:|---:|---|---:|---:|
| `music` | `music/01_drone_space_wind_scifi_wav.ogg` | Openverse (Freesound) | https://freesound.org/people/ztitchez/sounds/370754 | `ztitchez` | `CC-BY 4.0` | 76,31 | 1 617,8 | 1 165,5 | **28,0%** | −33,70 → **−16,00 LUFS** | −0,98 | 27,94 *(0 em streaming)* |
| `music` | `music/02_scaryscape_voicestringcalling_wav.ogg` | Openverse (Freesound) | https://freesound.org/people/suonho/sounds/58962 | `suonho` | `CC-BY 4.0` | 86,31 | 1 911,6 | 1 719,6 | **10,0%** | −16,43 → **−16,09 LUFS** | −0,46 | 31,61 *(0 em streaming)* |
| `ambience` | `ambience/01_machine_hum_3_wav.ogg` | Openverse (Freesound) | https://freesound.org/people/duckduckpony/sounds/130518 | `duckduckpony` | `CC-BY 4.0` | 76,21 | 1 690,0 | 1 117,6 | **33,9%** | −23,35 → **−15,99 LUFS** | −3,85 | 27,91 |
| `elements` | `elements/01_radio_static_noise_2_loop.ogg` | Openverse (Freesound) | https://freesound.org/people/Jay_You/sounds/384091 | `Jay_You` | `CC-BY 4.0` | 24,01 | 548,6 | 259,7 | **52,7%** | −21,64 → **−15,96 LUFS** | −6,06 | 8,79 |
| `layers` | `layers/01_apollo_16.ogg` | Internet Archive (NASA) | https://archive.org/details/Apollo16 | `John Stoll / NASA` | `Public Domain (NASA)` | 140,91 | 1 616,9 | 2 022,5 | −25,1% *(Vorbis→Opus 128k)* | −18,36 → **−15,98 LUFS** | −1,06 | 51,60 |
| `sfx` | `sfx/01_signal_b_wav.ogg` | Openverse (Freesound) | https://freesound.org/people/ERH/sounds/36170 | `ERH` | `CC-BY 4.0` | 11,21 | 244,7 | 167,0 | **31,7%** | −30,56 → **−14,07 LUFS** | −2,97 | 4,10 |
| `sfx` | `sfx/02_door_slam_2_wav.ogg` | Openverse (Freesound) | https://freesound.org/people/bennstir/sounds/80929 | `bennstir` | `CC-BY 4.0` | 1,41 | 32,5 | 11,7 | **64,1%** | −14,82 → **−15,67 LUFS** | **+0,18** | 0,52 |
| **Total** | **7 arquivos reais** | — | — | — | — | **416,37 s** | **7 662,1 KB** | **6 463,6 KB** | **15,6%** | — | — | **152,47 MB** *(ou **92,92 MB** c/ música em streaming)* |

> **Nota de curadoria observada:** Pela Openverse API sem chave, as URLs do Freesound apontam para os previews `-hq.mp3` (~160–192 kbps). Isso foi propositalmente útil na POC porque testou o pior cenário (origem em MP3 re-encodada para OGG Opus), além do `.ogg` Vorbis real da NASA (`Apollo 16`). Com `FREESOUND_API_KEY` + OAuth2 ou downloads manuais/Sonniss em WAV, a economia de disco será muito maior (~75–90%) e não haverá padding de MP3 na fonte.

---

## 3. Resultado da Execução do `scripts/prepare_audio.py`

### 3.1 Comando e Desempenho
```powershell
uv run python scripts/prepare_audio.py -i "C:\Audio\warden-poc-kit\raw" -o "C:\Audio\warden-poc-kit\processed" --generate-manifest
```
- **Resultado:** Exit code `0` — todos os **7 arquivos** processados sem erro em **38,62 s** (~5,5 s por arquivo incluindo dois passes do FFmpeg + `ffprobe`).
- **O que funcionou de primeira:**
  - Inferência automática de `type` pelas subpastas (`music/`, `ambience/`, `elements/`, `layers/`, `sfx/`).
  - Conversão uniforme para `libopus` a `48000 Hz` estéreo (100% dos 7 arquivos saíram em `opus`, `48000 Hz`).
  - Convergência excelente do `loudnorm` em 2 passes para todas as faixas com duração `>= 10 s` (erro de apenas `0,00` a `0,09 LU`).
  - Preservação estrutural do `library.yaml` com as 10 `zones` padrão do PRD §4.1.

### 3.2 Gaps e Problemas Encontrados na Prática
1. **Desvio em SFX curto (`1,41 s`):** `sfx/02_door_slam_2_wav.ogg` tinha `raw_lufs = -14.82` e `raw_tp = -0.10 dBTP`. Ao tentar normalizar em modo linear para `−14,0 LUFS / −1,0 dBTP`, o FFmpeg precisou evitar clipping, derrubou a saída para **`−15,67 LUFS`** e o encoder `libopus` ainda gerou **+0,18 dBTP** de *inter-sample peak overshoot*.
2. **Silêncio de ponta não removido:** `sfx/01_signal_b_wav.ogg` saiu com **`95,3 ms` de silêncio inicial** e `sfx/02` com `462,6 ms` de cauda silenciosa; `music/01` saiu com **`0,58 s` inicial e `3,02 s` final**. Para um SFX, `95,3 ms` de silêncio antes do transiente quebra o requisito **NF1 (< 50 ms)**.
3. **`layers/01_apollo_16.ogg` cresceu de tamanho (−25,1%):** O arquivo original da NASA já era um `.ogg` Vorbis de bitrate baixo (~94 kbps); re-encodar em `128k` Opus aumentou de `1,62 MB` para `2,02 MB` sem ganho de qualidade.
4. **Avaliação do `library.yaml` gerado contra `ADR-005` + TASL CC-BY 4.0:**
   - **Presente:** `schema_version`, `zones`, `environments: []`, `assets` com `id`, `title`, `file`, `type`, `duration_sec`, `loudness_lufs`, `credit { author, source_url, license }`, `zone_id`, `category`, `duck_music`.
   - **Faltando / Frágil:**
     - Todos os créditos saem como `'TODO: preencher ...'`, ignorando o `sources_metadata.json` se existir na pasta `raw/`.
     - Faltam os campos TASL obrigatórios na **CC-BY 4.0 §3(a)2** identificados na POC 1: `credit.license_url`, `credit.modified: true` e `credit.modification_note` (todo arquivo processado pelo script sofreu normalização + transcodificação).
     - Falta `gain_db` opcional por asset (POC 2).
     - `loudness_lufs` grava o *target* (`-14.0`) em vez do valor real pós-encode (`-15.67`).
     - Todas as faixas `music` recebem `zone_id: paranoia` fixo (não lê subpastas como `music/horror/` ou `music/combat/`).
     - `title` herda ruído de arquivo (`"01 Machine Hum 3 Wav"`).

---

## 4. Validação Técnica DSP (48 kHz, Silêncios, Memória e Emenda de Loop)

Medida por [inspect_processed_kit.py](poc-code/inspect_processed_kit.py) sobre os `.ogg` reais em `C:\Audio\warden-poc-kit\processed\`:

### 4.1 Teste de Emenda em Loops Reais (`before` vs. `after tail-to-head 2,0 s`)
| Asset Analisado | Versão | Duração (s) | Silêncio Início / Fim | Salto Interno Máx. (`Δ`) | Salto na Emenda (`Δ`) | Razão Emenda / Interno | RMS na Emenda (dB) | Risco de Clique? |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `ambience/01_machine_hum_3_wav.ogg` | Pós `prepare_audio.py` | 76,211 | `0,0 s` / `0,0 s` | `0,04472` | `0,07509` | `1,68×` | `−13,98` | ✅ Não |
| `ambience/01_machine_hum_3_wav.ogg` | **Com `tail-to-head` (2 s)** | 74,211 | `0,0 s` / `0,0 s` | `0,03306` | **`0,06165`** | `1,86×` | `−17,02` | ✅ Não (reduziu salto bruto) |
| `elements/01_radio_static_noise_2_loop.ogg` | Pós `prepare_audio.py` | 24,006 | `0,0 s` / `0,0 s` | `0,11092` | `0,08971` | `0,81×` | `−18,73` | ✅ Não |
| `elements/01_radio_static_noise_2_loop.ogg` | **Com `tail-to-head` (2 s)** | 22,006 | `0,0 s` / `0,0 s` | `0,08687` | `0,10434` | `1,20×` | `−15,65` | ✅ Não |

### 4.2 Achado Crítico de FFmpeg para a Flag `--loop-crossfade`
Durante o experimento em `C:\Audio\warden-poc-kit\loop-test\`, **duas armadilhas reais do FFmpeg** falharam silenciosamente gerando um `.ogg` corrompido de **135 bytes**:
1. **`silenceremove=...:stop_periods=-1`** pode truncar áudio contínuo ou cortar pausas internas em faixas *dark ambient*. **Solução segura:** usar inversão dupla `silenceremove=start_periods=1:start_threshold=-55dB,areverse,silenceremove=start_periods=1:start_threshold=-55dB,areverse`.
2. **`atrim` + `acrossfade` sobre um único `[0:a]`** causa *deadlock* de frames no grafo (`No filtered frames for output stream`), e se o trecho `[tail]` cortado do Opus ficar `1 ms` menor que `d` por arredondamento de frame (`20 ms`), `acrossfade` falha em silêncio. **Solução segura:** decodificar primeiro para WAV PCM temporário, calcular `body_end = dur - crossfade - 0.05` e passar **2 inputs separados** (`-ss 0 -t body_end -i tmp.wav -ss body_end -i tmp.wav`) com `asetpts=PTS-STARTPTS`.

### 4.3 Validação do Servidor de Escuta Local (`serve_poc_spike.py`)
Teste automatizado executado em `127.0.0.1:8425`:
- `/index.html`, `/spike-engine.js`, `/dsp-validator.js` e todas as 7 rotas `/fixtures/*.ogg` responderam **`200 OK`** com `Content-Type: audio/ogg` e `Accept-Ranges: bytes`.
- Requisição parcial `Range: bytes=0-1023` em `/fixtures/music_a.ogg` retornou **`206 Partial Content`** com `Content-Range: bytes 0-1023/1193431` (`1024` bytes), comprovando streaming compatível com os decks A/B `<audio>` do Chrome/Edge.

---

## 5. Recomendações Priorizadas para o Tech Lead (`scripts/prepare_audio.py`)

| Prioridade | Melhoria | Motivação Empírica (POC 3) |
|---|---|---|
| **P0** | Adicionar `--trim-silence` (habilitado por padrão para `sfx` e `stinger`) usando `areverse,silenceremove=start_periods=1,areverse` | Elimina silêncios iniciais como os **`95,3 ms`** de `sfx/01_signal_b_wav.ogg` que quebram NF1 (`< 50 ms`). |
| **P0** | Baixar o teto de True Peak no `loudnorm` de `-1.0/-1.5` para **`-2.0 dBTP`** e tratar SFX `< 3 s` (ex.: `apad=pad_dur=3` antes da medição ou normalização de pico) | Evita *inter-sample overshoot* pós-`libopus` (`+0.18 dBTP` visto em `sfx/02`) e desvio de loudness em clipes curtos. |
| **P1** | Adicionar **`-vn`** ao comando FFmpeg (já recomendado na POC 1, ausente em `prepare_audio.py` linhas 194–204 e 266–285) | Impede erro caso um MP3 baixado contenha capa de álbum embutida como stream de vídeo. |
| **P1** | Adicionar flag opcional **`--loop-crossfade <seg>`** para `ambience`/`variant`/`element`/`layer` usando WAV PCM intermediário + 2 inputs | Permite transformar gravações contínuas que não vieram cortadas para loop perfeito sem cair no deadlock do `atrim`/`acrossfade`. |
| **P1** | Evoluir `ManifestDraftBuilder`: ler sidecar opcional `sources_metadata.json`, emitir `credit.license_url`, `credit.modified: true`, `credit.modification_note` e `gain_db: 0.0`, inferir `zone_id` por subpasta `music/<zona>/` e medir LUFS real pós-encode | Garante conformidade TASL CC-BY 4.0 (`ADR-005`) e reduz edição manual na montagem dos 55 arquivos da M0. |
| **P2** | Para `layers`/`ambience` já em `.ogg`/`.opus`, limitar bitrate ao da fonte (ou `--bitrate`) quando menor que `128k` | Evita inflar arquivos de voz/rádio antigos (caso NASA `Apollo 16`, que subiu 25% em disco). |

---

## 6. Guia Rápido (2 Passos) para o Teste Auditivo Local no Navegador

Os arquivos reais já estão processados em `C:\Audio\warden-poc-kit\processed\` (fora do Git). Para ouvi-los no próprio harness do Spike do Arquiteto:

1. **Subir o servidor local da POC 3** (na raiz `c:\Marcel\rpg-os`):
   ```powershell
   uv run python docs/discovery/poc-code/serve_poc_spike.py --port 8422
   ```
   *(Mapeia `music_a` e `music_b` para as 2 músicas reais, `ambience_a` para o loop com crossfade 2 s, `ambience_b` para o loop sem crossfade, `element_loop` para a estática de rádio, `layer_loop` para o áudio real da NASA Apollo 16 e `sfx_ping` para o `door_slam`.)*

2. **Abrir no Chrome ou Edge:**
   - Acesse `http://127.0.0.1:8422/`
   - Clique em **`1. Iniciar AudioContext`** e depois teste na ordem:
     - **`H1: Crossfade Equal-Power (3s)`** → ouça a transição real entre *drone space wind* e *scaryscape*.
     - **`H2: Loop Sem Emenda (10x)`** → escute o *Machine Hum* tratado em loop contínuo sem clique/gap.
     - **`H3: Latência SFX`**, **`H4: Polifonia (21 vozes)`**, **`H5: Panic Mute`** e **`Rodar Validação DSP (H1/H2/H4/H5)`** para ver as métricas PCM reais do navegador.

### Nota para a Curadoria da M0 (55 arquivos)
O protótipo [fetch_sample_kit.py](poc-code/fetch_sample_kit.py) também suporta busca direta no **Freesound API v2** quando você definir sua chave gratuita no terminal antes de rodar:
```powershell
$env:FREESOUND_API_KEY="sua_chave_aqui"
uv run python docs/discovery/poc-code/fetch_sample_kit.py -o "C:\Audio\warden-kit-m0\raw"
```
