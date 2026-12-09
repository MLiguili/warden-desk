# Discovery — Frente A: Fontes de Áudio Sci-Fi, Licenciamento e Curadoria (M0)

| Campo | Valor |
|---|---|
| **Projeto** | Warden Desk (*Mothership RPG* — cockpit local em `localhost`) |
| **Escopo** | Fontes offline, APIs de busca/download, armadilhas de streaming, licenciamento e roteiro do Kit Mínimo M0 (PRD §6) |
| **Referências internas** | `docs/PRD-v2-warden-desk.md` (§4.1–§4.3, §5, §6), `docs/architecture/adr/004-servir-arquivos-audio.md`, `docs/architecture/adr/005-catalogo-biblioteca.md` |

---

## Resumo Executivo

1. **Arquitetura fechada para o MVP:** Todos os áudios da sessão devem rodar **como arquivos locais em OGG Opus/Vorbis** (ou WAV/FLAC convertidos localmente), servidos via `GET /api/media/{asset_id}` (`ADR-004`). **Streaming e embeds externos (YouTube, Spotify, SoundCloud, Tabletop Audio) são inviáveis** para os requisitos do Warden Desk por bloqueios de CORS/DRM que impedem o roteamento no `AudioContext` (crossfade de 2–4 s, Panic Mute ≤ 100 ms, ducking), além de anúncios, dependência de internet e violação de Termos de Serviço ao tentar capturar fluxos.
2. **Estratégia recomendada de fontes para o Kit Mínimo (M0):**
   - **Base segura e livre de restrições comerciais (prioridade 1):** **Freesound** (filtrado por `CC0` e `CC-BY`), **Sonniss GDC Game Audio Bundles** (WAV profissional royalty-free), **NASA Audio Collection** (domínio público federal dos EUA) e **Kenney.nl** (`CC0` para UI/SFX curtos).
   - **Complementos para música dark ambient/tensão:** **Incompetech / Kevin MacLeod** (`CC BY 4.0`), **OpenGameArt** (apenas `CC0` e `CC-BY`, evitando `GPL` e `CC-BY-SA`) e packs `CC0`/`CC-BY` do **itch.io**.
   - **Fontes restritas apenas ao uso pessoal offline do Warden (cuidado se houver redistribuição futura):** **Tabletop Audio** (`CC BY-NC-ND 4.0`), **BBC Sound Effects** (`RemArc` — estritamente não-comercial), **Pixabay Audio** e **Mixkit** (proíbem redistribuição *standalone* dos áudios em apps/soundboards públicos).
3. **Ajuste recomendado no `ADR-005` (`library.yaml`):** Para cumprir integralmente o padrão **TASL da CC-BY 4.0** ao normalizar (−16 LUFS), cortar loops e transcodificar arquivos para OGG Opus, recomenda-se adicionar `license_url` e `modified` (ou `modification_note`) ao bloco `credit` do catálogo.

---

## 1. Avaliação de Fontes Offline (Arquivos Locais para Baixar e Curar)

### 1.1 Fontes principais avaliadas

