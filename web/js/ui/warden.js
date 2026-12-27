/**
 * Módulo UI do Painel Lateral do Warden (M3 — Épico F):
 * - Aba Cena & História (Objetivo/Ameaça + múltiplas Notas com categorias, busca e autosave <= 2 s)
 * - Aba Tripulação (DP9: Health, Wounds, Stress >= 2, Condições, Pânico sem modal)
 * - Aba Bestiário (nasce vazio por direitos autorais; CRUD + busca)
 */
import { showConfirmDialog } from "./dialog.js";
import { showToast } from "./toast.js";

const NOTE_CATEGORY_LABELS = {
  session: "SESSÃO",
  location: "LOCAL",
  npc: "NPC",
  clue: "PISTA",
  general: "GERAL",
};

/**
 * Controlador do painel lateral recolhível do Warden.
 */
export class WardenUI {
  /**
   * @param {{
   *   store: import("../state-store.js").StateStore,
   *   api: import("../api-client.js").ApiClient
   * }} deps
   */
  constructor({ store, api }) {
    this.store = store;
    this.api = api;

    this.autosaveBadge = document.getElementById("autosaveBadge");
    this.sceneObjective = document.getElementById("sceneObjective");
    this.sceneThreat = document.getElementById("sceneThreat");
    this.notesSearch = document.getElementById("notesSearch");
    this.btnNewNote = document.getElementById("btnNewNote");
    this.notesCatChips = document.getElementById("notesCatChips");
    this.notesList = document.getElementById("notesList");
    this.noteTitle = document.getElementById("noteTitle");
    this.noteCategory = document.getElementById("noteCategory");
    this.notePresetLink = document.getElementById("notePresetLink");
    this.btnDeleteNote = document.getElementById("btnDeleteNote");
    this.sceneNotes = document.getElementById("sceneNotes");

    this.crewFormContainer = document.getElementById("crewFormContainer");
    this.crewList = document.getElementById("crewList");

    this.bestiarySearch = document.getElementById("bestiarySearch");
    this.bestiaryFormContainer = document.getElementById("bestiaryFormContainer");
    this.bestiaryList = document.getElementById("bestiaryList");

    this.showCrewForm = false;
    this.showBestiaryForm = false;
    this.editingCreatureId = null;

    this.notesCategoryFilter = "all";
    this.notesSearchQuery = "";
    this.activeNoteId = null;
    this._lastPresetLinkKey = "";

    this._notesTimer = null;
    this._presetTextTimer = null;
    this._bestiaryTimer = null;

    this._bindEvents();
  }

