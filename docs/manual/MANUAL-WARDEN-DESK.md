# Manual de Uso — Warden Desk

**Cockpit de Áudio & Apoio de Mesa para *Mothership RPG***  
*Versão do produto: `v0.7` · Uso local no navegador (Chrome / Edge)*

---

## Bem-vindo ao Warden Desk

O **Warden Desk** junta em uma única tela escura e de alto contraste tudo o que o *Warden* (Mestre) precisa para conduzir uma sessão de *Mothership* sem quebrar a tensão da mesa:

- **Música por clima (Roda de Mood)** com transições suaves e **Modo Combate** em 1 clique;
- **Ambiente de fundo, Som Base, Elementos e Camadas livres** (ventilação, vapor, rádio, sonar, respiração EVA);
- **Sons Únicos (SFX) e Stinger** com disparo imediato por cima do ambiente;
- **Presets de Cena** (inclusive **Edição em Silêncio**, para preparar a próxima cena sem interromper o som atual);
- **Painel de Apoio do Warden** recolhível com Notas da Cena (salvamento automático), Tripulação e Bestiário.

---

## Sumário

1. [Como Abrir e Iniciar uma Sessão](#1-como-abrir-e-iniciar-uma-sessão)
2. [Mapa Rápido do Cockpit](#2-mapa-rápido-do-cockpit)
3. [Música: Roda de Mood, Modo Silêncio e Combate](#3-música-roda-de-mood-modo-silêncio-e-combate)
4. [Ambiente, Som Base, Elementos e Camadas](#4-ambiente-som-base-elementos-e-camadas)
5. [Sons Únicos (SFX) e Stinger](#5-sons-únicos-sfx-e-stinger)
6. [Presets de Cena e Edição em Silêncio (*Blind Edit*)](#6-presets-de-cena-e-edição-em-silêncio-blind-edit)
7. [Apoio do Warden (Cena, Tripulação e Bestiário)](#7-apoio-do-warden-cena-tripulação-e-bestiário)
8. [Mixer, Panic Mute e Recuperação](#8-mixer-panic-mute-e-recuperação)
9. [Biblioteca, Créditos e Configurações](#9-biblioteca-créditos-e-configurações)
10. [Como Adicionar Novos Sons e Packs](#10-como-adicionar-novos-sons-e-packs)
11. [Dicas Rápidas e Solução de Problemas](#11-dicas-rápidas-e-solução-de-problemas)

---

## 1. Como Abrir e Iniciar uma Sessão

Todos os arquivos de uso local ficam **centralizados no mesmo diretório do projeto (`c:\Marcel\rpg-os`)** — porém fora do Git (ignorados pelo `.gitignore`):
- **Áudios:** `audio-library\processed\` (biblioteca ativa) e `audio-library\inbox\` (entrada para novos packs);
- **Configuração:** `.env` (já aponta `WARDEN_AUDIO_DIR=audio-library/processed`);
- **Banco e logs:** `data\warden_desk.db` e `data\warden_desk.log`.

Para abrir o cockpit, basta rodar **1 comando** no PowerShell dentro de `c:\Marcel\rpg-os`:

```powershell
uv run warden-desk
```

O navegador abrirá automaticamente em `http://127.0.0.1:8420`.

> [!NOTE]
> Por segurança dos navegadores (regra de *autoplay*), o som começa bloqueado ao abrir a página.

![Tela inicial com aviso de áudio bloqueado e botão Iniciar Sessão](./screenshots/01-inicio-audio-bloqueado.png)

1. Clique em **`INICIAR SESSÃO`** (no canto superior esquerdo ou na faixa de aviso).
2. O botão muda para **`ÁUDIO ATIVO`** (verde) e o cockpit fica pronto para tocar.
3. Mesmo antes de destravar o áudio, você já pode ler ou editar suas notas, tripulação e presets normalmente.

---

## 2. Mapa Rápido do Cockpit

A tela foi pensada para caber sem rolagem em notebooks (`1366×768` ou maiores), dividida em **4 áreas fixas**:

![Visão geral do cockpit em funcionamento com Mistério, Cargueiro Industrial, Camadas e Painel do Warden](./screenshots/02-cockpit-visao-geral.png)

| Área | Onde fica | Para que serve |
|---|---|---|
| **1. Barra Superior (Topbar)** | Topo da tela | `INICIAR SESSÃO` / `ÁUDIO ATIVO`, **`MIXER`**, volume **`MST` (Master)**, **`BIBLIOTECA`**, **Configurações (⚙)** e **`PANIC MUTE`** (sempre visível no canto direito). |
| **2. Barra de Presets** | Logo abaixo da Topbar | Abas das suas cenas salvas (`01. Doca de Carga`, `02. Corredor Escuro`...), botões **`+ PREPARAR`** (edição em silêncio), **`+ PRESET`** (salva o estado atual) e o seletor **`[ SOM | AMBOS | WARDEN ]`** (alterna o foco entre os painéis). |
| **3. Sound Manager** | Área principal (esquerda/centro) | **Roda de Mood + Combate**, **Ambiente & Camadas** e **Sons Únicos (SFX) + Stinger**. |
| **4. Apoio do Warden** | Coluna direita (recolhível) | Abas **`CENA`**, **`TRIPULAÇÃO`** e **`BESTIÁRIO`**. |

> [!TIP]
> A cor de destaque da interface (bordas, sliders e aba ativa) acompanha automaticamente o clima escolhido na Roda de Mood — facilitando saber o estado da cena de relance em mesas com pouca luz.

---

## 3. Música: Roda de Mood, Modo Silêncio e Combate

A **Roda de Mood** organiza as músicas por clima emocional (sem você precisar procurar arquivos por nome):

- **8 zonas na borda:** *Rotina*, *Mistério*, *Caçada*, *Pânico*, *Horror*, *Tragédia*, *Isolamento* e *Paranoia*.
- **1 zona central:** **`SILÊNCIO`**.

### Como usar a Roda
- **Clique simples em uma zona:** faz transição suave (*crossfade* de 2–4 s) para uma faixa daquela zona. Ao final da música, outra faixa da mesma zona entra automaticamente.
- **Arrastar pela roda:** enquanto você arrasta o cursor, a música **não** troca imediatamente — a nova zona só é confirmada ao **soltar** ou ficar **0,6 s parado** sobre ela. Isso evita trocas acidentais passando por outras zonas.

### Modo `SILÊNCIO` (centro da roda)
Ideal para momentos de tensão dramática ou quando você quer deixar apenas um som pontual tocando.

![Modo Silêncio ativo na Roda de Mood exibindo o badge Silenciado pelo Mood no Ambiente](./screenshots/03-modo-silencio.png)

Ao clicar em **`SILÊNCIO`**:
- A **Música**, o **Som Base do Ambiente** e os **Elementos** fazem *fade-out* suave até silenciar por completo (o bloco de Ambiente mostra o aviso **`SILENCIADO PELO MOOD`**);
- **Camadas livres (slots 1–4)** e **Sons Únicos (SFX / Stinger)** continuam **100% disponíveis e audíveis** (por exemplo: deixar só *Ping de Radar* ou disparar *Batimento Cardíaco*).
- Assim que você sair de `SILÊNCIO` para qualquer zona da borda (ou ativar o Combate), o Ambiente volta suavemente no volume em que estava.

### Modo Combate (1 clique)
Quando a ação estoura na mesa, clique em **`MODO COMBATE`** logo abaixo da roda:

![Modo Combate ativo com tema vermelho, roda travada e botão de retorno à zona anterior](./screenshots/04-modo-combate.png)

- A trilha faz *crossfade* rápido (`≤ 1,5 s`) para a playlist de combate;
- A interface assume o **vermelho crítico** e a roda fica **travada** (evitando toques acidentais na adrenalina);
- Para encerrar o combate, clique em **`SAIR DO COMBATE (<ZONA ANTERIOR>)`** — o som retorna exatamente para o clima em que a cena estava antes.

---

## 4. Ambiente, Som Base, Elementos e Camadas

O bloco **AMBIENTE & CAMADAS** controla a paisagem sonora de fundo da cena, separada da música:

1. **Estado da Nave (Variantes):** alterne em 1 clique entre **`NORMAL`**, **`EMERGÊNCIA`** e **`SEM ENERGIA`** (se um ambiente não tiver determinada variante, o botão fica desabilitado).
2. **Seletor rápido de Som Base (`BASE`):** mostra qual áudio base está tocando na variante atual e permite **trocar o Som Base ao vivo** com *crossfade* suave direto pelo menu suspenso.
3. **Intensidade (`INTENS.`):** ajusta o volume do Som Base e dos Elementos com curva perceptual suave (ajuste fino nos volumes baixos).
   - > [!TIP]
     > Passe o mouse sobre qualquer slider (Intensidade, Camadas, Mixer ou Master) e use a **rodinha do mouse** para ajuste fino (`±2%`, ou segure **`Shift`** para `±0,5%`).
4. **Elementos Contextuais (até 5 botões):** sons próprios daquele ambiente (ex.: *Ventilação*, *Vapor*, *Casco*). Clique para ligar/desligar suavemente.
5. **Camadas Livres (4 slots):** clique em **`+ ADICIONAR CAMADA`** para sobrepor qualquer loop independente do ambiente (ex.: *Estática de Rádio*, *Ping de Radar*, *Comunicações NASA*, *Respiração EVA*), com botão `ON/OFF` e volume próprio em cada slot.

### Trocar ou Criar Ambientes Personalizados
Clique em **`TROCAR AMBIENTE ▸`** para abrir o **Catálogo de Ambientes** na lateral esquerda (sem cobrir a Barra Superior nem o `PANIC MUTE`):

![Catálogo de Ambientes aberto com filtros por categoria e botão Criar Ambiente](./screenshots/05-catalogo-ambientes.png)

- Filtre por categoria (`NAVE`, `ESTAÇÃO`, `SUPERFÍCIE`, `CUSTOM`, `★ FAV`) ou use a busca por nome;
- Clique em **`+ CRIAR AMBIENTE`** para montar o seu próprio ambiente personalizado: dê um nome, escolha a categoria, selecione o **Som Base (`Normal`)**, adicione variantes opcionais (`Emergência` / `Sem Energia`) e escolha até **5 Elementos contextuais**.
- Ambientes personalizados ficam salvos no banco local, podem ser editados/excluídos a qualquer momento e já aparecem nos Presets de Cena.

---

## 5. Sons Únicos (SFX) e Stinger

O bloco **SONS ÚNICOS** dispara efeitos rápidos por cima da música e do ambiente, sem interromper nada:

- **Disparo imediato:** clique em qualquer card para tocar o efeito (vários SFX podem tocar ao mesmo tempo). Enquanto o som toca, o fundo do card **preenche suavemente** acompanhando a duração real do áudio e limpa ao terminar.
- **Modo Loop (`∞`):** cada card tem um botão de loop no canto superior direito (temporário na sessão — não é salvo no banco). Marcar o `∞` não dispara o som; com ele ativo, o **1º clique** no card inicia o efeito em loop contínuo (com preenchimento cíclico em destaque ciano), e o **2º clique** no mesmo card (ou desmarcar o `∞`) encerra suavemente com fade-out curto.
- **Filtros e Busca:** filtre por **`TODOS`**, **`★ FAV`**, **`NAVE`**, **`ALERTA`**, **`CRIATURA`**, **`HUMANO`** e **`AMBIENTE`**, ou digite na caixa **`Buscar SFX...`**.
- **Favoritos (`★`):** clique na estrela no canto do card para destacar seus efeitos mais usados (os favoritos ficam salvos mesmo após fechar o app).
- **Botão `STINGER`:** sempre fixo na base do módulo para picos de terror ou revelações. Quando o *ducking* está ligado nas Configurações, o Stinger abaixa brevemente a música (`−6 dB` por 2 s) para dar máximo impacto.

![Grade de Sons Únicos exibindo preenchimento visual de progresso e toggle de Loop ativo](./screenshots/10-sfx-loop-e-progresso.png)

---

## 6. Presets de Cena e Edição em Silêncio (*Blind Edit*)

Os **Presets de Cena** salvam uma "fotografia" completa da cena (Mood, Combate, Ambiente, Variante, Intensidade, Elementos, Camadas, Volumes, Objetivo e Ameaça/Clock) em abas sempre visíveis no topo.

- **Trocar de cena:** 1 clique na aba aplica tudo com transição suave.
- **Indicador de alteração (`●`):** se você ajustar algo manualmente durante a cena, um ponto âmbar aparece na aba e o botão **`ATUALIZAR PRESET`** fica disponível (ele sempre pede confirmação antes de sobrescrever).
- **Menu da aba (`⋮`):** permite **Editar em silêncio**, **Renomear**, **Duplicar**, **Mover** ou **Excluir** o preset.

### Preparar a próxima cena sem interromper o som atual (*Blind Edit*)
Clique em **`+ PREPARAR`** na barra de presets (ou **`Editar em silêncio`** no menu `⋮` de qualquer aba):

![Editor de Presets em Silêncio mostrando o aviso Editando em Silêncio e os botões Salvar e Salvar e Iniciar Agora](./screenshots/06-editor-presets-silencio.png)

> [!IMPORTANT]
> Enquanto o aviso **`● EDITANDO EM SILÊNCIO`** estiver aberto, **nenhuma alteração feita no editor muda o áudio que está tocando na mesa**. A Barra Superior e o **`PANIC MUTE`** continuam 100% clicáveis.

Ao terminar de configurar o rascunho, escolha:
- **`SALVAR`:** grava o preset na barra de abas **sem mexer no som atual** (fica pronto para quando você quiser disparar);
- **`▶ SALVAR E INICIAR AGORA`:** salva e já aplica o preset completo ao vivo em 1 clique.

---

## 7. Apoio do Warden (Cena, Tripulação e Bestiário)

A coluna da direita concentra a consulta rápida da sessão. Use o seletor **`[ SOM | AMBOS | WARDEN ]`** no canto direito da Barra de Presets para alternar o foco em 1 clique: **`SOM`** expande o Sound Manager (recolhendo o Warden à direita), **`AMBOS`** exibe os dois lado a lado (padrão) e **`WARDEN`** transforma o Apoio do Warden na área principal (mantendo o Mood ativo no trilho esquerdo e áudio tocando normalmente). Clicar no botão **`◂`** ou **`▸`** de qualquer trilho recolhido retorna para **`AMBOS`**.

- **Aba `CENA`:** exibe o **Objetivo** e a **Ameaça / Clock** ligados ao preset ativo + bloco de **Múltiplas Notas** organizáveis com busca rápida (`Buscar nota...`), filtros por categoria (**`TODAS`**, **`SESSÃO`**, **`LOCAL`**, **`NPC`**, **`PISTA`**, **`GERAL`**), botão **`+ NOVA`**, título editável inline, vínculo opcional a um Preset de Cena, botão **`×`** para excluir e salvamento automático (`● SALVANDO...` → `● SALVO` em até 2 s) sem perder o foco nem alterar o áudio ao vivo.
- **Aba `TRIPULAÇÃO`:** cards compactos com ajuste de **Health**, **Wounds** e **Stress** (mínimo `2`, conforme *Mothership 1e*) em 1 clique nos botões **`−` / `+`** (sem abrir modais). Você pode adicionar tags de condição digitando e apertando **`Enter`** e registrar o último resultado da Tabela de Pânico direto no card.
- **Aba `BESTIÁRIO`:** cadastro e busca rápida das criaturas da sua aventura (nasce vazio por padrão; você cadastra suas próprias ameaças com Combat, Instinct, HP/Wounds, Dano e notas táticas).

![Painel do Warden expandido em 2 colunas Master-Detail com Sound Manager recolhido no trilho esquerdo e múltiplas notas categorizadas](./screenshots/09-warden-expandido-notas.png)

![Painel do Warden na aba Tripulação e Popover do Mixer de Canais aberto](./screenshots/07-warden-tripulacao-e-mixer.png)

---

## 8. Mixer, Panic Mute e Recuperação

Na Barra Superior (sempre acessível):

- **`MIXER`:** abre o painel com volumes independentes para **Música**, **Ambiente** e **SFX** (como na imagem acima), além do controle **`MST` (Master)** sempre visível na barra.
- **`PANIC MUTE` (vermelho, canto superior direito):** silencia **tudo** em menos de `100 ms` (ideal se precisar falar algo importante fora do jogo ou interromper um som alto). Clicar novamente devolve o áudio suavemente em `1 s`.
- **Recuperação pós-F5:** se você recarregar a página ou fechar o navegador por acidente, o Warden Desk restaura automaticamente sua cena, volumes, notas e tripulação em segundos e exibe **`RETOMAR SESSÃO`** — basta 1 clique para o áudio voltar de onde parou.

### Atalhos de Teclado Rápidos
Quando o cursor **não** estiver digitando em um campo de texto (busca, notas, modais ou editor de presets):

| Tecla | Ação |
|---|---|
| **`Space`** | Alterna **`PANIC MUTE`** |
| **`C`** | Alterna **`MODO COMBATE`** |
| **`S`** | Dispara o **`STINGER`** ativo |
| **`1` – `9`** | Dispara os **9 primeiros SFX favoritos** (na ordem em que aparecem, respeitando o modo `∞` Loop se ativo) |

---

## 9. Biblioteca, Créditos e Configurações

### Biblioteca & Créditos (`BIBLIOTECA`)
Mostra o diagnóstico completo dos arquivos carregados da sua pasta `WARDEN_AUDIO_DIR`, quantos estão `OK`, se há algum arquivo ausente/corrompido e a lista de **Créditos e Licenças** (CC0 / CC-BY / NASA / etc.).

![Modal Biblioteca de Áudio e Créditos exibindo 184 ativos validados sem erros, avisos ou órfãos](./screenshots/08-biblioteca-e-creditos.png)

- Use **`REVALIDAR`** sempre que adicionar arquivos novos sem reiniciar o servidor.
- Use **`COPIAR CRÉDITOS (MD)`** se quiser colar as atribuições CC-BY em descrições de vídeo/stream.

### Configurações (`⚙`)
Permite ajustar sem precisar editar arquivos:
- **Duração do Crossfade** de música e ambiente (`2,0 s` a `4,0 s`);
- **Duração do Crossfade de Combate** (`0,2 s` a `1,5 s`);
- **Ativar/Desativar Ducking do Stinger** (`−6 dB` na música por `2 s` ao disparar o Stinger).

---

## 10. Como Adicionar Novos Sons e Packs

Os arquivos de áudio ficam centralizados em `audio-library\` (fora do Git pelo `.gitignore`). Para adicionar novas músicas, ambientes ou SFX sem perder os já existentes:

1. Coloque os arquivos baixados nas subpastas de `audio-library\inbox\`:
   - Músicas: `inbox\music\<zona>\` (`routine`, `mystery`, `hunt`, `panic`, `horror`, `tragedy`, `isolation`, `paranoia`, `combat`)
   - Ambientes / Elementos / Camadas: `inbox\ambience\`, `inbox\elements\`, `inbox\layers\`
   - SFX: `inbox\sfx\<categoria>\` (`ship_mech`, `alert_combat`, `creature_horror`, `human`, `ambience`)
   - Stingers: `inbox\stingers\`
2. Rode o comando de ingestão incremental (trocando `--source` por `tabletop-audio`, `sonniss`, `incompetech`, `white-bat` ou `freesound`):

```powershell
.venv\Scripts\python.exe scripts/import_drop.py --inbox "audio-library\inbox" --output "audio-library\processed" --source incompetech --reload
```

O script normaliza o volume automaticamente, converte para OGG Opus 48 kHz, corta silêncios de SFX, aplica *loop crossfade* em ambientes/camadas, atualiza o `library.yaml` preservando tudo o que já existe e recarrega o cockpit ao vivo.

> [!TIP]
> Consulte o [Guia de Curadoria Pro](../discovery/05-guia-curadoria-pro.md) para ver uma seleção de faixas e packs recomendados de *Tabletop Audio*, *Sonniss GDC*, *Incompetech*, *White Bat Audio* e *Freesound*.

---

## 11. Dicas Rápidas e Solução de Problemas

| Situação | O que fazer |
|---|---|
| **Abri o app mas não sai som** | Clique em **`INICIAR SESSÃO`** (ou **`RETOMAR SESSÃO`**) na Barra Superior e confira se **`PANIC MUTE`** não está ativo. |
| **O Ambiente não toca quando estou em `SILÊNCIO`** | Comportamento esperado! O centro **`SILÊNCIO`** silencia Música, Som Base e Elementos. Clique em qualquer zona da borda (ou ative Combate) para o ambiente voltar. |
| **Quero acessar pelo celular na mesma Wi-Fi** | Suba com `$env:WARDEN_HOST = "0.0.0.0"; uv run warden-desk --no-browser` e acesse `http://<IP-DO-SEU-PC>:8420` no navegador do celular (na horizontal). |
| **Preciso investigar algum erro de sessão** | O Warden Desk grava automaticamente logs do servidor e erros do navegador (`[CLIENT]`) em `data/warden_desk.log`. |
| **Quero fazer backup dos meus presets, tripulação e notas** | Basta copiar o arquivo `data/warden_desk.db`. |