| Fonte | URL Verificada | Formatos / Conteúdo | Licença(s) | Pontos Fortes para *Mothership* | Riscos Reais e Armadilhas |
|---|---|---|---|---|---|
| **Freesound** | `https://freesound.org` | WAV, FLAC, AIFF, OGG, MP3 (originais via login/OAuth2; previews OGG/MP3) | Mista por item: **CC0**, **CC-BY 3.0/4.0**, **CC-BY-NC** (e legados Sampling+) | Maior acervo de SFX industriais, alarmes, respirações, estática de rádio, texturas metálicas e drones; metadados estruturados via API | Qualidade heterogênea (muito áudio amador com ruído de fundo); risco de baixar `CC-BY-NC` sem filtrar; download de arquivo original exige login/OAuth2 |
| **Sonniss GDC Bundles** | `https://sonniss.com/gameaudiogdc` / `https://gdc.sonniss.com` | Arquivos WAV descomprimidos em pacotes anuais multi-GB (download direto gratuito) | **Royalty-free própria da Sonniss** (comercial e não-comercial, ilimitado, sem atribuição) | Qualidade de estúdio (foley metálico, portas pesadas, impactos, ambiências mecânicas); zero ruído de compressão MP3; ideal para criar loops sem emenda | Pacotes muito grandes (várias dezenas de GB por ano); **licença proíbe expressamente uso para treinamento de IA/ML**; exige curadoria manual nos diretórios baixados |
| **NASA Audio Collection** | `https://archive.org/details/nasaaudiocollection` / `https://soundcloud.com/nasa` / `https://www.nasa.gov/multimedia/guidelines/index.html` | WAV/MP3/OGG de missões Apollo, controle de missão, lançamentos e emissões espaciais | **Domínio Público nos EUA** (obras de servidores federais em função oficial não têm copyright) | Autenticidade insuperável para *Mothership*: comunicações de rádio reais ("beeps" de Quindar, telemetria, plasma espacial, lançamentos) | **Proibido implicar endosso da NASA**; **logos/insígnias da NASA são protegidos por lei federal (14 CFR § 1221)**; cuidado com *right of publicity* de astronautas vivos em projetos comerciais |
| **OpenGameArt (OGA)** | `https://opengameart.org` / `https://opengameart.org/content/faq` | OGG, WAV, MP3, FLAC (música e SFX feitos para jogos) | Por asset: **CC0**, **CC-BY**, **CC-BY-SA**, **GPL/LGPL** (não aceita `NC` nem `ND`) | Excelentes loops musicais prontos para jogos sci-fi, interfaces de terminal e SFX retrô/industriais; muitos já vêm em OGG loopável | **Risco de GPL/LGPL e CC-BY-SA:** ativos em GPL geram ambiguidade jurídica de *copyleft* ("contágio") se distribuídos com software; **filtrar estritamente por CC0 e CC-BY** |
| **Pixabay Audio** | `https://pixabay.com` / `https://pixabay.com/service/license-summary/` | MP3 (músicas e SFX) | **Pixabay Content License** (gratuita, comercial/não-comercial, sem atribuição obrigatória) | Interface rápida, grande volume de drones cinematográficos, stingers e impactos prontos | **Armadilha crítica:** proíbe **redistribuição *standalone*** (proibido distribuir arquivos brutos em soundboards/apps públicos). Para uso pessoal no `localhost` do Warden funciona, mas impede empacotar o kit publicamente. Risco adicional de **YouTube Content ID** em músicas caso faça stream; downloads vêm em **MP3** (gap de loop) |
| **BBC Sound Effects** | `https://sound-effects.bbcrewind.co.uk` | WAV de alta qualidade (acervo histórico da BBC) | **RemArc Licence** (exclusiva para uso **pessoal, educacional ou de pesquisa**) | Qualidade excepcional de ambientes reais (navios, salas de máquinas, chuva, estática, passos em metal) | **Proibição comercial estrita** (monetização exige licença paga na Pro Sound Effects); exige atribuição à BBC; BBC pode revogar/solicitar remoção do conteúdo; arquivos brutos não podem ser redistribuídos em produtos |
| **Tabletop Audio** | `https://tabletopaudio.com` | MP3 de 10 min (download no botão *Save* em desktop) + SoundPads web | **CC BY-NC-ND 4.0** (faixas gratuitas); tiers pagos no Patreon dão licença comercial/VTT | Ambiências de 10 minutos prontas para RPG sci-fi/horror (naves abandonadas, estações, reatores) | **Proibido uso comercial** sem Patreon; **NoDerivatives (ND)** veda distribuir versões cortadas/convertidas; **SoundPad é exclusivo do site** (proibido extrair/hot-linking); downloads individuais são **MP3** (exigem cuidado com gap no loop) |
| **itch.io (packs gratuitos)** | `https://itch.io/game-assets/tag-dark-ambient` / `https://itch.io/game-assets/tag-sci-fi/tag-sound-effects` / `https://itch.io/game-assets/tag-dark/tag-industrial` | Packs ZIP com WAV, OGG ou MP3 | **Varia por pack:** CC0 (ex.: criadores como *Qvantor*), CC-BY, royalty-free ou *"personal/non-commercial only"* | Packs já agrupados por tema (*Sci-Fi Horror*, *Dark Ambient*, *Industrial UI*) aceleram a montagem do kit | "Grátis" no itch.io **não significa livre**: muitos packs limitam uso a projetos não-comerciais ou exigem crédito específico no `LICENSE.txt`; é obrigatório inspecionar cada pack |

### 1.2 Fontes complementares recomendadas

| Fonte | URL Verificada | Licença(s) | Melhor Uso no Kit M0 | Limitações / Observações |
|---|---|---|---|---|
| **Kenney.nl** | `https://kenney.nl/assets` | **CC0 1.0 Universal** (domínio público) | SFX de *Nave/Mecânica* e UI (bips de terminal, travas digitais, botões, alertas leves) em OGG/WAV | Proíbe usar marca/logo Kenney para sugerir endosso. Catálogo pequeno para horror orgânico, excelente para interface sci-fi |
| **Incompetech (Kevin MacLeod)** | `https://incompetech.com/music/royalty-free` | **CC BY 4.0** (comercial permitido; opção paga remove atribuição) | Faixas musicais de *Horror/Arrepiante*, *Mistério*, *Isolamento* e *Caçada/Tenso* | **Atribuição obrigatória** com texto padrão do autor (ex.: `"Título" Kevin MacLeod (incompetech.com) Licensed under Creative Commons: By Attribution 4.0`) |
| **Mixkit** | `https://mixkit.co/free-sound-effects` | **Mixkit Sound Effects Free License** (gratuita, comercial/não-comercial, sem atribuição) | Stingers, impactos cinemáticos, alarmes sci-fi e transições | Assim como Pixabay, **proíbe redistribuição *standalone*** dos arquivos crus em bibliotecas ou soundboards públicos; uso local privado é seguro |
| **ZapSplat** | `https://www.zapsplat.com` | **Freemium:** Basic gratuito (**atribuição obrigatória**, só MP3); Gold pago (WAV, sem atribuição) | Reserva para SFX raros (monstros, ossos, carne, portas hidráulicas) | Conta gratuita limita a MP3 e exige crédito explícito; licença veda usar os áudios para criar apps/soundboards concorrentes |
| **Free Music Archive (FMA)** | `https://freemusicarchive.org` | **Mista por faixa:** CC0, CC-BY, CC-BY-NC, CC-BY-ND ou All Rights Reserved | Música experimental, *dark ambient*, *drone* e *noise* para zonas de *Paranoia* e *Tragédia* | Exige conferência individual de cada faixa (muitas estão em `CC-BY-NC` ou `ND`) e checagem de formato (geralmente MP3) |

