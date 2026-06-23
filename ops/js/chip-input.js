(function () {
  const cfg = window.MALIBUROAD_OPS_CONFIG || {};
  const API = cfg.apiBase || "";

  function api(path) {
    if (!API) return Promise.reject(new Error("Ops API URL is missing."));
    return fetch(`${API}${path}`, { headers: { "Content-Type": "application/json" } }).then(async (res) => {
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || `Request failed (${res.status})`);
      }
      return res.json();
    });
  }

  function normalizeName(name) {
    return (name || "").trim();
  }

  function dedupeNames(names) {
    const seen = new Set();
    const out = [];
    for (const raw of names || []) {
      const name = normalizeName(raw);
      if (!name) continue;
      const key = name.toLowerCase();
      if (seen.has(key)) continue;
      seen.add(key);
      out.push(name);
    }
    return out;
  }

  function mount(options) {
    const {
      root,
      inputId,
      mode = "multi",
      valueKey = "name",
      displayKey = "name",
      placeholder = "Add…",
      suggestPath = "/ops/catalog/characters/suggest",
      initialValues = [],
      onChange,
    } = options || {};

    if (!root) throw new Error("MalibuOpsChipInput.mount requires root");

    root.classList.add("chip-input-root");
    root.innerHTML = `
      <div class="chip-input-chips" role="list"></div>
      <div class="chip-input-field-wrap">
        <input type="text" class="chip-input-text" id="${inputId || ""}" autocomplete="off" placeholder="${placeholder}" />
        <ul class="chip-input-suggest" role="listbox" hidden></ul>
      </div>`;

    const chipsEl = root.querySelector(".chip-input-chips");
    const input = root.querySelector(".chip-input-text");
    const suggestEl = root.querySelector(".chip-input-suggest");

    let values = [];
    let labels = {};
    let highlight = -1;
    let suggestTimer = null;
    let suggestions = [];

    function emitChange() {
      if (typeof onChange === "function") onChange(getValues());
    }

    function renderChips() {
      chipsEl.innerHTML = "";
      if (mode === "single" && values.length) {
        const id = values[0];
        const label = labels[id] || id;
        const chip = document.createElement("span");
        chip.className = "chip-input-chip";
        chip.setAttribute("role", "listitem");
        chip.innerHTML = `<span class="chip-input-chip-label">${label}</span><button type="button" class="chip-input-remove" aria-label="Remove">×</button>`;
        chip.querySelector("button").addEventListener("click", () => {
          values = [];
          labels = {};
          renderChips();
          emitChange();
        });
        chipsEl.appendChild(chip);
        return;
      }
      for (const name of values) {
        const chip = document.createElement("span");
        chip.className = "chip-input-chip";
        chip.setAttribute("role", "listitem");
        chip.innerHTML = `<span class="chip-input-chip-label">${name}</span><button type="button" class="chip-input-remove" aria-label="Remove ${name}">×</button>`;
        chip.querySelector("button").addEventListener("click", () => {
          values = values.filter((v) => v !== name);
          renderChips();
          emitChange();
        });
        chipsEl.appendChild(chip);
      }
    }

    function hideSuggest() {
      suggestEl.hidden = true;
      highlight = -1;
      suggestions = [];
    }

    function pickSuggestion(row) {
      if (!row) return;
      if (mode === "single") {
        const id = row[valueKey] || row.character_id || row.name;
        const label = row[displayKey] || row.name || id;
        values = id ? [id] : [];
        labels = id ? { [id]: label } : {};
      } else {
        const name = row.name || row[valueKey];
        if (name && !values.some((v) => v.toLowerCase() === name.toLowerCase())) {
          values = [...values, name];
        }
      }
      input.value = "";
      hideSuggest();
      renderChips();
      emitChange();
    }

    function commitFreeText() {
      const text = normalizeName(input.value);
      if (!text) return;
      if (mode === "single") {
        values = [text];
        labels = { [text]: text };
      } else if (!values.some((v) => v.toLowerCase() === text.toLowerCase())) {
        values = [...values, text];
      }
      input.value = "";
      hideSuggest();
      renderChips();
      emitChange();
    }

    function renderSuggest() {
      suggestEl.innerHTML = "";
      if (!suggestions.length) {
        suggestEl.hidden = true;
        return;
      }
      suggestEl.hidden = false;
      suggestions.forEach((row, idx) => {
        const li = document.createElement("li");
        li.className = "chip-input-suggest-item" + (idx === highlight ? " highlighted" : "");
        li.setAttribute("role", "option");
        const actor = row.actor_name ? ` <span class="chip-input-suggest-actor">(${row.actor_name})</span>` : "";
        li.innerHTML = `<button type="button">${row.name || row.id}${actor}</button>`;
        li.querySelector("button").addEventListener("mousedown", (e) => {
          e.preventDefault();
          pickSuggestion(row);
        });
        suggestEl.appendChild(li);
      });
    }

    function fetchSuggest(q) {
      const query = encodeURIComponent(q || "");
      api(`${suggestPath}?q=${query}&limit=8`)
        .then((data) => {
          suggestions = data.suggestions || [];
          highlight = suggestions.length ? 0 : -1;
          renderSuggest();
        })
        .catch(() => hideSuggest());
    }

    function splitPaste(text) {
      return dedupeNames(text.split(","));
    }

    input.addEventListener("input", () => {
      clearTimeout(suggestTimer);
      suggestTimer = setTimeout(() => fetchSuggest(input.value.trim()), 150);
    });

    input.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown") {
        if (!suggestions.length) return;
        e.preventDefault();
        highlight = Math.min(highlight + 1, suggestions.length - 1);
        renderSuggest();
        return;
      }
      if (e.key === "ArrowUp") {
        if (!suggestions.length) return;
        e.preventDefault();
        highlight = Math.max(highlight - 1, 0);
        renderSuggest();
        return;
      }
      if (e.key === "Enter") {
        e.preventDefault();
        if (highlight >= 0 && suggestions[highlight]) {
          pickSuggestion(suggestions[highlight]);
        } else {
          commitFreeText();
        }
        return;
      }
      if (e.key === "Backspace" && !input.value && values.length) {
        if (mode === "single") {
          values = [];
          labels = {};
        } else {
          values = values.slice(0, -1);
        }
        renderChips();
        emitChange();
      }
      if (e.key === "Escape") hideSuggest();
    });

    input.addEventListener("blur", () => {
      setTimeout(() => {
        if (mode === "multi" && input.value.trim()) commitFreeText();
        hideSuggest();
      }, 120);
    });

    input.addEventListener("paste", (e) => {
      if (mode !== "multi") return;
      const text = (e.clipboardData || window.clipboardData)?.getData("text") || "";
      if (!text.includes(",")) return;
      e.preventDefault();
      const added = splitPaste(text);
      for (const name of added) {
        if (!values.some((v) => v.toLowerCase() === name.toLowerCase())) {
          values.push(name);
        }
      }
      input.value = "";
      hideSuggest();
      renderChips();
      emitChange();
    });

    function setValues(next) {
      if (mode === "single") {
        const id = Array.isArray(next) ? next[0] : next;
        if (!id) {
          values = [];
          labels = {};
        } else {
          values = [id];
          labels = { [id]: id };
        }
      } else {
        values = dedupeNames(Array.isArray(next) ? next : []);
      }
      renderChips();
    }

    function getValues() {
      if (mode === "single") return values[0] || "";
      return [...values];
    }

    function setSingle(id, label) {
      if (mode !== "single") return;
      const key = id ? String(id) : "";
      values = key ? [key] : [];
      labels = key ? { [key]: label || key } : {};
      renderChips();
    }

    setValues(initialValues);
    return { setValues, setSingle, getValues, root };
  }

  window.MalibuOpsChipInput = { mount };
})();