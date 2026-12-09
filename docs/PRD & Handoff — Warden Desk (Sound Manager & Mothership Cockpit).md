# **PRD & Pacote de Handoff — Warden Desk (Sound Manager & Mothership Cockpit)**

**Status:** Pronto para Handoff (PM \-\> Arquiteto \-\> Tech Lead)  
**Stack Alvo (MVP):** Aplicação Web com FastAPI (Python) \+ HTML/CSS/JS  
Referência Visual / Mockup: warden-sound-cockpit.html (salvo no Google Drive)

---

# **1\. Visão do Produto & Contexto**

* **Visão:** Criar um cockpit unificado para o *Warden* (Mestre) de *Mothership*, combinando ambientação sonora sci-fi interativa (inspirada no SoundTale) com suporte rápido de campanha, tripulação e bestiário em uma única interface.  
* **Problema:** Durante sessões de *Mothership*, o mestre precisa alternar entre players de música/SFX, anotações de cena, fichas com *Health/Wounds/Stress* e consulta de ameaças. Trocar de ferramenta quebra o ritmo de tensão da mesa.  
* **Premissas de Produto:**  
  * **Modelo Web-First (MVP):** Não há exigência rígida de *offline-first* nesta etapa. Começamos como aplicação Web (FastAPI \+ HTML/CSS/JS) para acelerar iteração de UX, persistência e integração com biblioteca de áudios, mantendo o front-end desacoplado caso haja empacotamento Desktop futuro (ex.: Tauri ou pywebview).  
  * **Prioridade \#1 (Core):** O **Sound Manager** com alteração contínua de *Mood* sci-fi, camadas de ambiente e disparo instantâneo de *Sons Únicos* (SFX).  
  * **Prioridade \#2 (Apoio de Mesa):** Painel complementar do Warden para acompanhar avanço da cena/história, status da tripulação e bestiário.

---

# **2\. Requisitos Funcionais — MVP**

## **Frente 1: Sound Manager (Core)**

1. **Seletor Radial / 2D de Mood Sci-Fi:**  
   * Controle visual interativo onde arrastar/clicar no ponto (x, y) realiza *crossfade* contínuo entre estados emocionais/atmosféricos da cena (ex.: *Calmo/Rotina*, *Isolamento/Vazio*, *Inquieto/Paranóia*, *Tenso/Caçada*, *Pânico/Crise*).  
   * Exibição clara do *mood* resultante e coordenadas/pesos de mixagem.  
2. **Ambiente & Camadas (Layers):**  
   * Seleção de ambiente base em loop contínuo (ex.: *Cargueiro Industrial*, *Estação Orbital*, *Superfície Hostil*, *Sala de Máquinas*) com *slider* de intensidade.  
   * Slots de camadas adicionais (ex.: *Ventilação/Casco*, *Ping/Radar*, *Estática de Rádio*) com botão liga/desliga individual e controle de volume.  
3. **Sons Únicos & Efeitos Rápidos (SFX):**  
   * Grid de disparo imediato sobreposto ao ambiente, sem interromper a trilha/atmosfera base.  
   * Filtros por categoria (*Todos*, *Favoritos*, *Nave/Mecânica*, *Alerta/Combate*, *Criatura/Terror*) e busca instantânea por texto.  
   * Botão de destaque de ação rápida (*Stinger de Tensão / Alerta*).  
4. **Controles Globais & Presets de Cena:**  
   * *Play/Pause* global, *Master Volume* e *Panic Mute* (silenciamento imediato com retomada).  
   * Presets de cena que aplicam em 1 clique uma combinação salva de *Mood* \+ *Ambiente* \+ *Camadas* \+ contexto da cena.

## **Frente 2: Suporte do Warden (*Mothership*)**