---

## 2. Fontes Online: APIs de Busca/Download vs. Streaming/Embeds

### 2.1 APIs para buscar e baixar áudios para pasta local (curadoria assistida)

Nenhuma dessas APIs deve ser chamada ao vivo durante a sessão de jogo para fazer streaming direto no mixer. O uso correto é em **ferramentas de curadoria/download prévio** (ex.: script CLI em Python alimentando `WARDEN_AUDIO_DIR` + `library.yaml`).

| API | Documentação / Endpoint Principal | Autenticação | Rate Limits | Formatos & Campos Úteis | Viabilidade para o Warden Desk |
|---|---|---|---|---|---|
| **Freesound API v2** | Docs: `https://freesound.org/docs/api/`<br>Busca: `GET https://freesound.org/apiv2/search/text/` | **API Key (`token=...`)** para busca, metadados e previews.<br>**OAuth2 (`Authorization: Bearer ...`)** obrigatório para download do arquivo **original** (`/apiv2/sounds/<id>/download/`). Token expira em 24h (usa `refresh_token`) | **Padrão:** 60 req/min e 2.000 req/dia.<br>**Estrito** (downloads originais): 30 req/min e 500 req/dia (`HTTP 429`) | Suporta `filter=license:"Creative Commons 0"` e `duration:[...]`.<br>Campos JSON: `id`, `name`, `username`, `license`, `url`, `previews` (`preview-hq-ogg` ~192 kbps OGG, `preview-hq-mp3` ~128 kbps MP3), `tags`, `duration` | **Alta (melhor opção).** Permite buscar por tags/duração/CC0 e baixar `preview-hq-ogg` só com API Key, ou originais WAV/FLAC via OAuth2 |
| **Openverse API** | Docs: `https://api.openverse.org/v1/`<br>Busca: `GET https://api.openverse.org/v1/audio/` | Anônima (baixa cota) ou **Bearer Token** gratuito via `/v1/auth_tokens/register/` | **Anônimo:** 20 req/min, 200 req/dia.<br>**Registrado:** 100 req/min, 10.000 req/dia | Meta-buscador (indexa Freesound, Jamendo, Wikimedia etc.). Filtros: `license`, `license_type=commercial,modification`, `category=sound,music`, `duration`. Já retorna atribuição pronta | **Média/Alta.** Ótima para descobrir música CC e checar licença já normalizada; proíbe *bulk scraping* e limita paginação |
| **Internet Archive API** | Docs: `https://archive.org/services/docs/api/`<br>Busca: `https://archive.org/advancedsearch.php` | Pública (leitura aberta; sintaxe Lucene `q=mediatype:audio AND collection:nasaaudiocollection&output=json`) | Sem cota rígida documentada para buscas moderadas (boas práticas de throttling) | Retorna identificadores para `https://archive.org/metadata/{identifier}` com lista de arquivos (WAV/MP3/OGG) e `licenseurl` | **Média.** Excelente para automatizar downloads da **NASA Audio Collection**; licenças variam fora das coleções oficiais |
| **Jamendo API** | Docs: `https://developer.jamendo.com/`<br>Busca: `https://api.jamendo.com/v3.1/tracks/` | `client_id` de app registrado no portal de desenvolvedor | Tier gratuito não-comercial possui teto mensal de requisições | Parâmetros `tags`, `search`, `audioformat` (`ogg`, `mp31`, `mp32`); retorna licença CC por faixa (maioria `CC-BY` ou `CC-BY-NC`) | **Baixa/Média.** Focada em música comercial/indie em geral; acervo de *sci-fi horror dark ambient* sem vocal é limitado comparado a Freesound/Incompetech |
| **Pixabay API** | Docs: `https://pixabay.com/api/docs/` | — | — | **Apenas Imagens e Vídeos.** **Não possui endpoints públicos para Música nem SFX** | **Inviável via API.** Qualquer automação de áudio no Pixabay exigiria scraping (violação de ToS). Uso apenas manual no navegador |

### 2.2 Serviços de Streaming / Embeds no navegador e armadilhas reais

O motor de áudio do Warden Desk (`ADR-003`) exige controle total sobre **crossfade de 2–4 s (NF2)**, **Panic Mute em ≤ 100 ms (NF4)**, **ducking de −6 dB no stinger (C3)**, **mixer independente de 3 canais + Master (D2)** e **estabilidade por 4 h contínuas (NF5)** em mesa presencial. Usar streaming/embeds externos quebra esses requisitos pelos seguintes motivos técnicos e contratuais:

