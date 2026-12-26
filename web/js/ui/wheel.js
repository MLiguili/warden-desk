/**
 * Módulo UI da Roda de Mood (Spec E4):
 * - 8 setores periféricos de 45° + círculo central (`silence`)
 * - Debounce de 600 ms durante arrasto contínuo com anel visual no puck
 * - Trava e retorno do Modo Combate
 * - Aviso em zona vazia sem interromper música atual
 * - Tema dinâmico `body[data-mood]` / `body[data-combat]`
 */
import { showToast } from "./toast.js";

const RING_ZONE_IDS = [
  "routine",
  "mystery",
  "hunt",
  "panic",
  "horror",
  "tragedy",
  "isolation",
  "paranoia",
];

const SHORT_LABELS = {
  routine: "ROTINA",
  mystery: "MISTÉRIO",
  hunt: "CAÇADA",
  panic: "PÂNICO",
  horror: "HORROR",
  tragedy: "TRAGÉDIA",
  isolation: "ISOLAM.",
  paranoia: "PARANOIA",
  silence: "SILÊNCIO",
  combat: "COMBATE",
};

const CX = 120;
const CY = 120;
const R_OUT = 108;
const R_CENTER = 31;

/**
 * Controlador da Roda de Mood SVG e Modo Combate.
 */
export class MoodWheelUI {
  /**
   * @param {{
   *   store: import("../state-store.js").StateStore,
   *   engine: import("../audio-engine/index.js").AudioEngine,
   *   onZoneConfirmed?: (zoneId: string) => void,
   *   onCombatToggled?: (enabled: boolean) => void
   * }} deps
   */
  constructor({ store, engine, onZoneConfirmed, onCombatToggled }) {
    this.store = store;
    this.engine = engine;
    this.onZoneConfirmed = onZoneConfirmed;
    this.onCombatToggled = onCombatToggled;

    this.svg = document.getElementById("moodWheelSvg");
    this.titleEl = document.getElementById("moodZoneTitle");
    this.trackEl = document.getElementById("moodTrackLabel");
    this.xfadeBar = document.getElementById("xfadeBar");
    this.xfadeMeta = document.getElementById("xfadeMeta");
    this.combatBtn = document.getElementById("btnCombat");
    this.combatBtnLabel = document.getElementById("combatBtnLabel");
    this.combatReturnHint = document.getElementById("combatReturnHint");

    this.isDragging = false;
    this.debounceTimer = null;
    this.pendingStartAt = 0;
    this.puckPos = { x: CX, y: CY };

    this._bindEvents();
  }

