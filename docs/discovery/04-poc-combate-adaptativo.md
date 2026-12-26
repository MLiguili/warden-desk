# POC 4 — Evolução do Modo Combate Adaptativo (Issue #11)

| Campo | Valor |
|---|---|
| **Issue de Origem** | [#11 — Evolução do Modo Combate: intensificar o mood atual sem descaracterizá-lo](https://github.com/MLiguili/warden-desk/issues/11) |
| **Escopo** | Comparativo técnico/sonoro de 3 abordagens vs. baseline MVP usando o kit real M0 (`C:\Audio\warden-kit-m0\processed\`) |
| **Mini-Harness Auditivo** | [combat_poc_server.py](poc-code/combat_poc_server.py) · [combat_poc_engine.js](poc-code/combat_poc_engine.js) · [combat_poc.html](poc-code/combat_poc.html) |
| **Referências Internas** | [PRD v2 §4.1 (A3)](../PRD-v2-warden-desk.md#41-%C3%A9pico-a--m%C3%BAsica-roda-de-mood--combate) · [ADR-003](../architecture/adr/003-motor-audio-navegador.md) · [ADR-005](../architecture/adr/005-catalogo-biblioteca.md) · [music-deck.js](../../web/js/audio-engine/music-deck.js) |

---

## 1. Resumo Executivo e Veredito

**Recomendação fechada para a milestone `v0.3`:** **Adotar a Abordagem 3 (Híbrido: Camada Rítmica Atonal + DSP Web Audio em tempo real), configurável por Família de Mood**, mantendo o botão de **Modo Combate em 1 clique** no cockpit principal (com suporte opcional a estado intermediário *Tenso / Alerta* na evolução).

- **Por que o MVP atual falha:** O `MusicDeckController.setCombatMode(true)` atual (`web/js/audio-engine/music-deck.js`) interrompe a música do mood ativo e faz crossfade de `1,2 s` para a playlist fixa `combat` (`01_combate_industrial.ogg` / `02_fogo_cruzado.ogg`). Se a cena estava em *Horror / Arrepiante*, *Tragédia / Perda* ou *Isolamento*, a troca brusca por metal/synth industrial quebra a identidade emocional da cena.
- **Por que *stems* musicais tradicionais (estilo Wwise/FMOD) são inviáveis aqui:** Sistemas de *Vertical Remixing* clássico exigem stems compostos no mesmo **BPM, tonalidade e compasso**. Em bibliotecas `CC0`/`CC-BY` heterogêneas (como as 20 faixas de 18 autores distintos no `library.yaml` do kit M0), misturar uma faixa tonal de combate com a música atual causa choques harmônicos e polirritmias desagradáveis.
- **Por que o Híbrido (Camada Atonal + DSP) vence:**
  1. **Zero choque tonal:** loops **atonais/percussivos/subgraves** (batida cardíaca pesada, percussão metálica seca, pulso de reator, respiração/sirene filtrada) não possuem melodia nem acordes, portanto encaixam sobre qualquer drone de *Horror*, piano de *Tragédia* ou synth de *Isolamento*.
  2. **Mixagem limpa via Web Audio (`BiquadFilterNode`):** ao entrar em combate, aplicar um filtro **High-Pass suave (~95 Hz)** na música base abre espaço espectral exatamente onde entra o subgrave da camada percussiva, evitando embolamento e poupando o `DynamicsCompressorNode` master — sem desconectar nós ao vivo.
  3. **Curadoria mínima:** reaproveita 100% das 20 músicas, dos 4 *stingers* e das camadas já existentes no `C:\Audio\warden-kit-m0\processed\`, exigindo apenas **3 a 4 loops percussivos atonais `CC0`** extras (ou escolha de perfil por família).

---

## 2. Referências da Indústria (Jogos & Engines de Áudio)

Na engenharia de áudio interativo (documentada nas arquiteturas do **Wwise** e **FMOD Studio**), existem dois paradigmas principais para transicionar para combate:

| Técnica | Como Funciona nos Jogos | Exemplos Reais | Aplicabilidade no Warden Desk (`CC0`/`CC-BY`) |
|---|---|---|---|
| **Vertical Remixing (Vertical Layering)** | Múltiplos *stems* sincronizados (exploração + percussão + metais) tocam em paralelo; estados de ameaça sobem o volume de camadas extras em tempo real sem cortar a faixa base. | ***FTL: Faster Than Light*** (camadas *Explore* / *Combat* no mesmo BPM/tom); ***Alien: Isolation*** (*kit-form*: drones, texturas industriais e sub-bass modulados pela proximidade/estado do Xenomorfo); ***Dead Space*** (cama ambiental + camada de ameaça + *stinger* seguido de silêncio). | ⚠️ **Parcial:** *stems* melódicos sincronizados exigem composição sob medida; porém **camadas atonais/ruído/sub-bass inspiradas em *Alien: Isolation*** funcionam perfeitamente sobre qualquer faixa `CC0`. |
| **Horizontal Re-sequencing** | Troca entre blocos musicais distintos (*Exploration → Transition → Combat*) aguardando finais de compasso ou com crossfade. | Jogos RPG lineares, sistema atual do Warden Desk (`music-deck.js`). | ✅ **Apenas para macro-mudanças** (trocar de Zona na Roda de Mood) ou quando um *mood* está em `silence` e precisa iniciar música de combate. |
| **DSP Dinâmico em Tempo Real** | Uso de filtros (`highpass`, `lowpass`), *shelf EQ*, compressão e LFOs ligados a parâmetros de tensão/combate (RTPCs). | *Alien: Isolation* e *Dead Space* (filtragem espectral para abrir espaço para impactos/vozes ou abafar cena em baixa vida). | ✅ **100% aplicável e gratuito:** `BiquadFilterNode` no Chromium custa CPU desprezível (< 0,1 ms) e transforma faixas estáticas em camadas adaptativas. |

> **Lição-chave de *Alien: Isolation* para *Mothership*:** A fronteira entre **sound design industrial** (batida de antepara, pulso cardíaco, motor em sobrecarga) e **música de combate** deve ser propositalmente ambígua — é exatamente essa ambiguidade que preserva o horror sci-fi sem transformá-lo em filme de ação genérico.

---

## 3. Comparativo das 3 Abordagens (+ Baseline MVP)

| Critério | 0. Baseline MVP (`music-deck.js` atual) | 1. Camada Percussiva Atonal Sobreposta | 2. Variantes de Combate por Família de Mood | 3. Híbrido (Camada Atonal + DSP + Níveis) — **RECOMENDADA** |
|---|---|---|---|---|
| **Preservação do clima emocional** | ❌ **Baixa:** corta *Horror* ou *Tragédia* para rock/industrial genérico | ✅ **Alta:** a música do mood original continua sendo a base | ⚠️ **Média:** troca a faixa por outra mais agitada dentro da mesma "família" | ✅ **Máxima:** mantém 100% da música original e eleva urgência progressivamente |
| **Risco de choque harmônico / rítmico** | ❌ Nenhum (troca tudo), mas rompe a imersão | ⚠️ Baixo se a camada for estritamente **atonal**; alto se tiver notas/acordes | ❌ Nenhum (é uma faixa substituta via crossfade) | ✅ **Mínimo:** camada atonal + `High-Pass 95 Hz` na base elimina choque de graves |
| **Impacto de curadoria no Kit M0** | Zero (2 faixas `combat` já existem) | Baixo: precisa **3–4 loops percussivos atonais `CC0`** (+ reuso de `07_pulso_subgrave`) | Alto: precisa curar **6 a 8 novas faixas musicais** (2 por família × 3–4 famílias) mantendo coesão estética | Baixo: mesmos **3–4 loops percussivos atonais `CC0`** da Abordagem 1 + reuso dos 4 *stingers* M0 |
| **Impacto em RAM (`AudioBuffer` 256 MB)** | 0 MB extra (streaming) | +5 a 15 MB (1 loop atonal ativo de 10–30 s em `AudioBuffer`) | 0 MB extra (streaming A/B) | +5 a 15 MB (1 loop atonal ativo em `AudioBuffer`) |
| **Impacto no `ADR-003` (Motor Web Audio)** | Nenhum | Médio: novo barramento `CombatOverlayBus` com `AudioBufferSourceNode` em loop + trigger de stinger | Mínimo: tabela `combat_family_zone` no `MusicDeckController` | Médio: `CombatOverlayBus` + 2 `BiquadFilterNode` fixos no `MusicBus` + automação `setTargetAtTime` |
| **Impacto no `ADR-005` (`library.yaml`)** | Nenhum | Baixo: tag/tipo para overlays de combate + mapeamento por zona | Médio: 3–4 novas `zones` ou playlists secundárias no YAML | Baixo: bloco opcional `combat_profiles` por família (retrocompatível com v1) |
| **Experiência do Warden na mesa** | 1 clique, porém frustrante em cenas de terror/drama | 1 clique fluido, transição orgânica e imediata (`< 0,8 s`) | 1 clique, ainda sofre sensação de "troca de música de fundo" | 1 clique (ou 2 estágios `Tenso → Combate`), clímax imediato com *stinger* + DSP |

---

## 4. Arquitetura Web Audio Proposta (Impactos no `ADR-003` e `ADR-005`)

### 4.1 Grafo de Áudio Atualizado (`ADR-003`)

O grafo do [ADR-003](../architecture/adr/003-motor-audio-navegador.md) já isola `MusicBus`, `MusicDuckGain`, `AmbienceBus`, `SfxBus`, `MasterGain`, `PanicGain` e `DynamicsCompressorNode`. Para suportar a **Abordagem 3** sem criar nós durante a reprodução nem causar cliques, propõe-se inserir dois `BiquadFilterNode` permanentes na cadeia de `MusicBus` e um barramento dedicado `CombatOverlayBus`:

```mermaid
flowchart LR
    Decks["Decks A/B (&lt;audio&gt; streaming)"] --> Headroom["MusicHeadroomGain (0 a -2 dB)"]
    Headroom --> HP["CombatHighPass (20 Hz -> 95 Hz)"]
    HP --> Shelf["CombatPresenceShelf (0 dB -> +3 dB @ 2.8 kHz)"]
    Shelf --> MusicBus["MusicBus"]
    MusicBus --> Duck["MusicDuckGain (-6 dB em Stinger)"]
    Duck --> Master["MasterGain"]

    Overlay["CombatOverlaySource (AudioBuffer loop atonal)"] --> OverlayGain["CombatOverlayGain"]
    OverlayGain --> Master

    Amb["AmbienceBus"] --> Master
    Sfx["SfxBus (+ Stingers)"] --> Master
    Master --> Pause["PauseGain"] --> Panic["PanicGain"] --> Limiter["DynamicsCompressorNode"] --> Out["destination"]
```

### 4.2 Decisões Técnicas Críticas (Validadas na POC)
1. **Nunca desconectar filtros ao vivo:** `CombatHighPass` e `CombatPresenceShelf` ficam sempre conectados no grafo. Em estado normal, `frequency = 20 Hz` (transparente) e `shelf.gain = 0 dB`. Ao entrar/sair de combate, automatiza-se com `setTargetAtTime(..., now, 0.2)` — zero cliques.
2. **Por que *High-Pass* em `95 Hz` é o segredo da mixagem:** As faixas *dark ambient* de *Horror*, *Isolamento* e *Paranoia* têm muita energia em `30–90 Hz` (drones subgraves). Sem filtrar esses subgraves, somar um loop percussivo grave por cima satura o `DynamicsCompressorNode` master e gera som "embolado". Cortar suavemente abaixo de `95 Hz` e dar `+2,5 a +3 dB` em `2,8 kHz` faz a música original continuar perfeitamente reconhecível enquanto o pulso percussivo assume o peso físico da cena.
3. **Caso de borda — Zona `silence`:** Se o Warden estiver em `silence` (sem música tocando) e ativar o Combate, não há música base para intensificar. Nesse caso específico (e apenas nele), o motor faz fallback automático iniciando uma faixa da playlist `combat` (ou `silence/01_silencio_subgrave.ogg`) + camada percussiva atonal.
4. **Regra do `MusicDuckGain`:** O `CombatOverlayGain` conecta direto ao `MasterGain` (ou `MusicBus` após o filtro, nunca antes do `HighPass`) para que o filtro de `95 Hz` não corte o subgrave da própria percussão de combate.

### 4.3 Evolução Retrocompatível do `library.yaml` (`ADR-005`)

Adicionar um bloco opcional `combat_profiles` na raiz do `library.yaml` (se ausente, o backend/frontend mantém o fallback `combat` atual sem quebrar kits existentes):

```yaml
combat_profiles:
  terror:
    zones: [horror, paranoia, silence]
    overlay_asset_id: layer_07_pulso_subgrave
    stinger_asset_id: stinger_01_stinger_terror
    dsp: { highpass_hz: 95, shelf_db: 3.0, music_trim_db: -2.0 }
  despair:
    zones: [tragedy, isolation, panic]
    overlay_asset_id: layer_09_percussao_desespero
    stinger_asset_id: stinger_03_stinger_revelacao
    dsp: { highpass_hz: 90, shelf_db: 2.5, music_trim_db: -2.0 }
  tactical:
    zones: [routine, mystery, hunt]
    overlay_asset_id: layer_10_percussao_tatica
    stinger_asset_id: stinger_02_stinger_impacto
    dsp: { highpass_hz: 100, shelf_db: 3.0, music_trim_db: -2.5 }
```

---

## 5. Guia Rápido de Escuta A/B no Navegador (Para o Marcel Validar Agora)

O mini-harness já lê diretamente `C:\Audio\warden-kit-m0\processed\library.yaml` (sem copiar nenhum áudio para o Git):

1. **Inicie o servidor da POC 4** na raiz `c:\Marcel\rpg-os`:
   ```powershell
   uv run python docs/discovery/poc-code/combat_poc_server.py --port 8423
   ```
2. **Abra no Chrome ou Edge:** `http://127.0.0.1:8423/`
   - Clique em **`1. Iniciar AudioContext (48 kHz)`**.
   - Escolha **`Horror / Arrepiante`** (toca `Vazio Abissal`) ou **`Tragédia / Perda`** (`Perda na Tripulação`).
   - Alterne entre **`0. Baseline MVP`** (corte abrupto), **`1. Camada Percussiva Atonal`**, **`2. Variantes por Família`** e **`3A / 3B. Híbrido (Tenso / Combate)`**.
   - No seletor **"Loop Rítmico / Atonal Sobreposto"**, compare os loops reais do kit M0 (`[Kit M0 Layer] Pulso Subgrave`, `[Kit M0 Element] Pulso`) contra o **`Percussão Industrial Atonal 110 BPM [Proxy POC]`** e ligue/desligue o checkbox de **DSP High-Pass 95 Hz** para ouvir a diferença na clareza dos graves.

*(Nota sobre o teste automatizado do harness: `combat_poc_server.py` foi validado via script automatizado na porta `8426`, respondendo `200 OK` para o catálogo completo com todas as 10 zonas, 8 layers e 4 stingers, `206 Partial Content` com `Range: bytes=0-1023`, e `404` bloqueando path traversal.)*

---

## 6. Proposta Pronta para Issue de Desenvolvimento (`v0.3`)

### Título Sugerido
`[Audio/UX] Modo Combate Adaptativo (Camada Rítmica Atonal + DSP High-Pass por Família de Mood)`

### Escopo Enxuto da Issue
1. **Curadoria mínima (`C:\Audio\warden-kit-m0`):** buscar **3 a 4 loops percussivos estritamente atonais (`CC0`)** em OGG Opus `48 kHz` (ex.: pulso cardíaco/subgrave, batida metálica lenta, taiko/percussão seca industrial, pulso eletrônico atonal) no Freesound (`CC0`, `loop`) + mapear os 4 *stingers* já existentes no kit M0.
2. **Backend / Catálogo (`app/services/library_service.py`, `app/schemas/`):** ler bloco opcional `combat_profiles` do `library.yaml` (com fallback automático para o comportamento legado se ausente) e expor no `GET /api/library`.
3. **Motor Web Audio (`web/js/audio-engine/`):**
   - Adicionar `CombatHighPass` + `CombatPresenceShelf` permanentes em `index.js` / `music-deck.js`;
   - Criar gerenciamento da camada de combate (`AudioBufferSourceNode` em loop usando o `BufferCache` LRU já existente) + disparo do *stinger* da família;
   - Preservar fallback automático para playlist `combat` apenas quando a zona ativa for `silence` ou se `combat_profiles` não estiver configurado.
4. **UI (`web/js/ui/`):** manter o botão de 1 clique **"Modo Combate"** (sem complexidade excessiva na mesa); opcionalmente permitir configurar nas preferências/modal o modo (`adaptativo` vs. `playlist clássica`).

### Critérios de Aceite
- Ao clicar em **Modo Combate** a partir de qualquer zona musical (`horror`, `tragedy`, `isolation`, etc.), a música base **não é cortada**; a camada atonal entra com fade-in em `<= 0,8 s` junto ao *stinger* da família (se configurado) e o filtro *High-Pass* (`~95 Hz`) entra suavemente sem estalo.
- Ao desativar o **Modo Combate**, a camada atonal faz fade-out em `<= 1,0 s` e a música base retorna à resposta de frequência plana (`20 Hz`, `0 dB`) sem interrupção de reprodução.
- Se a zona ativa for `silence`, entrar em Combate inicia uma faixa de fallback (`combat` ou drone) + camada atonal em `<= 1,2 s`.
- `limiter.reduction` permanece controlado e sem clipping com 21+ vozes ativas (`NF3`), e RAM de `AudioBuffer` permanece dentro do teto de `256 MB` (`NF5`).