| Serviço | Mecanismo Web | Bloqueio Técnico no `AudioContext` | Riscos Operacionais e Legais (ToS / Sessão) |
|---|---|---|---|
| **YouTube** (IFrame Player API) | `<iframe src="youtube.com/...">` | **CORS + Same-Origin Policy:** a página hospedeira não acessa o fluxo de áudio do iframe. Chamar `createMediaElementSource()` é bloqueado pelos navegadores; impossível aplicar Master Gain, ducking, filtro ou crossfade sincronizado na Web Audio API | **Anúncios pre-roll/mid-roll** quebram o terror na mesa; **ToS proíbem** download, *stream ripping* (`yt-dlp`) e ocultação da UI/anúncios; exige internet contínua |
| **Spotify** (Web Playback SDK) | Cria dispositivo Spotify Connect no browser | **DRM / EME (Encrypted Media Extensions):** o áudio é decodificado dentro de um módulo CDM (ex.: Widevine) em sandbox; o navegador **não expõe PCM** para o `AudioContext`. Além disso, só permite **1 stream ativo por conta** (impossível fazer crossfade entre 2 faixas!) | **Exige Spotify Premium** (conta gratuita retorna `PREMIUM_REQUIRED`); Developer Policy **proíbe caching, gravação, modificação de áudio ou extração**; depende de internet e sessão OAuth ativa |
| **SoundCloud** (Widget API) | `<iframe src="w.soundcloud.com/player/...">` | **CORS + Iframe isolation:** impede rotear o som do widget para a cadeia de ganho da Web Audio API; URLs diretas de stream possuem tokens efêmeros e restrições de CORS | API ToS **proíbem expressamente *stream ripping* e captura de áudio**; download só existe quando habilitado pelo criador; dependência de internet |
| **Tabletop Audio** (Streams / SoundPad) | Player web proprietário | **Sem API pública nem headers CORS para apps externos:** o site bloqueia *hot-linking* de streams e protege os assets do SoundPad contra uso em aplicações de terceiros | Viola o uso pretendido tentar embutir ou raspar o SoundPad; dependência de conexão na mesa presencial |

**Conclusão arquitetural:** **Não integrar players ou embeds de streaming no MVP.** Toda curadoria online deve desaguar em arquivos locais pré-processados em `WARDEN_AUDIO_DIR`.

---

## 3. Tabela Consolidada de Licenciamento, Atribuição e Análise do `ADR-005`

### 3.1 Matriz consolidada de licenciamento por fonte

| Fonte | URL Real | Pontos Fortes | Licença(s) Principais | Uso Pessoal Offline (`localhost`) | Uso Público / Comercial Futuro (distribuir app ou kit) | Exige Atribuição? | Metadados Obrigatórios |
|---|---|---|---|---|---|---|---|
| **Freesound (CC0)** | `https://freesound.org` | SFX, Camadas, Elementos, Drones | `CC0 1.0` | ✅ Sim | ✅ Sim | ❌ Não (opcional) | Título, Autor, URL, Licença (`CC0-1.0`) — recomendado no catálogo para auditoria |
| **Freesound (CC-BY)** | `https://freesound.org` | SFX, Ambientes, Camadas | `CC BY 3.0` / `CC BY 4.0` | ✅ Sim | ✅ Sim | ✅ **Sim** | **TASL + aviso de modificação** (Título, Autor, URL, Licença + URL da licença, nota de edição) |
| **Freesound (CC-BY-NC)** | `https://freesound.org` | Drones e texturas raras | `CC BY-NC 3.0/4.0` | ✅ Sim | ❌ Não (comercial proibido) | ✅ **Sim** | TASL + aviso de modificação + restrição NC |
| **Sonniss GDC** | `https://sonniss.com/gameaudiogdc` | SFX foley, Ambientes WAV | Licença própria Sonniss | ✅ Sim | ⚠️ Em projeto integrado (não redistribuir pack bruto / proibido IA) | ❌ Não | Nome do pack/fornecedor, URL, Licença Sonniss GDC |
| **NASA Audio** | `https://archive.org/details/nasaaudiocollection` | Rádio, telemetria, lançamentos | Domínio Público (EUA) | ✅ Sim | ✅ Sim (sem implicar endosso/logos NASA) | ❌ Legalmente não (NASA solicita) | Título da missão/clip, `NASA`, URL fonte, `Public Domain (NASA)` |
| **OpenGameArt** | `https://opengameart.org` | Música de jogo, SFX UI | `CC0`, `CC-BY` *(evitar `GPL`/`SA`)* | ✅ Sim | ✅ Sim (se `CC0`/`CC-BY`) | Depende (`CC-BY`: ✅; `CC0`: ❌) | TASL (+ modificação se CC-BY 4.0) |
| **Kenney.nl** | `https://kenney.nl/assets` | SFX mecânicos/UI sci-fi | `CC0 1.0` | ✅ Sim | ✅ Sim (sem usar marca como endosso) | ❌ Não | Título, `Kenney`, URL, `CC0-1.0` |
| **Incompetech** | `https://incompetech.com/music/royalty-free` | Música horror/tensão/mistério | `CC BY 4.0` | ✅ Sim | ✅ Sim | ✅ **Sim** | Texto padrão completo do autor + TASL + modificação |
| **Pixabay Audio** | `https://pixabay.com` | Música drone, Stingers | Pixabay Content License | ✅ Sim | ❌ Não em soundboard/kit *standalone* | ❌ Não | Título, Autor, URL, `Pixabay License` |
| **Mixkit** | `https://mixkit.co/free-sound-effects` | Stingers, SFX cinemáticos | Mixkit Free License | ✅ Sim | ❌ Não em soundboard/kit *standalone* | ❌ Não | Título, `Mixkit`, URL, `Mixkit License` |
| **BBC Sound Effects** | `https://sound-effects.bbcrewind.co.uk` | Ambientes industriais/reais WAV | `RemArc Licence` | ✅ Sim | ❌ Não (proibido comercial/distribuição) | ✅ **Sim** | Título, `BBC`, URL, `RemArc Licence` |
| **Tabletop Audio** | `https://tabletopaudio.com` | Ambientes 10 min prontos | `CC BY-NC-ND 4.0` | ✅ Sim (sem redistribuir) | ❌ Não (NC + ND proíbe comercial e derivados) | ✅ **Sim** | TASL (respeitando que `ND` impede compartilhar versões editadas) |
| **itch.io (packs)** | `https://itch.io/game-assets/tag-sci-fi/tag-sound-effects` | Packs temáticos prontos | Variável (`CC0`, `CC-BY`, custom) | ✅ Sim | Depende do `LICENSE.txt` do pack | Depende do pack | Ler e registrar licença exata de cada pack |
| **ZapSplat (Free)** | `https://www.zapsplat.com` | SFX terror/criatura/mecânica | ZapSplat Standard (Free) | ✅ Sim | ❌ Não em app soundboard concorrente | ✅ **Sim** | Crédito obrigatório à ZapSplat + URL |