1. **Aba Cena & História:** Objetivo atual da cena, ameaça/*clock* ativo e bloco de notas rápidas da sessão.  
2. **Aba Tripulação:** Lista compacta dos personagens com ajuste rápido (`+` / `-`) de *Health*, *Stress* e aplicação rápida de condições (ex.: *Frightened*, *Obsessed*, *Panic*).  
3. **Aba Bestiário:** Consulta rápida de criaturas/ameaças com atributos essenciais (*HP/Wounds*, *Instinct*, *Dano*) e comportamento tático.

---

# **3\. Requisitos Não Funcionais & Fora de Escopo (MVP)**

* **Baixa Latência Percebida:** Disparo de SFX imediato no navegador e transições suaves (*crossfade*) sem engasgos.  
* **Ergonomia de Sessão:** Interface escura de alto contraste para uso em ambientes com pouca luz.  
* **Fora de Escopo no MVP:**  
  * DAW/editor avançado de ondas sonoras ou síntese procedural complexa.  
  * Portal multiplayer em tempo real para jogadores editarem fichas remotamente.  
  * Roteamento avançado de múltiplas placas/saídas de áudio físicas (previsto apenas para fases futuras).

---

# **4\. Roadmap & Milestones (Pronto para GitHub)**

| Milestone | Objetivo | Entregáveis Principais |
| :---- | :---- | :---- |
| **M1: Fundamentos Web & Sound Manager Core** | Subir base FastAPI \+ UI e validar motor de áudio contínuo | Estrutura do repo, API base, seletor radial de *Mood* com *crossfade* real, *Ambiente* \+ *Camadas*, *Master* e *Panic Mute*. |
| **M2: Sons Únicos (SFX) & Presets de Cena** | Completar fluxo sonoro de sessão e salvamento de cenas | *Grid* de *Sons Únicos* com categorias/busca/favoritos, botão *Stinger*, *Presets de Cena* e persistência via backend. |
| **M3: Suporte do Warden (*Mothership*) & QA** | Integrar apoio de mesa e rodar sessão piloto | Abas *Cena & História*, *Tripulação* e *Bestiário* persistidas, revisão de UI/UX pós-teste em mesa real. |
| **Fase 2 (Pós-MVP)** | Produtividade e evolução | Atalhos de teclado globais na página, importação/exportação em Markdown, evolução visual alinhada ao companion e avaliação de empacotamento Desktop. |

---

# **5\. Backlog de Issues (Formato GitHub)**

## **Milestone 1 — M1: Fundamentos Web & Sound Manager Core**

* **\[PRD/Docs\] Consolidar PRD e referência de UI no repositório**  
  * *Critério de aceite:* README/docs com visão do produto, regras de negócio e referência ao mockup `warden-sound-cockpit.html`.  
* **\[Arch\] Estruturar projeto FastAPI \+ Frontend Web e modelo de dados**  
  * *Critério de aceite:* Servidor FastAPI servindo a UI estática/templates, endpoints REST iniciais e esquema de persistência definido.  
* **\[Audio\] Implementar Mood Radial 2D com crossfade contínuo**  
  * *Critério de aceite:* Arrastar o seletor ajusta proporcionalmente o ganho das faixas/estados associados sem cortes secos.  
* **\[Audio\] Implementar Ambiente Base, Camadas e Controles Master**  
  * *Critério de aceite:* Troca de ambiente em loop, *slider* de intensidade, toggle/volume por camada, *Master Volume* e *Panic Mute*.

## **Milestone 2 — M2: Sons Únicos (SFX) & Presets de Cena**

* **\[Audio\] Implementar Grid de Sons Únicos (SFX) com filtros e Stinger**  
  * *Critério de aceite:* Disparo sobreposto de múltiplos SFX, filtro por categoria, busca textual, favoritos e botão *Stinger*.  
* **\[Scenes\] Implementar Presets de Cena (Salvar / Carregar / Editar)**  
  * *Critério de aceite:* Trocar de cena aplica automaticamente *Mood* (x, y), ambiente, camadas e texto de contexto da cena.  
* **\[Backend\] Persistir biblioteca de áudios, presets e estado da sessão**  
  * *Critério de aceite:* Dados salvos no backend sobrevivem ao reload da página; diretório/fontes de áudio configuráveis.

## **Milestone 3 — M3: Suporte do Warden (*Mothership*) & Refino**

* **\[Warden\] Implementar painel de Cena & História**  
  * *Critério de aceite:* Edição e salvamento automático de objetivo, ameaça/*clock* e notas rápidas da sessão.  
* **\[Warden\] Implementar rastreador rápido da Tripulação**  
  * *Critério de aceite:* CRUD simples de tripulantes com incremento/decremento rápido de *Health*, *Stress* e tags de condição.  
* **\[Warden\] Implementar consulta rápida de Bestiário**  
  * *Critério de aceite:* Cadastro e busca rápida de ameaças com stats essenciais e notas táticas.  
* **\[QA\] Teste de sessão real e levantamento de melhorias da Fase 2**  
  * *Critério de aceite:* Checklist de validação concluído em uma sessão simulada/real de *Mothership*.

---

# **6\. Pacote de Handoff**

## **6.1. Handoff: PM \-\> Arquiteto de Software**

* **Contexto:** Produto Web em Python (**FastAPI**) \+ **HTML/CSS/JS** (evoluindo a partir do mockup `warden-sound-cockpit.html`), focado inicialmente no *Sound Manager* para RPG sci-fi (*Mothership*). Não há requisito rígido de *offline-first*.  
* **Decisões Esperadas da Arquitetura:**  
  1. **Estrutura do Projeto & Persistência:** Definir organização de pastas (`app/api`, `app/models`, `app/services`, `static/`), formato de persistência para o MVP (ex.: SQLite com SQLAlchemy/SQLModel ou JSON estruturado) e estratégia de configuração.  
  2. **Estratégia de Áudio & Streaming/Cache:** Definir como o FastAPI servirá arquivos de áudio (ex.: diretório local configurável \+ suporte a *Range requests* / cache no navegador) e como o motor Web Audio no front-end gerenciará *crossfade* multi-faixa e *pool* de SFX.  
  3. **Contrato de API:** Especificar os *schemas* (Pydantic) e endpoints REST para `scenes/presets`, `audio-library`, `crew`, `bestiary` e `session-notes`.  
  4. **Preparação para Evolução:** Garantir desacoplamento limpo entre API e front-end para permitir futura evolução visual (tema *Mothership* avançado) ou empacotamento Desktop sem reescrever regras de negócio.

## **6.2. Handoff: Arquiteto \-\> Tech Lead**

* **Entrada Esperada:** Arquitetura aprovada, modelo de dados, estrutura de pastas criada e contratos de API documentados.  
* **Responsabilidades do Tech Lead na Execução:**  
  1. Quebrar cada item das Milestones **M1, M2 e M3** em tarefas técnicas atômicas no GitHub Projects/Issues.  
  2. Garantir entregas em **fatias verticais funcionais** (priorizando ter som real tocando com *Mood* e SFX logo na M1/M2 antes de refinar telas secundárias).  
  3. Definir padrões de código (lint/formatação Python, organização modular do JS do player de áudio e testes básicos das rotas FastAPI).  
  4. Conduzir revisões técnicas e validar critérios de aceite antes de fechar cada Milestone.