  /** Registra listeners de ponteiro, teclado e eventos `engine:*`. @private */
  _bindEvents() {
    this.svg.addEventListener("pointerdown", (e) => {
      const { session, audioLocked } = this.store.state;
      if (session.combat_mode) return;
      if (audioLocked) {
        showToast("Áudio bloqueado — clique em INICIAR SESSÃO para destravar.", "warn");
        return;
      }
      this.isDragging = true;
      this.svg.setPointerCapture(e.pointerId);
      const pos = this._pointerToWheel(e);
      this.puckPos = pos;
      const hit = this._hitTest(pos.x, pos.y);
      this.store.update({ pendingZoneId: hit });
      this._scheduleDebounce(hit);
      this.render();
    });

    this.svg.addEventListener("pointermove", (e) => {
      if (!this.isDragging || this.store.state.session.combat_mode) return;
      const pos = this._pointerToWheel(e);
      this.puckPos = pos;
      const hit = this._hitTest(pos.x, pos.y);
      if (hit !== this.store.state.pendingZoneId) {
        this.store.update({ pendingZoneId: hit });
        this._scheduleDebounce(hit);
      }
      this.render();
    });

    const finishDrag = () => {
      if (!this.isDragging) return;
      this.isDragging = false;
      const pending = this.store.state.pendingZoneId;
      if (pending) {
        this._confirmZone(pending);
      }
    };

    this.svg.addEventListener("pointerup", finishDrag);
    this.svg.addEventListener("pointercancel", () => {
      this.isDragging = false;
      if (this.debounceTimer) clearTimeout(this.debounceTimer);
      this.store.update({ pendingZoneId: null });
      this.snapPuckToZone(this.store.state.session.mood_zone_id);
      this.render();
    });

    this.combatBtn.addEventListener("click", async () => {
      const { session, audioLocked } = this.store.state;
      if (audioLocked) {
        showToast("Áudio bloqueado — clique em INICIAR SESSÃO para destravar.", "warn");
        return;
      }
      const nextCombat = !session.combat_mode;
      const prevZone = nextCombat
        ? session.mood_zone_id
        : session.previous_mood_zone_id || session.mood_zone_id;

      this.store.updateSession({
        combat_mode: nextCombat,
        previous_mood_zone_id: prevZone,
        mood_zone_id: nextCombat ? session.mood_zone_id : prevZone,
      });
      await this.engine.setCombatMode(nextCombat);
      if (this.onCombatToggled) this.onCombatToggled(nextCombat);
      this.render();
    });

    this.engine.addEventListener("engine:trackChanged", (e) => {
      const { title } = e.detail;
      this.store.update({ currentTrackTitle: title || "Sem música / Drone mínimo" });
      this.render();
    });

    this.engine.addEventListener("engine:crossfadeProgress", (e) => {
      const { channel, progress, active } = e.detail;
      if (channel !== "music") return;
      const pct = Math.round(progress * 100);
      if (active) {
        this.xfadeBar.classList.add("is-running");
        this.xfadeBar.style.width = `${pct}%`;
        this.xfadeMeta.textContent = `TRANSITANDO ${pct}%`;
      } else {
        this.xfadeBar.style.width = "100%";
        setTimeout(() => {
          this.xfadeBar.classList.remove("is-running");
          this.xfadeBar.style.width = "0%";
          const cfgSec = this.store.state.config.crossfade_seconds || 3.0;
          this.xfadeMeta.textContent = `XFADE ${Number(cfgSec).toFixed(1)}s`;
        }, 220);
      }
    });

    this.store.addEventListener("state:changed", () => this.render());
  }

  /** Agenda confirmação automática após 600 ms parado na mesma zona. @private */
  _scheduleDebounce(zoneId) {
    if (this.debounceTimer) clearTimeout(this.debounceTimer);
    this.pendingStartAt = performance.now();
    this.debounceTimer = setTimeout(() => {
      if (this.isDragging && this.store.state.pendingZoneId === zoneId) {
        this._confirmZone(zoneId);
      }
    }, 600);
  }

  /** Confirma zona selecionada respeitando regra de zona vazia (PRD A2 / E4). @private */
  async _confirmZone(targetId) {
    if (this.debounceTimer) clearTimeout(this.debounceTimer);
    this.store.update({ pendingZoneId: null });

    const zones = this.store.state.library.zones || [];
    const zoneMeta = zones.find((z) => z.id === targetId);
    const label = SHORT_LABELS[targetId] || zoneMeta?.name || targetId.toUpperCase();

    if (targetId !== "silence" && (!zoneMeta || zoneMeta.track_count === 0)) {
      showToast(`Zona ${label} sem faixas cadastradas — mantendo trilha atual.`, "warn");
      this.snapPuckToZone(this.store.state.session.mood_zone_id);
      this.render();
      return;
    }

    this.snapPuckToZone(targetId);
    if (targetId !== this.store.state.session.mood_zone_id) {
      this.store.updateSession({ mood_zone_id: targetId });
      await this.engine.setMoodZone(targetId);
      if (this.onZoneConfirmed) this.onZoneConfirmed(targetId);
    }
    this.render();
  }