### 3.2 Análise dos requisitos TASL (CC-BY 4.0) vs. Schema do `ADR-005`

Na licença **CC BY 4.0** (`https://creativecommons.org/licenses/by/4.0/`), a atribuição segue o padrão **TASL**:
- **T — Title:** Nome da obra (opcional na 4.0 se não fornecido, mas obrigatório no `library.yaml`).
- **A — Author:** Criador ou detentor designado.
- **S — Source:** URL/URI onde a obra original pode ser encontrada.
- **L — License:** Nome da licença **e link para o texto da licença** (ex.: `https://creativecommons.org/licenses/by/4.0/`).
- **Modificações (Seção 3(a)2 da CC BY 4.0):** **Obrigatório indicar se o material foi modificado** — e manter indicações de modificações anteriores. Como o pipeline do Warden Desk **normaliza loudness para −16 LUFS**, **corta silêncios/faz crossfade para loop** e **transcodifica para OGG Opus**, quase todo arquivo baixado sofre modificação técnica.

**Diagnóstico do `ADR-005` (`library.yaml`):**
Atualmente o `ADR-005` define `AudioAsset` com `title` na raiz e `credit: { author, source_url, license }`.

| Campo TASL / Legal | Cobertura atual no `ADR-005` | Recomendação Prática |
|---|---|---|
| **T** (Title) | ✅ Coberto por `asset.title` | Manter `title` com o nome original da obra (ou registrar título original se renomeado). |
| **A** (Author) | ✅ Coberto por `credit.author` | Manter obrigatório. |
| **S** (Source) | ✅ Coberto por `credit.source_url` | Manter obrigatório com a URL direta da página do áudio (não só da home do portal). |
| **L** (License + URL) | ⚠️ Parcial (`credit.license` é string livre) | **Padronizar identificadores** (ex.: `CC0-1.0`, `CC-BY-4.0`, `CC-BY-3.0`, `Public-Domain-NASA`, `Sonniss-GDC`) **e adicionar `credit.license_url`** (ou resolver automaticamente um mapa canônico de URLs na tela de Créditos E3). |
| **Modificações (CC BY 4.0 §3(a)2)** | ❌ Ausente | **Adicionar `credit.modified: true/false`** e opcionalmente **`credit.modification_note`** (ex.: `"Normalizado para -16 LUFS, loop ajustado e convertido para OGG Opus"`). |
| **Aviso customizado** | ❌ Ausente | Opcional: `credit.attribution_note` para casos como Incompetech que pedem texto específico. |

---

## 4. Roteiro Prático de Curadoria para o Kit Mínimo da M0 (PRD §6)

### 4.1 Regras gerais de busca e triagem

