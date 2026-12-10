"use strict";

// One hand-picked entry's page (site/models/*.html, written by scripts/model_pages.py).
// The page is already readable without this; it adds the "will it run?" check, copy buttons and translations.

const $ = (id) => document.getElementById(id);
const data = JSON.parse($("modelData").textContent);

// Same computer and memory rules as the finder (site/app.js), saved under the same key so both pages agree.
const PC_KEY = "opensourceai.pc";
const pc = { ram: 16, vram: 0, mac: false };
try {
  const saved = JSON.parse(localStorage.getItem(PC_KEY) || "null");
  if (saved && typeof saved.ram === "number") Object.assign(pc, saved);
} catch { /* storage unavailable */ }

const QUANT_CATS = new Set(["llm", "code-llm", "vision-language", "research", "security"]);

function memNeed() {
  if (!data.params) return null;
  const quant = data.library === "gguf" || /gguf/i.test(data.name) || QUANT_CATS.has(data.category);
  const gb = (data.params * (quant ? 0.6 : 2)) / 1e9 + (quant ? 1 : 0.5);
  return { gb, quant, gpuOnly: data.category === "image-gen" || data.category === "video-gen" };
}

// Wrapped in <bdi> so "~3.4 GB" keeps its order inside right-to-left text.
function sizeText(gb) {
  const text = gb < 1 ? t("size.under1") : t("size.about", { n: gb.toLocaleString(LANG, { maximumFractionDigits: gb < 10 ? 1 : 0 }) });
  return `<bdi>${text}</bdi>`;
}

function fit(need) {
  const gpu = pc.mac ? pc.ram * 0.7 : pc.vram;
  if (gpu && need.gb <= gpu * 0.9) return "good";
  if (need.gpuOnly) return need.gb <= pc.ram * 0.75 ? "slowGpu" : "no";
  if (need.gb <= Math.min(4, pc.ram * 0.5)) return "good";
  if (need.gb <= pc.ram * 0.75) return "slow";
  return "no";
}

function pcSummary() {
  const gpu = pc.mac ? t("pc.apple") : pc.vram ? t("pc.gpu", { n: pc.vram }) : t("pc.noGpu");
  return t("pc.summary", { ram: pc.ram, gpu });
}

const RAM = [4, 8, 16, 32, 64, 128];
const VRAM = [0, 4, 6, 8, 12, 16, 24, 48, 80];

function options(values, current, zero) {
  return values.map((v) => `<option value="${v}"${v === current ? " selected" : ""}>${v === 0 ? zero : `${v} GB`}</option>`).join("");
}

function renderFit() {
  const box = $("fitBox");
  const need = memNeed();
  if (!box || !need) return;
  const level = fit(need);
  box.className = `fit-box fit-${level === "slowGpu" ? "slow" : level}`;
  $("fitVerdict").textContent = `${{ good: "✓", slow: "⚠", slowGpu: "⚠", no: "✕" }[level]} ${t(`model.fit.${level}`)}`;
  $("fitDetail").innerHTML = `${t("howto.needs", { size: sizeText(need.gb), quant: need.quant ? t("howto.quant") : "", pc: pcSummary() })}
    <details class="fit-change"><summary>${t("model.change")}</summary>
      <label><span>${t("specs.ram")}</span> <select id="pcRam">${options(RAM, pc.ram)}</select></label>
      <label><span>${t("specs.vram")}</span> <select id="pcVram"${pc.mac ? " disabled" : ""}>${options(VRAM, pc.vram, t("specs.noGpu"))}</select></label>
      <label class="opt"><input type="checkbox" id="pcMac"${pc.mac ? " checked" : ""}> ${t("specs.mac")}</label>
    </details>`;
}

// Numbers in the facts, in the reader's language.
function renderFacts() {
  const params = document.querySelector("[data-params]");
  if (params) params.textContent = t("model.params", { n: Intl.NumberFormat(LANG, { notation: "compact", maximumFractionDigits: 1 }).format(+params.dataset.params) });
  const gb = document.querySelector("[data-gb]");
  if (gb) gb.innerHTML = sizeText(+gb.dataset.gb);
}

function render() {
  const open = document.querySelector(".fit-change")?.open;
  applyI18n();
  // chat.html keeps its ?model= query, so its language is added here instead of through data-page.
  for (const a of document.querySelectorAll("a[data-lang-link]")) {
    const url = new URL(a.getAttribute("href"), document.baseURI);
    url.searchParams.set("lang", LANG);
    a.href = url.pathname.split("/").pop() + url.search;
  }
  $("englishNote").hidden = LANG === "en";
  renderFacts();
  renderFit();
  if (open) document.querySelector(".fit-change").open = true;
}

$("lang").addEventListener("change", (ev) => { chooseLang(ev.target.value); render(); });

document.addEventListener("change", (ev) => {
  if (!["pcRam", "pcVram", "pcMac"].includes(ev.target.id)) return;
  pc.ram = +$("pcRam").value;
  pc.vram = +$("pcVram").value;
  pc.mac = $("pcMac").checked;
  try { localStorage.setItem(PC_KEY, JSON.stringify(pc)); } catch { /* storage unavailable */ }
  render();
});

document.addEventListener("click", async (ev) => {
  const btn = ev.target.closest("[data-copy]");
  if (!btn) return;
  const code = btn.previousElementSibling;
  try {
    await navigator.clipboard.writeText(code.textContent);
    btn.textContent = t("copied");
  } catch {
    const range = document.createRange();
    range.selectNodeContents(code);
    getSelection().removeAllRanges();
    getSelection().addRange(range);
    btn.textContent = t("pressCopy");
  }
  setTimeout(() => { btn.textContent = t("copy"); }, 1800);
});

LANG = detectLang();
render();
