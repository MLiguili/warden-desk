# Guia de Curadoria Pro — Upgrade Sonoro do Warden Desk (Issue #12)

Este guia reúne as **4 fontes de qualidade de estúdio** escolhidas para turbinar o kit do *Mothership* (hoje com 108 arquivos da Openverse), já mapeadas para a estrutura de `inbox/` que o **`scripts/import_drop.py` (Issue #13)** vai ingerir automaticamente no `C:\Audio\warden-kit-m0\processed\library.yaml`.

---

## 1. Estrutura da Pasta de Entrada (`inbox/`)

Crie a pasta `C:\Audio\warden-kit-m0\inbox\` (fora do Git) e jogue os arquivos baixados na subpasta correspondente ao destino:

```text
C:\Audio\warden-kit-m0\inbox\
├── music\
│   ├── routine\       # Rotina / Operação
│   ├── mystery\       # Mistério / Investigação
│   ├── hunt\          # Caçada / Tenso
│   ├── panic\         # Pânico / Crise
│   ├── horror\        # Horror / Arrepiante
│   ├── tragedy\       # Tragédia / Perda
│   ├── isolation\     # Isolamento / Vazio
│   ├── paranoia\      # Paranoia
│   └── combat\        # Combate
├── ambience\          # Novos ambientes base (podados p/ <= 90 s no import)
├── elements\          # Loops contextuais (ventilação, vapor, monitor...)
├── layers\            # Camadas livres (rádio, EVA, chuva ácida...)
├── sfx\
│   ├── ship_mech\     # Nave / Mecânica
│   ├── alert_combat\  # Alerta / Combate
│   ├── creature_horror\ # Criatura / Terror
│   ├── human\         # Humano
│   └── ambience\      # Ambiente / Clima
└── stingers\          # Stingers de impacto / terror
```

---

## 2. Mapa das 4 Fontes Pro (Links, Faixas Recomendadas e Licenças)

### Fonte 1 — Tabletop Audio (Ambientes Sci-Fi/Horror de 10 min)
- **Site:** https://tabletopaudio.com/ (filtrar categoria **Sci-Fi** / **Sci-Fi Music**)
- **Licença:** Uso pessoal offline liberado (`CC BY-NC-ND 4.0` — **não redistribuir** em pacotes públicos).
- **Flag no import:** `--source tabletop-audio`
- **Faixas prioritárias para *Mothership*:**

| Faixa no Tabletop Audio | Clima | Onde jogar na `inbox/` |
|---|---|---|
| **Nostromo** | Cargueiro espacial claustrofóbico (homenagem direta a *Alien*) | `inbox/ambience/` |
| **Derelict Freighter** | Nave abandonada, energia falhando, metal rangendo | `inbox/ambience/` |
| **Star Freighter** | Nave de carga em operação normal | `inbox/ambience/` |
| **Starship Bridge** | Ponte de comando operacional com telemetria | `inbox/ambience/` |
| **Starbase Omega** | Estação orbital gigante e ecoante | `inbox/ambience/` |
| **Deep Space EVA** | Vácuo espacial, respiração abafada no traje | `inbox/layers/` |
| **Alien Machine Shop** | Industrial alienígena sombrio e mecânico | `inbox/music/horror/` |
| **Dark Matter** / **Forbidden Galaxy** | Atmosfera espacial cósmica e misteriosa | `inbox/music/isolation/` ou `mystery/` |

---

### Fonte 2 — Sonniss GDC Audio Bundles (SFX de Estúdio Gratuitos)
- **Site oficial:** https://sonniss.com/gameaudiogdc
- **Licença:** Royalty-free comercial e pessoal, **sem necessidade de atribuição** (proibido apenas uso para treino de IA/ML).
- **Flag no import:** `--source sonniss`
- **Como baixar sem encher o HD:** no arquivo GDC (2020–2024), baixe **1 ou 2 partes** que contenham bibliotecas de *Sci-Fi*, *Industrial*, *Impacts*, *Monsters/Horror* ou *Weapons*, extraia apenas os WAVs que gostar e jogue em `inbox/sfx/<categoria>/` e `inbox/stingers/`.
- **Alvos de maior impacto no cockpit:**
  - Portas hidráulicas / airlocks (`inbox/sfx/ship_mech/`)
  - Alarmes industriais, armas pesadas, explosões metálicas (`inbox/sfx/alert_combat/`)
  - Gritos/rosnados orgânicos, impactos viscerais (`inbox/sfx/creature_horror/`)
  - Braams, sub-drops e hits metálicos (`inbox/stingers/`)

---

### Fonte 3 — Incompetech / Kevin MacLeod (Trilhas Cinematográficas CC-BY 4.0)
- **Site oficial:** https://incompetech.com/music/royalty-free/
- **Licença:** `CC-BY 4.0` (crédito: *Kevin MacLeod — incompetech.com*).
- **Flag no import:** `--source incompetech`
- **Filtros úteis no site:** Genre = *Horror*, *Electronica*, *Soundtrack* · Feel = *Dark*, *Suspenseful*, *Eerie*, *Unnerving*, *Intense*.
- **Faixas recomendadas já mapeadas por zona:**

| Faixa (Kevin MacLeod) | Estilo | Zona na `inbox/` |
|---|---|---|
| **Volatile Reaction** | 7/4 caótico, metais e percussão pesada | `inbox/music/combat/` |
| **Anxiety** | Pulso eletrônico escuro e tenso | `inbox/music/hunt/` ou `panic/` |
| **Gathering Darkness** | Synth industrial/pesadelo sci-fi | `inbox/music/horror/` |
| **Unseen Horrors** | Paisagem de terror dissonante | `inbox/music/horror/` |
| **Static Motion** | Cliques sutis + drone sobrenatural | `inbox/music/mystery/` ou `paranoia/` |
| **Dark Walk** / **Darkest Child** | Dissonância sinistra e perturbadora | `inbox/music/paranoia/` |
| **Oppressive Gloom** | Marcha fúnebre pesada e sombria | `inbox/music/tragedy/` |

---

### Fonte 4 — White Bat Audio / Karl Casey (Darksynth & Industrial Sci-Fi)
- **Bandcamp (downloads individuais / Name Your Price):** https://karlcasey.bandcamp.com
- **Site oficial:** https://whitebataudio.com
- **YouTube (playlists por gênero com link de download na descrição):** canal *White Bat Audio* — playlists *Industrial Darksynth*, *Cyberpunk*, *80s Horror* e *Dark Sci-Fi*.
- **Licença:** Royalty-free com crédito obrigatório (*"Music by Karl Casey @ White Bat Audio"* — não redistribuir faixas isoladas).
- **Flag no import:** `--source white-bat`
- **Onde brilha no *Mothership*:** ideal para elevar radicalmente **Combate** (`inbox/music/combat/`), **Caçada** (`inbox/music/hunt/`) e **Pânico** (`inbox/music/panic/`) com batidas dark industrial / cyberpunk cinematográficas.

---

### Fonte 5 (Apoio) — Freesound (Originais WAV/OGG)
- **Site:** https://freesound.org (filtrar por **CC0** ou **CC-BY** e baixar o original em WAV/OGG em vez de preview MP3).
- **Flag no import:** `--source freesound --author "<autor>" --source-url "<url>"`
- **Ideal para:** SFX cirúrgicos muito específicos da sua aventura (ex.: *motion tracker ping*, *cryopod opening*, *android glitch voice*).

---

## 3. Como Ingerir Tudo em 1 Comando (assim que a Issue #13 fechar)

Depois que o Tech Lead entregar `scripts/import_drop.py`, basta rodar um comando por lote baixado (mantendo os 108 arquivos existentes intactos):

```powershell
# Exemplo 1: importando faixas do Tabletop Audio
uv run python scripts/import_drop.py --inbox "C:\Audio\warden-kit-m0\inbox" --source tabletop-audio --reload

# Exemplo 2: importando trilhas da Incompetech
uv run python scripts/import_drop.py --inbox "C:\Audio\warden-kit-m0\inbox" --source incompetech --reload
```

O script normaliza para OGG Opus 48 kHz (`-16/-14 LUFS`, `-2.0 dBTP`), apara silêncios de SFX (`--trim-silence`), aplica `--loop-crossfade 2.0` e poda loops acima de `90 s`, mescla no `library.yaml` com os créditos certos e recarrega o cockpit automaticamente.