- **Regra de formato na fonte:** Priorize baixar **WAV / FLAC / AIFF / OGG**. Evite **MP3** para **ambientes, variantes, elementos e camadas** — o MP3 insere *encoder delay/padding* de silêncio no início e fim do arquivo, gerando clique ou gap no loop (`ADR-004`, `B6`). Se só houver MP3 (ex.: Tabletop Audio/Incompetech para música), apare os silêncios das pontas no FFmpeg ao converter para OGG Opus.
- **Filtro padrão no Freesound:**
  - Via site: marcar *Creative Commons 0* e *Attribution* (evitar *Attribution NonCommercial* se quiser o kit 100% livre para evolução), filtrar por duração (`> 60s` para música/ambientes; `5s–30s` para elementos/camadas; `< 5s` para SFX).
  - Via API: `filter=license:"Creative Commons 0"` (ou `license:("Creative Commons 0" OR "Attribution")`).
- **Critério de música em *Mothership*:** Evitar batidas pop/EDM ou orquestras épicas de fantasia. Preferir **dark ambient**, **drones atonais**, **sintetizadores analógicos graves (sub-bass)**, **industrial rítmico** (para Combate/Caçada) e **cordas/piano minimalistas dissonantes** (para Tragédia/Mistério).

### 4.2 Mapa de busca — Música (20 faixas: 9 zonas × 2 + 2 Combate)

| Zona (PRD §4.1) | Qtd | Clima Alvo (*Mothership*) | Termos de Busca (Inglês) | Duração Alvo | Fonte Primária + Alternativa |
|---|---|---|---|---|---|
| **Rotina** | 2 | Baixa tensão, operacional, frio, maquinário sutil de turno normal | `minimalist ambient synth`, `cold space station drone`, `calm sci-fi ambient`, `electronic pulse minimal` | 2–5 min | Incompetech (`Space` / `Electronic`) + OpenGameArt (`CC0`/`CC-BY`) |
| **Mistério** | 2 | Investigação em estação vazia, estranheza cósmica, curiosidade tensa | `mysterious dark ambient`, `eerie space synth`, `sci-fi investigation ambient`, `alien mystery pad` | 2–5 min | Incompetech + Freesound (`music` + `ambient` + `space`) |
| **Caçada/Tenso** | 2 | Perseguição nos dutos, pulso rítmico constante, adrenalina contida | `tense thriller pulse`, `dark industrial tension loop`, `stealth sci-fi synth`, `heartbeat bass pulse` | 1,5–4 min | OpenGameArt + Freesound / itch.io (`dark industrial`) |
| **Pânico/Crise** | 2 | Despressurização, falha de reator, ritmo urgente e claustrofóbico | `panic industrial chase`, `urgent alarm synth dark`, `chaotic dark electronic`, `crisis countdown pulse` | 1,5–3 min | OpenGameArt + Incompetech / Pixabay (uso local) |
| **Horror/Arrepiante** | 2 | Terror visceral, texturas metálicas dissonantes, dread puro | `dark horror drone`, `creepy industrial ambient`, `atonal horror soundscape`, `nightmare drone` | 2–5 min | Freesound (`horror drone` CC0) + Incompetech (`Horror`) |
| **Tragédia/Perda** | 2 | Morte de tripulante, abandono, melancolia espacial fria | `sad ambient piano space`, `melancholic dark drone`, `tragic minimal strings`, `somber ambient` | 2–4 min | Incompetech + Free Music Archive (`CC-BY`) |
| **Isolamento** | 2 | Deriva no vácuo, solidão absoluta, som espaçado e vazio | `deep space void drone`, `lonely ambient pad`, `vast empty space synth`, `cryo sleep drone` | 3–6 min | Freesound (`space drone` >120s) + OpenGameArt |
| **Paranoia** | 2 | Desconfiança entre tripulantes, frequências instáveis, sussurros/dissonância | `paranoia dissonant drone`, `psychological horror ambient`, `creepy glitch ambient`, `unsettling hum` | 2–4 min | Freesound + itch.io (`dark ambient`) |
| **Silêncio/Neutro** | 2 | Quase-silêncio ou sub-grave quase imperceptível para "respiro" | `subtle room tone drone`, `very quiet sub bass hum`, `minimal air tone` | 1–3 min (loop) | Freesound (`CC0` `sub bass hum` / `room tone`) + síntese/corte de drone leve |
| **Combate (Modo A3)** | 2 | Ação brutal e letal (tiroteio em corredor metálico / ataque alienígena) | `dark cyber industrial combat`, `aggressive industrial metal loop`, `intense sci-fi boss dark`, `heavy synth combat` | 1,5–3 min | OpenGameArt (`CC0`/`CC-BY`) + itch.io / Incompetech |

### 4.3 Mapa de busca — 3 Ambientes × Variantes, ~9 Elementos e 3 Camadas

Sugestão dos 3 ambientes arquétipos de *Mothership* cobrindo todas as categorias do PRD §4.2 (`Nave`, `Estação`, `Superfície`):

#### A. Ambientes e Variantes (*Normal / Emergência / Sem Energia*)