  /** Registra listeners das abas, autosave e formulários inline. @private */
  _bindEvents() {
    document.querySelectorAll(".w-tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        const target = tab.dataset.wtab;
        this.store.update({ activeWardenTab: target });
        document.querySelectorAll(".w-tab").forEach((t) => t.classList.remove("is-active"));
        document.querySelectorAll(".w-pane").forEach((p) => p.classList.remove("is-active"));
        tab.classList.add("is-active");
        document.getElementById(`wpane-${target}`)?.classList.add("is-active");
      });
    });

    const onPresetSceneInput = () => {
      const presetId = this.store.state.session.active_preset_id;
      if (!presetId) return;
      this._setAutosaveStatus("saving");
      if (this._presetTextTimer) clearTimeout(this._presetTextTimer);
      this._presetTextTimer = setTimeout(async () => {
        try {
          const updated = await this.api.updatePreset(presetId, {
            scene_objective: this.sceneObjective.value,
            scene_threat_clock: this.sceneThreat.value,
          });
          const nextPresets = this.store.state.presets.map((p) =>
            p.id === presetId ? updated : p
          );
          this.store.update({ presets: nextPresets });
          this._setAutosaveStatus("saved");
        } catch {
          this._setAutosaveStatus("error", () => onPresetSceneInput());
        }
      }, 900);
    };

    this.sceneObjective.addEventListener("input", onPresetSceneInput);
    this.sceneThreat.addEventListener("input", onPresetSceneInput);

    this.sceneNotes.addEventListener("input", () => this._scheduleNotesSave());
    this.noteTitle?.addEventListener("input", () => this._scheduleNotesSave());
    this.noteCategory?.addEventListener("change", () => this._scheduleNotesSave(150));
    this.notePresetLink?.addEventListener("change", () => this._scheduleNotesSave(150));

    this.notesSearch?.addEventListener("input", (e) => {
      this.notesSearchQuery = e.target.value;
      this._renderNotesList();
    });

    this.notesCatChips?.querySelectorAll(".chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        this.notesCatChips.querySelectorAll(".chip").forEach((c) => c.classList.remove("is-active"));
        chip.classList.add("is-active");
        this.notesCategoryFilter = chip.dataset.ncat || "all";
        this._renderNotesList();
      });
    });

    this.btnNewNote?.addEventListener("click", () => this._createNewNote());
    this.btnDeleteNote?.addEventListener("click", () => this._deleteActiveNote());

    document.getElementById("btnToggleCrewForm").addEventListener("click", () => {
      this.showCrewForm = !this.showCrewForm;
      this._renderCrewForm();
    });

    document.getElementById("btnToggleBestiaryForm").addEventListener("click", () => {
      this.editingCreatureId = null;
      this.showBestiaryForm = !this.showBestiaryForm;
      this._renderBestiaryForm();
    });

    this.bestiarySearch.addEventListener("input", (e) => {
      const q = e.target.value;
      if (this._bestiaryTimer) clearTimeout(this._bestiaryTimer);
      this._bestiaryTimer = setTimeout(async () => {
        try {
          const items = await this.api.listBestiary(q);
          this.store.update({ bestiary: items });
        } catch (err) {
          showToast(err.message || "Falha ao buscar no Bestiário.", "warn");
        }
      }, 200);
    });

    this.store.addEventListener("state:changed", () => this.render());
  }

  /** Atualiza o badge de autosave (`saving` | `saved` | `error`). @private */
  _setAutosaveStatus(status, retryFn = null) {
    this.autosaveBadge.classList.remove("is-saving", "is-error");
    this.autosaveBadge.onclick = null;
    if (status === "saving") {
      this.autosaveBadge.classList.add("is-saving");
      this.autosaveBadge.textContent = "● SALVANDO...";
    } else if (status === "error") {
      this.autosaveBadge.classList.add("is-error");
      this.autosaveBadge.textContent = "! ERRO (TENTAR)";
      this.autosaveBadge.style.cursor = "pointer";
      if (retryFn) this.autosaveBadge.onclick = retryFn;
    } else {
      this.autosaveBadge.textContent = "● SALVO";
      this.autosaveBadge.style.cursor = "default";
    }
  }

  /** Retorna a nota ativa respeitando seleção manual e `is_current` do servidor. @private */
  _getActiveNote() {
    const notes = this.store.state.notes || [];
    if (this.activeNoteId) {
      const selected = notes.find((n) => n.id === this.activeNoteId);
      if (selected) return selected;
    }
    return notes.find((n) => n.is_current) || notes[0] || null;
  }

  /** Agenda autosave da nota ativa em <= 2 s (`900 ms` padrão). @private */
  _scheduleNotesSave(delayMs = 900) {
    this._setAutosaveStatus("saving");
    if (this._notesTimer) clearTimeout(this._notesTimer);
    this._notesTimer = setTimeout(() => {
      this._notesTimer = null;
      this._saveNotesNow();
    }, delayMs);
  }

  /** Salva imediatamente qualquer edição pendente antes de trocar ou criar nota. @private */
  async _flushPendingNoteSave() {
    if (!this._notesTimer) return;
    clearTimeout(this._notesTimer);
    this._notesTimer = null;
    await this._saveNotesNow();
  }

  /** Persiste título, categoria, vínculo opcional e conteúdo da nota ativa. @private */
  async _saveNotesNow() {
    const content = this.sceneNotes.value;
    const rawTitle = (this.noteTitle?.value || "").trim();
    const category = this.noteCategory?.value || "session";
    const presetId = this.notePresetLink?.value || null;
    const notes = this.store.state.notes || [];
    const current = this._getActiveNote();
    const campaignId = this.store.state.session.active_campaign_id;

    try {
      let saved;
      if (current) {
        saved = await this.api.updateNote(current.id, {
          title: rawTitle || current.title || "Sessão Atual",
          content,
          category,
          preset_id: presetId,
          is_current: true,
        });
        const nextNotes = notes.map((n) =>
          n.id === saved.id ? saved : { ...n, is_current: false }
        );
        this.activeNoteId = saved.id;
        this.store.update({ notes: nextNotes });
      } else {
        saved = await this.api.createNote({
          campaign_id: campaignId,
          title: rawTitle || "Sessão Atual",
          content,
          category,
          preset_id: presetId,
          is_current: true,
        });
        this.activeNoteId = saved.id;
        this.store.update({
          notes: [saved, ...notes.map((n) => ({ ...n, is_current: false }))],
        });
      }
      this._setAutosaveStatus("saved");
    } catch {
      this._setAutosaveStatus("error", () => this._saveNotesNow());
    }
  }

  /** Cria nova nota na categoria filtrada sem alterar o áudio ao vivo. @private */
  async _createNewNote() {
    await this._flushPendingNoteSave();
    const notes = this.store.state.notes || [];
    const campaignId = this.store.state.session.active_campaign_id;
    const defaultCategory =
      this.notesCategoryFilter !== "all" ? this.notesCategoryFilter : "session";

    try {
      const created = await this.api.createNote({
        campaign_id: campaignId,
        title: "Nova Nota",
        content: "",
        category: defaultCategory,
        preset_id: null,
        is_current: true,
      });
      this.activeNoteId = created.id;
      this.store.update({
        notes: [created, ...notes.map((n) => ({ ...n, is_current: false }))],
      });
      this.noteTitle?.focus();
      this.noteTitle?.select();
      this._setAutosaveStatus("saved");
    } catch (err) {
      showToast(err.message || "Falha ao criar nota.", "warn");
    }
  }

  /** Alterna a nota ativa persistindo `is_current` para restauração pós-F5. @private */
  async _selectNote(noteId) {
    if (this._getActiveNote()?.id === noteId) return;
    await this._flushPendingNoteSave();
    this.activeNoteId = noteId;
    const notes = this.store.state.notes || [];
    const nextNotes = notes.map((n) => ({ ...n, is_current: n.id === noteId }));
    this.store.update({ notes: nextNotes });
    try {
      const updated = await this.api.updateNote(noteId, { is_current: true });
      this.store.update({
        notes: (this.store.state.notes || []).map((n) =>
          n.id === updated.id ? updated : { ...n, is_current: false }
        ),
      });
    } catch {
      showToast("Não foi possível fixar a nota ativa.", "warn");
    }
  }

  /** Exclui a nota ativa após confirmação do Warden. @private */
  async _deleteActiveNote() {
    const current = this._getActiveNote();
    if (!current) return;
    const confirmed = await showConfirmDialog({
      title: "EXCLUIR NOTA",
      message: `Excluir a nota "${current.title}"?`,
      confirmLabel: "EXCLUIR",
    });
    if (!confirmed) return;
    if (this._notesTimer) {
      clearTimeout(this._notesTimer);
      this._notesTimer = null;
    }
    try {
      await this.api.deleteNote(current.id);
      const remaining = await this.api.listNotes(
        this.store.state.session.active_campaign_id || ""
      );
      this.activeNoteId = remaining.find((n) => n.is_current)?.id || remaining[0]?.id || null;
      this.store.update({ notes: remaining });
      this._setAutosaveStatus("saved");
      showToast(`Nota "${current.title}" removida.`, "ok");
    } catch (err) {
      showToast(err.message || "Falha ao excluir nota.", "warn");
    }
  }

  /** Sincroniza opções de Presets de Cena no seletor de vínculo da nota. @private */
  _renderNotePresetOptions(selectedPresetId) {
    if (!this.notePresetLink) return;
    const presets = this.store.state.presets || [];
    const key = presets.map((p) => `${p.id}:${p.name}`).join("|");
    if (key !== this._lastPresetLinkKey) {
      this._lastPresetLinkKey = key;
      this.notePresetLink.innerHTML = "";
      const emptyOpt = document.createElement("option");
      emptyOpt.value = "";
      emptyOpt.textContent = "— Sem cena —";
      this.notePresetLink.appendChild(emptyOpt);

      presets.forEach((preset) => {
        const opt = document.createElement("option");
        opt.value = preset.id;
        opt.textContent = preset.name;
        this.notePresetLink.appendChild(opt);
      });
    }
    if (document.activeElement !== this.notePresetLink) {
      this.notePresetLink.value = selectedPresetId || "";
    }
  }

  /** Renderiza a lista filtrada de notas da campanha na aba Cena. @private */
  _renderNotesList() {
    if (!this.notesList) return;
    const notes = this.store.state.notes || [];
    const presetsById = new Map((this.store.state.presets || []).map((p) => [p.id, p]));
    const activeNote = this._getActiveNote();
    const query = (this.notesSearchQuery || "").trim().toLowerCase();

    const filtered = notes.filter((note) => {
      const catOk =
        this.notesCategoryFilter === "all" || (note.category || "session") === this.notesCategoryFilter;
      const qOk =
        !query ||
        (note.title || "").toLowerCase().includes(query) ||
        (note.content || "").toLowerCase().includes(query);
      return catOk && qOk;
    });

    this.notesList.innerHTML = "";
    if (filtered.length === 0) {
      const empty = document.createElement("div");
      empty.className = "preset-empty-hint";
      empty.textContent =
        notes.length === 0 ? "Nenhuma nota ainda — clique em + NOVA." : "Nenhuma nota encontrada.";
      this.notesList.appendChild(empty);
      return;
    }

    filtered.forEach((note) => {
      const btn = document.createElement("button");
      btn.type = "button";
      const isActive = activeNote?.id === note.id;
      btn.className = `note-item ${isActive ? "is-active" : ""}`;
      btn.dataset.noteId = note.id;

      const titleSpan = document.createElement("span");
      titleSpan.className = "note-item-title";
      titleSpan.textContent = note.title || "Sem título";

      const metaSpan = document.createElement("span");
      metaSpan.className = "note-item-meta";

      if (note.preset_id && presetsById.has(note.preset_id)) {
        const linkHint = document.createElement("span");
        linkHint.className = "note-cat-pill";
        linkHint.textContent = "CENA";
        linkHint.title = `Vinculada a: ${presetsById.get(note.preset_id).name}`;
        metaSpan.appendChild(linkHint);
      }

      const catKey = note.category || "session";
      const catPill = document.createElement("span");
      catPill.className = `note-cat-pill note-cat-pill--${catKey}`;
      catPill.textContent = NOTE_CATEGORY_LABELS[catKey] || "SESSÃO";
      metaSpan.appendChild(catPill);

      btn.append(titleSpan, metaSpan);
      btn.addEventListener("click", () => this._selectNote(note.id));
      this.notesList.appendChild(btn);
    });
  }

  /** Renderiza todas as abas do Painel do Warden preservando foco em inputs ativos. */
  render() {
    this._renderSceneInputs();
    this._renderCrewList();
    this._renderBestiaryList();
  }

  /** Sincroniza campos da aba Cena & História quando não estão em edição. @private */
  _renderSceneInputs() {
    const { presets, session } = this.store.state;
    const activePreset = presets.find((p) => p.id === session.active_preset_id);
    if (activePreset) {
      if (document.activeElement !== this.sceneObjective) {
        this.sceneObjective.value = activePreset.scene_objective || "";
      }
      if (document.activeElement !== this.sceneThreat) {
        this.sceneThreat.value = activePreset.scene_threat_clock || "";
      }
    }

    const currentNote = this._getActiveNote();
    this._renderNotePresetOptions(currentNote?.preset_id || "");
    this._renderNotesList();

    if (this.btnDeleteNote) {
      this.btnDeleteNote.disabled = !currentNote;
    }

    if (currentNote) {
      if (this.noteTitle && document.activeElement !== this.noteTitle) {
        this.noteTitle.value = currentNote.title || "";
      }
      if (this.noteCategory && document.activeElement !== this.noteCategory) {
        this.noteCategory.value = currentNote.category || "session";
      }
      if (document.activeElement !== this.sceneNotes) {
        this.sceneNotes.value = currentNote.content || "";
      }
    } else {
      if (this.noteTitle && document.activeElement !== this.noteTitle) {
        this.noteTitle.value = "";
      }
      if (this.noteCategory && document.activeElement !== this.noteCategory) {
        this.noteCategory.value = "session";
      }
      if (document.activeElement !== this.sceneNotes) {
        this.sceneNotes.value = "";
      }
    }
  }

  /** Renderiza formulário inline de novo tripulante. @private */
  _renderCrewForm() {
    this.crewFormContainer.innerHTML = "";
    if (!this.showCrewForm) return;

    const form = document.createElement("form");
    form.className = "inline-form-card";
    form.innerHTML = `
      <div class="inline-form-grid">
        <input class="field-input" name="name" placeholder="Nome *" required />
        <input class="field-input" name="role_class" placeholder="Classe (ex.: Marine)" />
        <input class="field-input" name="health_max" type="number" min="1" value="15" placeholder="Health Máx" />
        <input class="field-input" name="wounds_max" type="number" min="1" value="2" placeholder="Wounds Máx" />
      </div>
      <div class="modal-actions">
        <button type="button" class="btn btn--xs" data-cancel>CANCELAR</button>
        <button type="submit" class="btn btn--primary btn--xs">SALVAR</button>
      </div>
    `;

    form.querySelector("[data-cancel]").addEventListener("click", () => {
      this.showCrewForm = false;
      this._renderCrewForm();
    });

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(form);
      const hpMax = Math.max(1, Number(fd.get("health_max") || 15));
      const woundsMax = Math.max(1, Number(fd.get("wounds_max") || 2));
      try {
        const created = await this.api.createCrewMember({
          campaign_id: this.store.state.session.active_campaign_id,
          name: String(fd.get("name") || "").trim(),
          role_class: String(fd.get("role_class") || "").trim(),
          health: hpMax,
          health_max: hpMax,
          wounds: 0,
          wounds_max: woundsMax,
          stress: 2,
          conditions: [],
          last_panic_result: "",
        });
        this.showCrewForm = false;
        this._renderCrewForm();
        this.store.update({ crew: [...this.store.state.crew, created] });
        showToast(`Tripulante "${created.name}" adicionado.`, "ok");
      } catch (err) {
        showToast(err.message || "Falha ao criar tripulante.", "warn");
      }
    });

    this.crewFormContainer.appendChild(form);
  }

  /**
   * Atualiza apenas as pílulas de condição de um card preservando foco no input inline (BUG-02).
   * @param {HTMLElement} card - Elemento do card do tripulante.
   * @param {string} crewId - ID do tripulante.
   * @param {(patch: object) => Promise<object | null>} applyPatch - Callback de persistência.
   * @private
   */
  _renderCardConditions(card, crewId, applyPatch) {
    const container = card.querySelector("[data-cond-pills]");
    if (!container) return;
    const currentPc = (this.store.state.crew || []).find((item) => item.id === crewId);
    const conditions = currentPc?.conditions || [];

    container.innerHTML = conditions
      .map(
        (c, idx) =>
          `<span class="cond-pill">${c}<button type="button" data-rm-cond="${idx}" title="Remover">×</button></span>`
      )
      .join("");

    container.querySelectorAll("[data-rm-cond]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const idx = Number(btn.dataset.rmCond);
        const latest = (this.store.state.crew || []).find((item) => item.id === crewId);
        const nextConds = (latest?.conditions || []).filter((_, i) => i !== idx);
        const updated = await applyPatch({ conditions: nextConds });
        if (updated) {
          this._renderCardConditions(card, crewId, applyPatch);
        }
      });
    });
  }

  /** Renderiza cards de Tripulação com cápsulas Mothership e steppers inline (DP9). @private */
  _renderCrewList() {
    const activeEl = document.activeElement;
    if (activeEl && this.crewList.contains(activeEl) && activeEl.matches("input, textarea")) {
      return;
    }

    const crew = this.store.state.crew || [];
    this.crewList.innerHTML = "";
    if (crew.length === 0) {
      const empty = document.createElement("div");
      empty.className = "empty-state";
      empty.textContent = "Nenhum tripulante cadastrado nesta campanha.";
      this.crewList.appendChild(empty);
      return;
    }

    crew.forEach((pc) => {
      const card = document.createElement("div");
      card.className = "crew-card";

      card.innerHTML = `
        <div class="crew-head">
          <span class="crew-name">${pc.name}</span>
          <div class="sfx-pad-meta">
            <span class="crew-class">${pc.role_class || "Tripulante"}</span>
            <button type="button" class="layer-remove" data-del-crew title="Excluir tripulante">×</button>
          </div>
        </div>
        <div class="status-report-grid">
          <div class="stat-unit">
            <span class="stat-unit-label">HEALTH</span>
            <div class="stat-capsule">${pc.health} / ${pc.health_max}</div>
            <div class="stat-steppers">
              <button type="button" class="stepper-btn" data-stat="health" data-d="-1">−</button>
              <button type="button" class="stepper-btn" data-stat="health" data-d="1">+</button>
            </div>
          </div>
          <div class="stat-unit">
            <span class="stat-unit-label">WOUNDS</span>
            <div class="stat-capsule">${pc.wounds} / ${pc.wounds_max}</div>
            <div class="stat-steppers">
              <button type="button" class="stepper-btn" data-stat="wounds" data-d="-1">−</button>
              <button type="button" class="stepper-btn" data-stat="wounds" data-d="1">+</button>
            </div>
          </div>
          <div class="stat-unit">
            <span class="stat-unit-label">STRESS (MÍN 2)</span>
            <div class="stat-capsule stat-capsule--stress">${pc.stress} / 2</div>
            <div class="stat-steppers">
              <button type="button" class="stepper-btn" data-stat="stress" data-d="-1">−</button>
              <button type="button" class="stepper-btn" data-stat="stress" data-d="1">+</button>
            </div>
          </div>
        </div>
        <div class="cond-row">
          <div class="cond-pills" data-cond-pills></div>
          <input class="panic-result-input cond-inline-input" placeholder="+ condição (Enter)" data-add-cond />
        </div>
        <input class="panic-result-input" value="${pc.last_panic_result || ""}" placeholder="Último resultado de Pânico..." data-panic-input />
      `;

      const applyPatch = async (patch) => {
        try {
          const updated = await this.api.patchCrewMember(pc.id, patch);
          const nextCrew = this.store.state.crew.map((item) =>
            item.id === pc.id ? updated : item
          );
          this.store.update({ crew: nextCrew });
          return updated;
        } catch (err) {
          showToast(err.message || "Falha ao atualizar tripulante.", "warn");
          return null;
        }
      };

      this._renderCardConditions(card, pc.id, applyPatch);

      card.querySelectorAll(".stepper-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          const currentPc = (this.store.state.crew || []).find((item) => item.id === pc.id) || pc;
          const stat = btn.dataset.stat;
          const delta = Number(btn.dataset.d);
          if (stat === "health") {
            const next = Math.max(0, Math.min(currentPc.health_max, currentPc.health + delta));
            applyPatch({ health: next });
          } else if (stat === "wounds") {
            const next = Math.max(0, Math.min(currentPc.wounds_max, currentPc.wounds + delta));
            applyPatch({ wounds: next });
          } else if (stat === "stress") {
            const next = Math.max(2, currentPc.stress + delta);
            if (next !== currentPc.stress) applyPatch({ stress: next });
          }
        });
      });

      card.querySelector("[data-add-cond]").addEventListener("keydown", async (e) => {
        if (e.key === "Enter" && e.target.value.trim()) {
          e.preventDefault();
          const newCond = e.target.value.trim();
          const currentPc = (this.store.state.crew || []).find((item) => item.id === pc.id) || pc;
          const nextConds = [...(currentPc.conditions || []), newCond];
          e.target.value = "";
          const updated = await applyPatch({ conditions: nextConds });
          if (updated) {
            this._renderCardConditions(card, pc.id, applyPatch);
          }
        }
      });

      let panicTimer = null;
      card.querySelector("[data-panic-input]").addEventListener("input", (e) => {
        const val = e.target.value;
        if (panicTimer) clearTimeout(panicTimer);
        panicTimer = setTimeout(() => applyPatch({ last_panic_result: val }), 600);
      });

      card.querySelector("[data-del-crew]").addEventListener("click", async () => {
        const confirmed = await showConfirmDialog({
          title: "REMOVER TRIPULANTE",
          message: `Remover "${pc.name}" da tripulação?`,
          confirmLabel: "REMOVER",
        });
        if (!confirmed) return;
        try {
          await this.api.deleteCrewMember(pc.id);
          this.store.update({
            crew: this.store.state.crew.filter((item) => item.id !== pc.id),
          });
        } catch (err) {
          showToast(err.message || "Falha ao remover tripulante.", "warn");
        }
      });

      this.crewList.appendChild(card);
    });
  }

  /** Renderiza formulário inline de criação/edição no Bestiário. @private */
  _renderBestiaryForm(creature = null) {
    this.bestiaryFormContainer.innerHTML = "";
    if (!this.showBestiaryForm) return;

    const form = document.createElement("form");
    form.className = "inline-form-card";
    form.innerHTML = `
      <div class="inline-form-grid">
        <input class="field-input" name="name" placeholder="Nome *" value="${creature?.name || ""}" required />
        <input class="field-input" name="creature_type" placeholder="Tipo" value="${creature?.creature_type || ""}" />
        <input class="field-input" name="combat" type="number" placeholder="Combat" value="${creature?.combat ?? 40}" />
        <input class="field-input" name="instinct" type="number" placeholder="Instinct" value="${creature?.instinct ?? 50}" />
        <input class="field-input" name="health_max" type="number" min="1" placeholder="Health" value="${creature?.health_max ?? 20}" />
        <input class="field-input" name="wounds_max" type="number" min="1" placeholder="Wounds" value="${creature?.wounds_max ?? 2}" />
      </div>
      <input class="field-input" name="damage" placeholder="Dano (ex.: 2d10 Garras)" value="${creature?.damage || ""}" />
      <textarea class="field-input" name="tactical_behavior" rows="2" placeholder="Comportamento tático e notas...">${creature?.tactical_behavior || ""}</textarea>
      <div class="modal-actions">
        <button type="button" class="btn btn--xs" data-cancel>CANCELAR</button>
        <button type="submit" class="btn btn--primary btn--xs">${creature ? "ATUALIZAR" : "ADICIONAR"}</button>
      </div>
    `;

    form.querySelector("[data-cancel]").addEventListener("click", () => {
      this.showBestiaryForm = false;
      this.editingCreatureId = null;
      this._renderBestiaryForm();
    });

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(form);
      const payload = {
        name: String(fd.get("name") || "").trim(),
        creature_type: String(fd.get("creature_type") || "").trim(),
        combat: Number(fd.get("combat") || 0),
        instinct: Number(fd.get("instinct") || 0),
        health_max: Math.max(1, Number(fd.get("health_max") || 10)),
        wounds_max: Math.max(1, Number(fd.get("wounds_max") || 1)),
        damage: String(fd.get("damage") || ""),
        tactical_behavior: String(fd.get("tactical_behavior") || ""),
        notes: "",
      };

      try {
        if (this.editingCreatureId) {
          const updated = await this.api.updateCreature(this.editingCreatureId, payload);
          this.store.update({
            bestiary: this.store.state.bestiary.map((c) =>
              c.id === this.editingCreatureId ? updated : c
            ),
          });
          showToast(`Criatura "${updated.name}" atualizada.`, "ok");
        } else {
          const created = await this.api.createCreature(payload);
          this.store.update({ bestiary: [...this.store.state.bestiary, created] });
          showToast(`Criatura "${created.name}" adicionada.`, "ok");
        }
        this.showBestiaryForm = false;
        this.editingCreatureId = null;
        this._renderBestiaryForm();
      } catch (err) {
        showToast(err.message || "Falha ao salvar criatura.", "warn");
      }
    });

    this.bestiaryFormContainer.appendChild(form);
  }

  /** Renderiza os cards do Bestiário (vazio por padrão — F3). @private */
  _renderBestiaryList() {
    const list = this.store.state.bestiary || [];
    this.bestiaryList.innerHTML = "";

    if (list.length === 0) {
      const empty = document.createElement("div");
      empty.className = "empty-state";
      empty.textContent = "Nenhuma criatura cadastrada. Use + CRIATURA para criar seu bestiário.";
      this.bestiaryList.appendChild(empty);
      return;
    }

    list.forEach((b) => {
      const card = document.createElement("div");
      card.className = "bestiary-card";
      card.innerHTML = `
        <div class="crew-head">
          <span class="crew-name">${b.name}</span>
          <div class="sfx-pad-meta">
            <span class="crew-class">${b.creature_type || "Criatura"}</span>
            <button type="button" class="btn btn--xs" data-edit-creature>EDITAR</button>
            <button type="button" class="layer-remove" data-del-creature title="Excluir">×</button>
          </div>
        </div>
        <div class="bestiary-stats">
          <span class="stat-badge">CMB ${b.combat}</span>
          <span class="stat-badge">INS ${b.instinct}</span>
          <span class="stat-badge">HP ${b.health_max} (${b.wounds_max} W)</span>
          <span class="stat-badge">DMG ${b.damage || "—"}</span>
        </div>
        <div class="module-meta">${b.tactical_behavior || "Sem notas táticas."}</div>
      `;

      card.querySelector("[data-edit-creature]").addEventListener("click", () => {
        this.editingCreatureId = b.id;
        this.showBestiaryForm = true;
        this._renderBestiaryForm(b);
      });

      card.querySelector("[data-del-creature]").addEventListener("click", async () => {
        const confirmed = await showConfirmDialog({
          title: "REMOVER CRIATURA",
          message: `Remover "${b.name}" do Bestiário?`,
          confirmLabel: "REMOVER",
        });
        if (!confirmed) return;
        try {
          await this.api.deleteCreature(b.id);
          this.store.update({
            bestiary: this.store.state.bestiary.filter((item) => item.id !== b.id),
          });
        } catch (err) {
          showToast(err.message || "Falha ao remover criatura.", "warn");
        }
      });

      this.bestiaryList.appendChild(card);
    });
  }
}
