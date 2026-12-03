(() => {
  const TYPES = ["教人做", "解釋為什麼", "說故事", "分享想法", "整理別人的內容", "通用"];
  const LENGTHS = [
    { id: "短", label: "短（90 秒內）" },
    { id: "中", label: "中（1–5 分鐘）" },
    { id: "長", label: "長（5 分鐘以上）" },
  ];
  const POSITIONS = [
    { id: "全部", label: "全部" },
    { id: "開頭", label: "開頭" },
    { id: "中段", label: "中段骨架" },
    { id: "結尾", label: "結尾" },
    { id: "風格", label: "風格" },
  ];
  const POS_ORDER = { 開頭: 0, 中段: 1, 結尾: 2, 風格: 3 };
  const POS_LABEL = { 開頭: "開頭", 中段: "中段骨架", 結尾: "結尾", 風格: "風格" };

  const state = {
    cards: [],
    officialCards: [],
    sampleMode: false,
    position: "全部",
    types: new Set(),
    lengths: new Set(),
    selected: new Set(),
  };

  const $ = (id) => document.getElementById(id);

  function params() {
    return new URLSearchParams(location.search);
  }

  async function loadJSON(url) {
    const res = await fetch(url, { cache: "no-store" });
    if (!res.ok) throw new Error(`${url} ${res.status}`);
    return res.json();
  }

  function toast(msg) {
    const el = $("toast");
    el.textContent = msg;
    el.hidden = false;
    clearTimeout(toast._t);
    toast._t = setTimeout(() => {
      el.hidden = true;
    }, 1800);
  }

  async function copyText(text) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch (_) {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.left = "-9999px";
      document.body.appendChild(ta);
      ta.select();
      let ok = false;
      try {
        ok = document.execCommand("copy");
      } catch (e) {
        ok = false;
      }
      ta.remove();
      return ok;
    }
  }

  function cardById(id) {
    return state.cards.find((c) => c.id === id);
  }

  function posLabel(card) {
    return card.position_label || POS_LABEL[card.position] || card.position;
  }

  function matches(card) {
    if (state.position !== "全部" && card.position !== state.position) return false;
    if (state.types.size) {
      const hasUniversal = (card.types || []).includes("通用");
      const hit = (card.types || []).some((t) => state.types.has(t));
      if (!hit && !hasUniversal) return false;
    }
    if (state.lengths.size) {
      const hit = (card.length || []).some((n) => state.lengths.has(n));
      if (!hit) return false;
    }
    return true;
  }

  function visibleCards() {
    return state.cards.filter(matches).sort((a, b) => {
      const pa = POS_ORDER[a.position] ?? 9;
      const pb = POS_ORDER[b.position] ?? 9;
      if (pa !== pb) return pa - pb;
      if (Boolean(a.sample) !== Boolean(b.sample)) return a.sample ? 1 : -1;
      return String(a.id).localeCompare(String(b.id), "zh-Hant");
    });
  }

  function selectedCards() {
    const list = [...state.selected].map(cardById).filter(Boolean);
    list.sort((a, b) => {
      const pa = POS_ORDER[a.position] ?? 9;
      const pb = POS_ORDER[b.position] ?? 9;
      if (pa !== pb) return pa - pb;
      return String(a.id).localeCompare(String(b.id), "zh-Hant");
    });
    return list;
  }

  function buildBrief(idea, cards) {
    const ideaText = (idea || "").trim();
    const parts = [];
    parts.push("【影片骨架 brief】");
    parts.push("");
    if (ideaText) {
      parts.push("■ 我的想法");
      parts.push(ideaText);
      parts.push("");
    }
    parts.push(`■ 選用的骨架（${cards.length} 張）`);
    cards.forEach((card, i) => {
      parts.push("");
      parts.push(`${i + 1}. ${card.name}（${posLabel(card)}）`);
      parts.push(`一句指令：${card.instruction || "（這張卡還沒寫指令）"}`);
      parts.push(`系統規則：${card.rule || "（這張卡還沒寫規則）"}`);
      parts.push("骨架：");
      const steps = card.steps && card.steps.length ? card.steps : ["（這張卡還沒寫步驟）"];
      steps.forEach((step, idx) => {
        parts.push(`${idx + 1}. ${step}`);
      });
    });
    parts.push("");
    parts.push("請先給我確認再動手。輸出格式由我決定，請不要預設。");
    return parts.join("\n");
  }

  function renderPills() {
    const pos = $("position-pills");
    pos.innerHTML = "";
    POSITIONS.forEach((item) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "pill";
      btn.textContent = item.label;
      btn.setAttribute("aria-pressed", item.id === state.position ? "true" : "false");
      btn.addEventListener("click", () => {
        state.position = item.id;
        render();
      });
      pos.appendChild(btn);
    });

    const typeBox = $("type-pills");
    typeBox.innerHTML = "";
    TYPES.forEach((name) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "pill";
      btn.textContent = name;
      btn.setAttribute("aria-pressed", state.types.has(name) ? "true" : "false");
      btn.addEventListener("click", () => {
        if (state.types.has(name)) state.types.delete(name);
        else state.types.add(name);
        render();
      });
      typeBox.appendChild(btn);
    });

    const lenBox = $("length-pills");
    lenBox.innerHTML = "";
    LENGTHS.forEach((item) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "pill";
      btn.textContent = item.label;
      btn.setAttribute("aria-pressed", state.lengths.has(item.id) ? "true" : "false");
      btn.addEventListener("click", () => {
        if (state.lengths.has(item.id)) state.lengths.delete(item.id);
        else state.lengths.add(item.id);
        render();
      });
      lenBox.appendChild(btn);
    });
  }

  function renderInventory() {
    const total = $("inventory-total");
    const grid = $("inventory-grid");
    const official = state.officialCards;
    total.textContent = `目前共 ${official.length} 張卡`;
    grid.innerHTML = "";
    ["開頭", "中段", "結尾", "風格"].forEach((pos) => {
      const items = official.filter((c) => c.position === pos);
      const shelf = document.createElement("div");
      shelf.className = "shelf";
      shelf.dataset.position = pos;
      const title = POS_LABEL[pos];
      if (!items.length) {
        shelf.innerHTML = `<h3>${escapeHtml(title)}</h3><p class="none">還沒有卡</p>`;
      } else {
        const lis = items.map((c) => `<li>${escapeHtml(c.name)}</li>`).join("");
        shelf.innerHTML = `<h3>${escapeHtml(title)}<span class="count">${items.length} 張</span></h3><ul>${lis}</ul>`;
      }
      grid.appendChild(shelf);
    });
  }

  function renderCards() {
    const list = visibleCards();
    const box = $("cards");
    const empty = $("empty");
    const meta = $("results-meta");
    box.innerHTML = "";

    meta.textContent = `顯示 ${list.length} 張`;

    if (!list.length) {
      empty.hidden = false;
      return;
    }
    empty.hidden = true;

    list.forEach((card) => {
      const el = document.createElement("article");
      el.className = "card" + (state.selected.has(card.id) ? " is-selected" : "");
      el.dataset.id = card.id;
      el.dataset.position = card.position;

      const feelings = (card.feeling || [])
        .map((f) => `<span class="tag">${escapeHtml(f)}</span>`)
        .join("");
      const typeBadges = (card.types || [])
        .map((t) => `<span class="tag">${escapeHtml(t)}</span>`)
        .join("");
      const lenBadges = (card.length || [])
        .map((n) => `<span class="len-tag">${escapeHtml(n)}</span>`)
        .join("");
      const sample = card.sample ? `<span class="sample-badge">範例（假資料）</span>` : "";

      el.innerHTML = `
        <div class="card-top">
          <span class="pos-badge">${escapeHtml(posLabel(card))}</span>
          ${sample}
        </div>
        <h2>${escapeHtml(card.name)}</h2>
        <div class="feelings">${feelings || ""}</div>
        <div class="badges">${typeBadges}${lenBadges}</div>
        <p class="instruction">${escapeHtml(card.instruction || "（還沒寫指令）")}</p>
        <div class="card-actions">
          <label class="check">
            <input type="checkbox" data-select="${escapeHtml(card.id)}" ${
              state.selected.has(card.id) ? "checked" : ""
            }>
            加入混搭
          </label>
          <button type="button" class="ghost" data-copy-instruction="${escapeHtml(card.id)}">複製這句指令</button>
        </div>
      `;
      box.appendChild(el);
    });
  }

  function renderDock() {
    const cards = selectedCards();
    const dock = $("dock");
    const names = $("dock-names");
    const count = $("dock-count");
    const openBtn = $("open-brief");
    if (!cards.length) {
      dock.hidden = true;
      return;
    }
    dock.hidden = false;
    count.textContent = `已選 ${cards.length} 張`;
    names.textContent = cards.map((c) => c.name.replace(/^範例（假資料）：/, "")).join("、");
    openBtn.disabled = false;
  }

  function render() {
    renderPills();
    renderInventory();
    renderCards();
    renderDock();
  }

  function escapeHtml(s) {
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function openBrief() {
    const cards = selectedCards();
    if (!cards.length) {
      toast("請先勾選要混搭的卡");
      return;
    }
    const text = buildBrief($("idea").value, cards);
    $("brief-text").value = text;
    const dialog = $("brief-dialog");
    if (typeof dialog.showModal === "function") dialog.showModal();
    else dialog.setAttribute("open", "");
  }

  function closeBrief() {
    const dialog = $("brief-dialog");
    if (typeof dialog.close === "function") dialog.close();
    else dialog.removeAttribute("open");
  }

  function bind() {
    $("clear-filters").addEventListener("click", () => {
      state.position = "全部";
      state.types.clear();
      state.lengths.clear();
      render();
    });
    $("cards").addEventListener("change", (e) => {
      const id = e.target.getAttribute("data-select");
      if (!id) return;
      if (e.target.checked) state.selected.add(id);
      else state.selected.delete(id);
      render();
    });
    $("cards").addEventListener("click", async (e) => {
      const btn = e.target.closest("[data-copy-instruction]");
      if (!btn) return;
      const card = cardById(btn.getAttribute("data-copy-instruction"));
      if (!card || !card.instruction) {
        toast("這張卡還沒有指令");
        return;
      }
      const ok = await copyText(card.instruction);
      toast(ok ? "已複製這句指令" : "複製失敗，請手動選取");
    });
    $("open-brief").addEventListener("click", openBrief);
    $("close-brief").addEventListener("click", closeBrief);
    $("copy-brief").addEventListener("click", async () => {
      const text = $("brief-text").value;
      const ok = await copyText(text);
      toast(ok ? "已複製 brief" : "複製失敗，請手動選取文字");
    });
    $("brief-dialog").addEventListener("click", (e) => {
      if (e.target === $("brief-dialog")) closeBrief();
    });
  }

  async function init() {
    bind();
    // 站上不提供假資料入口。本機若自行產生 sample-cards.json 且加上 ?sample=1，才會載入。
    const wantSample = params().get("sample") === "1";

    try {
      const official = await loadJSON("./cards.json");
      state.officialCards = Array.isArray(official) ? official.slice() : [];
      let cards = state.officialCards.slice();
      if (wantSample) {
        try {
          const samples = await loadJSON("./sample-cards.json");
          if (Array.isArray(samples) && samples.length) {
            state.sampleMode = true;
            cards = cards.concat(samples);
          }
        } catch (_) {
          state.sampleMode = false;
        }
      }
      state.cards = cards;
    } catch (err) {
      console.error(err);
      $("results-meta").textContent = "讀不到卡片資料。請用本機伺服器打開這個網頁，不要直接雙擊檔案。";
      $("empty").hidden = false;
      $("empty").textContent = "還沒有卡";
      $("inventory-total").textContent = "目前共 0 張卡";
      return;
    }
    render();
    window.VideoLibrary = {
      state,
      buildBrief,
      selectedCards,
      visibleCards,
      render,
    };
  }

  init();
})();