| Ambiente (Categoria) | Variante | Descrição Sonora | Termos de Busca (Inglês) | Fonte Primária + Alternativa |
|---|---|---|---|---|
| **1. Cargueiro Industrial** (*Nave*) | **Normal** | Motores graves constantes, ventilação pesada, zumbido de casco | `spaceship engine room hum`, `industrial ship interior loop`, `cargo ship engine drone` | Freesound (`CC0`/`CC-BY`, >45s WAV) + BBC Sound Effects (uso local) |
| | **Emergência** | Vibração instável, alarme distante abafado, pressurização forçada | `spaceship hull alarm distant`, `industrial machinery overload`, `submarine red alert hum` | Freesound + montagem local (mix de `Normal` + alarme abafado no FFmpeg) |
| | **Sem Energia** | Silêncio morto, rangido lento de metal frio resfriando, goteira/estalido | `creaking metal hull cold`, `power down ambient`, `dead spaceship silence creak` | Freesound (`metal creak` / `room tone`) + Sonniss GDC |
| **2. Estação / Laboratório** (*Estação*) | **Normal** | Ar-condicionado estéril, zumbido elétrico limpo, servidores discretos | `server room hum loop`, `hospital corridor ventilation`, `clean lab air conditioning` | Freesound (`server room` / `air conditioning`) + BBC Sound Effects |
| | **Emergência** | Luzes fluorescentes zumbindo/falhando, bipe de contenção distante | `fluorescent light buzz flicker`, `containment alarm muffled`, `lab emergency hum` | Freesound + Sonniss GDC |
| | **Sem Energia** | Corredor deserto com vento em dutos desligados e ecos metálicos | `empty building wind draft`, `abandoned corridor ambient`, `hollow metal duct wind` | Freesound + itch.io (`abandoned lab`) |
| **3. Superfície Hostil / Derelict** (*Superfície*) | **Normal** | Vento ácido/poeira contra o visor, uivo atmosférico constante | `alien planet wind loop`, `harsh desert wind howling`, `desolate arctic wind` | Freesound (`wind loop` WAV) + Sonniss GDC |
| | **Emergência** | Tempestade violenta, trovões graves distantes, impacto de detritos | `heavy storm wind howling`, `sandstorm intense loop`, `distant deep thunder rumble` | Freesound + Sonniss GDC |
| | **Sem Energia** *(Opcional/Derivada)* | Interior de casco partido / caverna abafada com vento distante | `wind outside metal shelter`, `cave wind muffled loop` | Freesound (`wind muffled`) |

> **Dica de produtividade:** Em ambiente local, uma variante **Emergência** convincente pode ser criada misturando o loop **Normal** com um loop de alarme filtrado (*low-pass* em ~800 Hz para soar distante) usando FFmpeg, economizando horas de busca mantendo a assinatura sonora do mesmo local!

#### B. ~9 Elementos Contextuais (3 por ambiente, loops curtos de 10–30 s)

| Ambiente | Elemento 1 | Elemento 2 | Elemento 3 | Termos de Busca (Freesound / Sonniss) |
|---|---|---|---|---|
| **Cargueiro Industrial** | *Vapor pressurizado* | *Faíscas elétricas* | *Passos em grade metálica* | `steam pipe hiss loop`, `electric sparks crackle`, `footsteps metal grating` |
| **Estação / Laboratório** | *Teclado / Terminal* | *Zumbido de lâmpada fluorescente* | *Goteira em corredor vazio* | `retro computer terminal bleeps`, `fluorescent lamp buzz`, `water drip echo cavern` |
| **Superfície Hostil** | *Chuva ácida / granizo no metal* | *Rádio com interferência atmosférica* | *Rangido de estrutura ao vento* | `rain on metal roof loop`, `radio static interference`, `metal structure wind creak` |

#### C. 3 Camadas Livres (independentes do ambiente, loops de 20–60 s)

| Camada Livre | Uso Tático na Mesa | Termos de Busca (Inglês) | Fonte Primária + Alternativa |
|---|---|---|---|
| **1. Estática de Rádio** | Comunicação cortada, interferência solar, canal aberto | `radio static white noise loop`, `walkie talkie squelch static` | Freesound (`CC0`) + NASA Audio Collection |
| **2. Respiração em Traje (EVA)** | Controle de oxigênio, pânico crescente, caminhada no vácuo | `scuba breathing regulator loop`, `gas mask heavy breathing`, `spacesuit breathing` | Freesound (`CC0`/`CC-BY`) + Sonniss GDC |
| **3. Sonar / Radar / Motion Tracker** | Tensão clássica de *Alien* / *Mothership* | `sonar ping loop`, `radar blip steady`, `motion tracker beep` | Freesound (`CC0`) + Kenney.nl |

### 4.4 Mapa de busca — 15 SFX (5 categorias do PRD §4.3) + 2 Stingers

