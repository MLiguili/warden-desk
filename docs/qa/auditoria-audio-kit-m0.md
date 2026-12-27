# Auditoria Completa de Áudio — Kit M0 (`125` ativos)

| Campo | Valor |
|---|---|
| **Commit avaliado** | `main` (`1bc6da6`) |
| **Diretório auditado** | `C:\Audio\warden-kit-m0\processed` (`125` ativos em `library.yaml`) |
| **Ferramentas** | `ffprobe` / `ffmpeg` (`volumedetect`, `silencedetect`, análise por bandas) + Google Chrome `159.0.8154.113` via Playwright |
| **Data** | 2026-12-26 |

---

## 1. Resumo Executivo

- **Integridade técnica (`125 / 125` PASS):** Todos os `125` ativos existem no disco, abrem sem erro no `ffprobe` (`opus`, `48 kHz`, estéreo), respondem `HTTP 200` e `Range 206` em `/api/media/{id}`, decodificam via `AudioContext.decodeAudioData` no Chrome com `peak > 0`, e todos os **`39` pads** (`35` SFX + `4` Stingers) disparam na UI com atualização de `ÚLTIMO:` e **`0` erros de console, `pageerror`, `engine:assetError` ou HTTP `>= 400`**.
- **Causa raiz de `Estrondo Distante` (`sfx_14_estrondo_distante`):** **Problema acústico/espectral no arquivo de áudio**, não de código ou catálogo. O som concentra praticamente toda a energia abaixo de `100 Hz` (e principalmente `< 60 Hz`), caindo **−21,4 dB nos médios (`250–2000 Hz`)** e **−57,5 dB nos agudos (`> 2000 Hz`)**, o que o torna praticamente **inaudível em alto-falantes de notebook/mesa** sob música e ambiente ativos.

---

## 2. Diagnóstico Detalhado: `Estrondo Distante` (`sfx_14_estrondo_distante`)

| Camada | Verificação | Resultado |
|---|---|---|
| **Arquivo & Manifesto** | `sfx/14_estrondo_distante.ogg` (`30.114 bytes`, `48 kHz` estéreo, `2.848 s`, `gain_db: 0.0`) | `OK` |
| **HTTP & Chrome `decodeAudioData`** | `GET /api/media/sfx_14_estrondo_distante` (`200`/`206`), `decodeAudioData` (`2.841 s`, `peak: 0.8393`, `rmsDb: -19.4`) | `OK` |
| **UI & Motor (`SfxPoolController`)** | Clique no pad #13 (`[data-asset-id="sfx_14_estrondo_distante"]`) → `.is-triggered` aplicado, `ÚLTIMO: ESTRONDO DISTANTE`, `0` erros | `OK` |
| **Espectro de Frequências (`ffmpeg`)** | `< 60 Hz`: `mean -21.2 dB` (`max -3.5 dB`) · `< 100 Hz`: `mean -20.0 dB` (`max -2.4 dB`) · `100–250 Hz`: `mean -28.5 dB` (`max -9.7 dB`) · **`250–2000 Hz`: `mean -41.4 dB` (`max -21.6 dB`)** · **`> 2000 Hz`: `mean -77.5 dB` (`max -53.2 dB`)** | **`SUBBASS_ONLY_RISK`** |
| **Silêncios** | `0 ms` inicial; últimos `0.632 s` (`2.209 → 2.841 s`, `22.2%`) abaixo de `-40 dB` | Atenção |

**Conclusão da causa raiz:** Em caixas de som de notebook (cuja resposta útil começa tipicamente em `100–150 Hz`) ou fones sem reforço de subgrave, a porção audível (`> 250 Hz`) do `sfx_14_estrondo_distante` toca a `-41.4 dB` médios (ainda reduzida em `~-3.1 dB` com `sfx = 0.85` na curva perceptual `v^2.2`), sendo completamente mascarada por música e ambiente. **Recomendação:** substituir o arquivo fonte ou aplicar saturação/excitação harmônica + corte da cauda silenciosa (ou adicionar camada médio-grave de impacto/casco) via `prepare_audio.py`.

---

## 3. Lista de Ativos com Anomalias Acústicas / Curadoria (`ffmpeg`)

*(Classificação: **0 erros de código/catálogo**, todos os apontamentos abaixo são **de arquivo de áudio**.)*

### 3.1 SFX com silêncio inicial > 50 ms (atraso perceptível ao clicar)