  /** Posiciona o puck no centro geométrico da zona informada. */
  snapPuckToZone(zoneId) {
    if (!zoneId || zoneId === "silence") {
      this.puckPos = { x: CX, y: CY };
      return;
    }
    const idx = RING_ZONE_IDS.indexOf(zoneId);
    if (idx < 0) {
      this.puckPos = { x: CX, y: CY };
      return;
    }
    const rad = ((idx * 45 - 90) * Math.PI) / 180;
    this.puckPos = {
      x: CX + 68 * Math.cos(rad),
      y: CY + 68 * Math.sin(rad),
    };
  }

  /** Converte evento de ponteiro para coordenadas locais do viewBox `240x240`. @private */
  _pointerToWheel(e) {
    const rect = this.svg.getBoundingClientRect();
    let x = ((e.clientX - rect.left) / rect.width) * 240;
    let y = ((e.clientY - rect.top) / rect.height) * 240;
    const dx = x - CX;
    const dy = y - CY;
    const dist = Math.hypot(dx, dy);
    if (dist > R_OUT - 10) {
      const scale = (R_OUT - 10) / dist;
      x = CX + dx * scale;
      y = CY + dy * scale;
    }
    return { x, y };
  }

  /** Hit-test polar para 8 setores periféricos + centro `silence`. @private */
  _hitTest(x, y) {
    const dx = x - CX;
    const dy = y - CY;
    if (Math.hypot(dx, dy) <= R_CENTER) return "silence";
    const deg = ((Math.atan2(dx, -dy) * 180) / Math.PI + 360) % 360;
    const idx = Math.floor(((deg + 22.5) % 360) / 45);
    return RING_ZONE_IDS[idx];
  }

  /** Gera o comando SVG `d` de um setor circular. @private */
  _sectorPath(startDeg, endDeg) {
    const toRad = (deg) => ((deg - 90) * Math.PI) / 180;
    const x1 = CX + R_OUT * Math.cos(toRad(startDeg));
    const y1 = CY + R_OUT * Math.sin(toRad(startDeg));
    const x2 = CX + R_OUT * Math.cos(toRad(endDeg));
    const y2 = CY + R_OUT * Math.sin(toRad(endDeg));
    return `M ${CX} ${CY} L ${x1.toFixed(1)} ${y1.toFixed(1)} A ${R_OUT} ${R_OUT} 0 0 1 ${x2.toFixed(1)} ${y2.toFixed(1)} Z`;
  }