| Categoria (PRD §4.3) | Qtd | Exemplos Concretos no Kit | Termos de Busca (Inglês) | Fonte Primária + Alternativa |
|---|---|---|---|---|
| **Nave/Mecânica** | 3 | Porta de escotilha abrindo; desligamento de energia (*power down*); trava hidráulica | `heavy sci-fi airlock door`, `power down shutdown hum`, `hydraulic lock hiss` | Sonniss GDC + Freesound (`CC0`) + Kenney.nl |
| **Alerta/Combate** | 3 | Alarme de casco/brecha; disparo de rifle/pulso; explosão abafada | `sci-fi klaxon alarm`, `futuristic rifle shot`, `muffled explosion impact` | Freesound (`CC0`) + Sonniss GDC + Mixkit |
| **Criatura/Terror** | 3 | Guincho/rugido alienígena; arranhar em metal; som visceral/orgânico | `alien monster screech`, `metal claw scrape`, `flesh gore squelch` | Freesound (`CC0`) + Sonniss GDC + ZapSplat |
| **Humano** | 3 | Grito distante; rádio *roger beep* / clique PTT; queda de corpo | `walkie talkie click beep`, `distant scream horror`, `body fall thud` | NASA Audio (PTT/Quindar) + Freesound + Sonniss GDC |
| **Ambiente** | 3 | Vidro quebrando; curto-circuito forte; estrondo metálico no casco | `glass shatter`, `electrical short circuit zap`, `distant metal bang clang` | Sonniss GDC + Freesound (`CC0`) |
| **Stingers (C3)** | 2 | **Stinger 1:** Golpe de terror (*jump scare / revelação*); **Stinger 2:** Alerta crítico / falha catastrófica | `horror violin screech stinger`, `cinematic braam dark impact`, `terror sting hit` | Freesound (`CC0`) + Mixkit / Pixabay (uso local) |

---

## 5. Guia Prático de Preparação Local (Qualidade de Loop + FFmpeg)

### 5.1 Checklist rápido de curadoria antes de catalogar

1. **Verifique a licença na fonte** e salve no ato: `author`, `source_url`, `license` e `license_url` (para não perder o crédito depois).
2. **Inspecione as pontas do loop:** Loops de *ambiente*, *variante*, *elemento* e *camada* **não podem ter fade-in/fade-out de silêncio** nem salto brusco de amplitude entre o fim e o início (`B6`).
3. **Evite MP3 como origem de loop:** Se a única versão disponível for MP3, decodifique para WAV, corte eventuais milissegundos de silêncio nas pontas e crie um crossfade interno antes de exportar para **OGG Opus**.
4. **Target de Loudness (NF9):** Padronize **−16 LUFS** (True Peak `−1.5 dBTP`) para música, ambientes e camadas, evitando sustos de volume ao trocar de zona ou ambiente. SFX de impacto/stingers podem permanecer mais dinâmicos ou ser normalizados em torno de −14 a −16 LUFS conforme ganho do canal.

### 5.2 Comandos FFmpeg recomendados (Windows PowerShell / CLI)

#### A. Converter para OGG Opus normalizado em −16 LUFS (Two-Pass `loudnorm`)
O modo *two-pass* garante precisão real de loudness sem artefatos de compressão dinâmica:

```bash
# Passo 1: Medir os valores atuais do arquivo de entrada
ffmpeg -i entrada.wav -af "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json" -f null -
```

Usando os valores `input_i`, `input_tp`, `input_lra`, `input_thresh` e `target_offset` impressos no Passo 1:

```bash
# Passo 2: Aplicar normalização linear e exportar para OGG Opus (96-128 kbps, 48 kHz)
ffmpeg -i entrada.wav \
  -af "loudnorm=I=-16:TP=-1.5:LRA=11:measured_I=-22.4:measured_TP=-3.1:measured_LRA=6.2:measured_thresh=-33.0:offset=0.4:linear=true" \
  -c:a libopus -b:a 112k -ar 48000 -vn \
  saida.ogg
```

*(Para SFX curtos, `-b:a 96k` é suficiente; para faixas musicais densas, `-b:a 128k`.)*

#### B. Cortar silêncio residual nas pontas (útil se a origem veio em MP3)

```bash
# Remove silêncio abaixo de -60 dB no início e no fim antes de converter
ffmpeg -i origem.mp3 -af "silenceremove=start_periods=1:start_threshold=-60dB:stop_periods=-1:stop_threshold=-60dB" -c:a libopus -b:a 112k -ar 48000 saida_limpa.ogg
```

#### C. Criar loop perfeito (sem emenda) a partir de um áudio contínuo (ex.: ambiente de 40 s)
Divide uma faixa em duas metades ou aplica crossfade da cauda sobre o início (`acrossfade`) para que a amostra final encaixe exatamente na inicial:

```bash
# Exemplo: pega um áudio de 34s, faz crossfade de 4s entre o fim e o início -> loop limpo de 30s
ffmpeg -i ambiente_34s.wav -filter_complex "\
  [0:a]atrim=start=0:end=30,asetpts=PTS-STARTPTS[body]; \
  [0:a]atrim=start=30:end=34,asetpts=PTS-STARTPTS[tail]; \
  [tail][body]acrossfade=d=4:c1=tri:c2=tri[loop]" \
  -map "[loop]" -c:a libopus -b:a 112k -ar 48000 ambiente_loop_30s.ogg
```

> **Validação rápida pós-exportação:** Teste o arquivo `.ogg` gerado em loop contínuo no navegador (ou no spike de Web Audio `AudioBufferSourceNode.loop = true`) antes de registrá-lo no `library.yaml`.
