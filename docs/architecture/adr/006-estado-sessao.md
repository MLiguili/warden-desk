# ADR-006: Fonte da Verdade do Estado da Sessão

| Campo | Valor |
|---|---|
| **Status** | ✅ Aprovado |
| **Data** | 2026-12-08 |
| **Decisores** | Arquiteto de Software · PM |
| **Relacionados** | ADR-002, ADR-003, ADR-007 |

## Contexto

O Warden Desk precisa manter o estado completo do mix em tempo real (zona ativa, modo combate, ambiente, variante, intensidade, elementos ativos, camadas, volumes, preset ativo, flag de preset modificado, estado de pausa/panic) e recuperá-lo em **< 3 s após F5 ou reabertura** (NF6 / D6). Além disso, na **Fase 2**, queremos permitir **controle remoto pelo celular na LAN** (2 clientes observando e comandando a mesma sessão), sem implementar WebSockets agora no MVP.

## Opções Consideradas

1. **Híbrido orientado a estado desejado: Front-end como autoridade em tempo real + Snapshot sincronizado no Backend (SQLite) com debounce**
   - No MVP (1 cliente), o `StateStore` no front-end aplica mudanças localmente de forma instantânea (0 ms de latência de rede para o motor de áudio) e persiste o snapshot do estado desejado em `PUT /api/session-state` com debounce de **500 ms** (e imediato em troca de preset/combate/zona + `navigator.sendBeacon` no `beforeunload`).
   - Ao dar F5, o front-end carrega `GET /api/session-state` (e usa `sessionStorage` apenas como cache otimista imediato) e exibe "Retomar Sessão".
2. **Apenas `localStorage` no navegador**
   - Simples, mas quebra o desacoplamento, não sobrevive à troca de navegador/porta e bloqueia o controle remoto na Fase 2 (o servidor não conhece o estado atual).
3. **Backend como autoridade síncrona com WebSocket desde o MVP**
   - Ideal para multi-cliente, porém adiciona complexidade de reconexão, concorrência e estado distribuído desnecessária para a M1/M2.

## Decisão

Adotar a **Opção 1**: **Estado desejado persistido no Backend (`EstadoSessao` no SQLite) como fonte durável da verdade**, com **mutação otimista local no `StateStore` do front-end** e contrato preparado para WebSocket na Fase 2.

### Separação entre Estado Durável e Estado Efêmero
- **Persistido no backend (`PUT /api/session-state`):** `active_campaign_id`, `active_preset_id`, `is_preset_modified`, `mood_zone_id`, `combat_mode`, `previous_mood_zone_id`, `environment_id`, `variant_key`, `intensity`, `active_element_ids`, `active_layers` (slots 1–4 com asset + volume + enabled), `volumes` (`master`, `music`, `ambience`, `sfx`), `is_paused`, `is_panic_muted`, `version` (inteiro monotônico para concorrência otimista).
- **Efêmero (apenas memória do motor no navegador):** `audioLocked`, `crossfadeProgress`, `currentTrackId`, `loadingProgress`, `activeSfxVoices`.

### Estratégia de Persistência e Recuperação (NF6)
- **Frequência:** debounce de **500 ms** para sliders contínuos (volumes, intensidade) e persistência **imediata** (< 100 ms) para ações discretas (troca de zona, combate, ambiente, variante, preset, elementos, camadas, panic).
- **Saída/Reload:** handler `visibilitychange` / `pagehide` envia o último estado pendente via `fetch(..., { keepalive: true })`.
- **Recuperação pós-F5 (< 3 s):** no boot, `GET /api/session-state` retorna o último snapshot em ~5 ms (SQLite local). A UI renderiza imediatamente no estado salvo e apresenta o botão **"Retomar Sessão"**, que destrava o `AudioContext` e inicia o mix exatamente onde parou.

### Impacto na Fase 2 (Controle Remoto via LAN)
Como o estado desejado já vive no backend sob um schema único (`SessionState`) com campo `version`, adicionar controle remoto pelo celular na Fase 2 **não exigirá reescrever o motor de áudio nem a UI**:
- O notebook do Warden atuará como **Audio Host** conectado a `WS /api/ws/session`.
- O celular na LAN atuará como **Controller** (sem áudio local), enviando mutações (`PATCH /api/session-state` ou comando WS) ao backend.
- O backend incrementa `version`, persiste no SQLite e faz *broadcast* do delta para o `StateStore` de todos os clientes conectados; o notebook reage à mudança no `StateStore` acionando o `AudioEngine`.

## Consequências

- **Positivas:** Resposta instantânea (0 ms) na UI e no áudio durante o MVP; recuperação confiável pós-F5 e entre reinícios do servidor; caminho limpo e incremental para controle remoto na Fase 2.
- **Negativas / Trade-offs:** No MVP, se duas abas do mesmo navegador forem abertas simultaneamente, a última escrita vence (mitigado opcionalmente com `BroadcastChannel` ou aviso de aba duplicada no futuro).