  /** Renderiza a Roda SVG e atualiza o tema dinâmico do `<body>`. */
  render() {
    const { session, library, pendingZoneId, currentTrackTitle, config } = this.store.state;
    const zonesById = new Map((library.zones || []).map((z) => [z.id, z]));
    const activeId = session.mood_zone_id || "silence";
    const returnZoneId = session.previous_mood_zone_id || activeId;

    document.body.setAttribute("data-mood", session.combat_mode ? "combat" : activeId);
    document.body.setAttribute("data-combat", String(Boolean(session.combat_mode)));

    const soundRailMoodEl = document.getElementById("soundRailMood");
    if (soundRailMoodEl) {
      soundRailMoodEl.textContent = session.combat_mode
        ? "COMBATE"
        : SHORT_LABELS[activeId] || activeId.toUpperCase();
    }

    if (!this.xfadeBar.classList.contains("is-running")) {
      this.xfadeMeta.textContent = `XFADE ${Number(config.crossfade_seconds || 3.0).toFixed(1)}s`;
    }

    if (session.combat_mode) {
      this.titleEl.textContent = "COMBATE";
      this.trackEl.textContent = currentTrackTitle || "Playlist de Combate";
    } else if (pendingZoneId && pendingZoneId !== activeId) {
      const fromLabel = SHORT_LABELS[activeId] || activeId.toUpperCase();
      const toLabel = SHORT_LABELS[pendingZoneId] || pendingZoneId.toUpperCase();
      this.titleEl.textContent = `${fromLabel} ▸ ${toLabel}`;
      this.trackEl.textContent = "Solte ou aguarde 600ms...";
    } else {
      this.titleEl.textContent = SHORT_LABELS[activeId] || activeId.toUpperCase();
      this.trackEl.textContent =
        activeId === "silence"
          ? "Sem música / Drone mínimo"
          : currentTrackTitle || "Pronto para tocar";
    }

    const retLabel = SHORT_LABELS[returnZoneId] || returnZoneId.toUpperCase();
    this.combatReturnHint.textContent = `Retorna a: ${retLabel}`;
    this.combatBtnLabel.textContent = session.combat_mode
      ? `SAIR DO COMBATE (${retLabel})`
      : "MODO COMBATE";

    if (!this.isDragging) {
      this.snapPuckToZone(activeId);
    }

    let svgHtml = `<circle cx="${CX}" cy="${CY}" r="${R_OUT}" fill="var(--bg-void)" stroke="var(--border-strong)" stroke-width="2" />`;

    RING_ZONE_IDS.forEach((zoneId, idx) => {
      const zMeta = zonesById.get(zoneId);
      const trackCount = zMeta?.track_count ?? 0;
      const start = idx * 45 - 22.5;
      const end = idx * 45 + 22.5;
      const isActive = !session.combat_mode && activeId === zoneId;
      const isPending = !session.combat_mode && pendingZoneId === zoneId && zoneId !== activeId;
      const fill = isActive || isPending ? `var(--mood-${zoneId}-dim)` : "transparent";
      const stroke = isActive || isPending ? `var(--mood-${zoneId})` : "var(--border)";
      const cls = `wheel-sector ${isActive ? "is-active" : ""} ${isPending ? "is-pending" : ""}`;
      svgHtml += `<path class="${cls}" d="${this._sectorPath(start, end)}" style="fill:${fill};stroke:${stroke};" />`;

      const rad = ((idx * 45 - 90) * Math.PI) / 180;
      const lx = CX + (R_OUT - 22) * Math.cos(rad);
      const ly = CY + (R_OUT - 22) * Math.sin(rad) + 3;
      const lblCls = `wheel-label ${isActive ? "is-active" : ""} ${trackCount === 0 ? "is-empty" : ""}`;
      svgHtml += `<text class="${lblCls}" x="${lx.toFixed(1)}" y="${ly.toFixed(1)}">${SHORT_LABELS[zoneId]}</text>`;
    });

    const silActive = !session.combat_mode && activeId === "silence";
    const silPending = !session.combat_mode && pendingZoneId === "silence" && activeId !== "silence";
    svgHtml += `
      <circle cx="${CX}" cy="${CY}" r="${R_CENTER}"
        fill="${silActive || silPending ? "var(--mood-silence-dim)" : "var(--bg-panel)"}"
        stroke="${silActive || silPending ? "var(--border-strong)" : "var(--border-bright)"}"
        stroke-width="${silActive ? 2 : 1.5}"
        stroke-dasharray="${silPending ? "4 3" : "none"}" />
      <text class="wheel-label ${silActive ? "is-active" : ""}" x="${CX}" y="${CY + 3}">SILÊNCIO</text>
    `;

    const puckMood = pendingZoneId || activeId;
    const puckInCenter = Math.hypot(this.puckPos.x - CX, this.puckPos.y - CY) <= R_CENTER;
    if (puckInCenter) {
      if (this.isDragging) {
        svgHtml += `
          <circle cx="${this.puckPos.x.toFixed(1)}" cy="${this.puckPos.y.toFixed(1)}" r="9"
            fill="none" stroke="var(--mood-${puckMood})" stroke-width="2.5" />
        `;
      } else {
        svgHtml += `
          <circle cx="${CX}" cy="${CY}" r="${R_CENTER - 5}"
            fill="none" stroke="var(--mood-${puckMood})" stroke-width="2.5" />
        `;
      }
    } else {
      svgHtml += `
        <circle cx="${this.puckPos.x.toFixed(1)}" cy="${this.puckPos.y.toFixed(1)}" r="9"
          fill="var(--mood-${puckMood})" stroke="var(--bg-void)" stroke-width="2.5" />
      `;
    }
    this.svg.innerHTML = svgHtml;
  }
}
