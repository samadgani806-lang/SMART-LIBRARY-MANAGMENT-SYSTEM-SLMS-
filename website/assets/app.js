/* SLMS prototype site — build metadata, OS detection, checksum-verified download. */

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

const state = { info: null, busy: false };
let snippetRequest = 0;
let toastTimer = 0;

const escapeHtml = (value) =>
  String(value).replace(
    /[&<>"']/g,
    (character) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[character])
  );

/* -- build metadata ------------------------------------------------------- */

function applyInfo(info) {
  state.info = info;
  const commit = info.commit || {};
  const values = {
    version: info.version,
    size: info.size_label,
    "sha256-short": info.sha256_short,
    sha256: info.sha256,
    "build-date": info.build_date_label,
    "file-count": String(info.file_count),
    loc: String(info.loc),
    "commit-short": commit.hash || "n/a",
    "commit-subject": commit.subject || "",
  };

  $$("[data-field]").forEach((element) => {
    const value = values[element.dataset.field];
    if (value !== undefined) element.textContent = value;
  });

  $$('[data-field="build-date"]').forEach((element) => {
    element.title = info.build_date;
  });
}

function detectOS() {
  const agent = navigator.userAgent || "";
  if (/Windows/i.test(agent)) return "windows";
  if (/Macintosh|Mac OS X/i.test(agent)) return "macos";
  if (/Android|Linux|X11|CrOS/i.test(agent)) return "linux";
  return null;
}

function markOS() {
  const detected = detectOS();
  if (!detected) return;
  const item = $(`.os-list li[data-os="${detected}"]`);
  if (!item) return;
  item.classList.add("is-detected");
  const label = $(".os-list__state", item);
  if (label) label.textContent = "DETECTED \u2713";
}

/* -- toast / status ------------------------------------------------------- */

function setStatus(message) {
  const line = $("#download-status");
  if (line) line.textContent = message;
}

function toast(message, tone) {
  const element = $("#toast");
  if (!element) return;
  element.textContent = message;
  element.hidden = false;
  element.classList.remove("is-ok", "is-warn");
  if (tone) element.classList.add(`is-${tone}`);
  requestAnimationFrame(() => element.classList.add("is-visible"));
  clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => {
    element.classList.remove("is-visible");
    window.setTimeout(() => {
      element.hidden = true;
    }, 220);
  }, 3600);
}

/* -- download with on-device checksum verification ------------------------ */

async function sha256Hex(buffer) {
  const digest = await crypto.subtle.digest("SHA-256", buffer);
  return Array.from(new Uint8Array(digest))
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");
}

function saveBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 4000);
}

async function handleDownload(event) {
  const link = event.currentTarget;
  const url = link.getAttribute("href");
  if (!window.crypto || !crypto.subtle || !window.fetch) return; // plain link download

  event.preventDefault();
  if (state.busy) return;
  state.busy = true;
  const buttons = $$("[data-download]");
  buttons.forEach((button) => button.setAttribute("data-busy", "true"));
  setStatus("Verifying archive checksum\u2026");
  toast("Verifying archive checksum\u2026");

  try {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const blob = await response.blob();
    const digest = await sha256Hex(await blob.arrayBuffer());
    const expected = state.info && state.info.sha256 ? state.info.sha256.toLowerCase() : "";
    const verified = Boolean(expected) && digest === expected;
    const filename = `slms-prototype-v${state.info ? state.info.version : "1.0"}.zip`;

    saveBlob(blob, filename);
    setStatus(verified ? `Checksum verified \u00b7 ${digest.slice(0, 16)}` : "Checksum mismatch \u2014 archive saved");
    toast(
      verified ? "Checksum verified \u2014 download started" : "Checksum mismatch \u2014 archive saved anyway",
      verified ? "ok" : "warn"
    );
  } catch (error) {
    setStatus("Verification unavailable \u2014 downloading directly");
    toast("Verification unavailable \u2014 downloading directly", "warn");
    window.location.href = url;
  } finally {
    state.busy = false;
    buttons.forEach((button) => button.removeAttribute("data-busy"));
  }
}