| ID | Título | Silêncio Inicial | Duração | Ação sugerida |
|---|---|---|---|---|
| `sfx_08_rugido_criatura` | Rugido Alienígena | **`510.3 ms`** | `2.497 s` | Aparar com `--trim-silence` |
| `sfx_07_alerta_despressurizacao` | Alerta de Despressurização | **`230.5 ms`** | `10.045 s` | Aparar com `--trim-silence` |
| `sfx_23_passos_rastejantes` | Passos Rastejantes | **`77.0 ms`** | `5.806 s` | Aparar com `--trim-silence` |

### 3.2 SFX / Stingers muito graves, muito curtos ou de média baixa

| ID | Título | Duração | `mean_db` | `sub (<100Hz)` | `mids (250–2k)` | `highs (>2k)` | Observação |
|---|---|---|---|---|---|---|---|
| `sfx_14_estrondo_distante` | Estrondo Distante | `2.848 s` | `-19.4` | `-20.0 dB` | **`-41.4 dB`** | **`-77.5 dB`** | **Quase só subgrave (causa do bug reportado)** |
| `sfx_11_batimento_cardiaco` | Batimento Cardíaco | **`0.343 s`** | `-11.5` | `-11.9 dB` | `-37.0 dB` | `-72.9 dB` | Muito curto (1 batida) e subgrave dominante |
| `sfx_18_falha_energia` | Queda de Energia (Shutdown) | `4.190 s` | `-14.5` | `-15.5 dB` | `-33.9 dB` | `-69.2 dB` | Forte em subgrave; médios suaves |
| `stinger_03_stinger_revelacao` | Stinger Subgrave (Revelação) | `7.006 s` | `-16.8` | `-17.9 dB` | `-34.7 dB` | `-69.9 dB` | Intencionalmente subgrave, mas discreto em caixas pequenas |
| `sfx_03_curto_circuito` | Curto-Circuito / Faísca | `1.341 s` | **`-31.6`** | `-53.5 dB` | `-45.2 dB` | `-31.9 dB` | Média baixa (pico `-3.5 dB` só em agudos) |
| `sfx_22_ricochete_metal` | Ricochete no Casco | `2.106 s` | **`-30.2`** | `-51.3 dB` | `-35.4 dB` | `-32.1 dB` | `59.2%` de silêncio + média baixa |
| `sfx_15_queda_destrocos` | Queda de Destroços | `2.115 s` | **`-30.0`** | `-53.1 dB` | `-33.3 dB` | `-33.2 dB` | Média baixa (pico `-2.2 dB`) |

### 3.3 Loops (`music` / `ambience` / `variant` / `layer`) com silêncio longo no início ou fim

*(Loops com silêncio inicial/final geram "buracos" ou atraso audível ao iniciar ou repetir.)*

| ID | Tipo | Duração | Silêncio Inicial | `silence_ratio` | Observação |
|---|---|---|---|---|---|
| `music_02_orbita_morta` | `music` | `127.71 s` | **`12.55 s`** | `27.6%` | `12.55 s` mudo no início + `21.14 s` mudo no final |
| `variant_01_cargueiro_emergencia` | `variant` | `86.90 s` | **`1.61 s`** | **`30.5%`** | `23.66 s` finais abaixo de `-40 dB` (gap grande no loop) |
| `music_01_vazio_abissal` | `music` | `32.91 s` | **`5.43 s`** | `16.5%` | Entrada muito lenta (`5.4 s` em silêncio) |
| `music_01_desconfianca_fria` | `music` | `81.31 s` | **`4.30 s`** | `6.0%` | Entrada lenta (`4.3 s` em silêncio) |
| `ambience_01_cargueiro_normal` | `ambience` | `90.01 s` | **`3.48 s`** | `4.0%` | `3.5 s` silencioso no início |
| `layer_08_interferencia_em` | `layer` | `52.01 s` | **`2.12 s`** | `5.0%` | `2.1 s` silencioso no início |
| `music_km_interloper` | `music` | `262.71 s` | **`2.06 s`** | `3.2%` | `2.1 s` silencioso no início |
| `music_km_ghostpocalypse_6_crossing_the_threshold` | `music` | `108.61 s` | **`1.23 s`** | `6.7%` | `1.2 s` silencioso no início |
| `variant_06_derelict_silencio` | `variant` | `84.88 s` | **`0.95 s`** | `5.9%` | `0.95 s` silencioso no início |
| `element_16_monitor_cardiaco` | `element` | `61.91 s` | `0.0 s` | `54.0%` | Pulsos espaçados (esperado para monitor cardíaco) |