async function copyChecksum() {
  if (!state.info) return;
  try {
    await navigator.clipboard.writeText(state.info.sha256);
    toast("SHA-256 copied to clipboard", "ok");
  } catch (error) {
    toast("Clipboard blocked by the browser", "warn");
  }
}

/* -- feature blueprint ---------------------------------------------------- */

const snippetCache = new Map();

async function fetchSnippet(path) {
  if (snippetCache.has(path)) return snippetCache.get(path);
  const response = await fetch(`/api/source?path=${encodeURIComponent(path)}`, { cache: "no-store" });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const data = await response.json();
  snippetCache.set(path, data);
  return data;
}

function renderSnippet(data) {
  const body = $("#code-body");
  const meta = $("#code-meta");
  const lines = data.text.split("\n");
  body.innerHTML = lines
    .map(
      (line, index) =>
        `<span class="code-line"><span class="code-line__no">${String(index + 1).padStart(
          2,
          "0"
        )}</span><span class="code-line__text">${escapeHtml(line) || " "}</span></span>`
    )
    .join("");
  if (meta) meta.textContent = `${data.shown_lines} / ${data.total_lines} lines`;
}

async function selectFeature(button) {
  $$(".feature").forEach((candidate) => {
    const active = candidate === button;
    candidate.classList.toggle("is-active", active);
    candidate.setAttribute("aria-pressed", String(active));
  });

  const layer = button.dataset.layer;
  $$(".ex-layer").forEach((group) => {
    group.classList.toggle("is-active", group.dataset.layer === layer);
  });

  const path = button.dataset.source;
  const pathLabel = $("#code-path");
  const meta = $("#code-meta");
  if (pathLabel) pathLabel.textContent = path;
  if (meta) meta.textContent = "loading\u2026";

  const token = ++snippetRequest;
  try {
    const data = await fetchSnippet(path);
    if (token !== snippetRequest) return;
    renderSnippet(data);
  } catch (error) {
    if (token !== snippetRequest) return;
    if (meta) meta.textContent = "unavailable";
    const body = $("#code-body");
    if (body) body.textContent = "Source unavailable.";
  }
}

/* -- live build log ------------------------------------------------------- */

function renderCommit(entry, clone) {
  const item = document.createElement("li");
  item.className = "ticker__item";
  if (clone) item.setAttribute("aria-hidden", "true");

  const hash = document.createElement("span");
  hash.className = "mono ticker__hash";
  hash.textContent = entry.hash;

  const date = document.createElement("span");
  date.className = "mono ticker__date";
  date.textContent = entry.date;

  const subject = document.createElement("span");
  subject.className = "ticker__subject";
  subject.textContent = entry.subject;

  item.append(hash, date, subject);
  return item;
}

async function loadBuildLog() {
  const track = $("#build-log");
  const ticker = $("#ticker");
  if (!track || !ticker) return;

  try {
    const response = await fetch("/api/build-log", { cache: "no-store" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    if (!data.available || !data.entries.length) {
      ticker.hidden = true;
      return;
    }

    track.innerHTML = "";
    data.entries.forEach((entry) => track.appendChild(renderCommit(entry, false)));
    if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      data.entries.forEach((entry) => track.appendChild(renderCommit(entry, true)));
    }
  } catch (error) {
    ticker.hidden = true;
  }
}

/* -- boot ----------------------------------------------------------------- */

async function init() {
  markOS();
  $$("[data-download]").forEach((link) => link.addEventListener("click", handleDownload));
  $$(".feature").forEach((button) => button.addEventListener("click", () => selectFeature(button)));
  const copy = $("[data-copy-checksum]");
  if (copy) copy.addEventListener("click", copyChecksum);

  loadBuildLog();

  try {
    const response = await fetch("/api/build-info", { cache: "no-store" });
    if (response.ok) applyInfo(await response.json());
  } catch (error) {
    /* static fallback values stay in place */
  }

  const first = $(".feature.is-active") || $(".feature");
  if (first) selectFeature(first);
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", init);
} else {
  init();
}
