/* Small UI toolkit: element builder, icons, charts, gauge, toasts. No external libraries. */
"use strict";

// ------------------------------------------------------------------ element builder
// h("div.card#id", {onclick, style:{...}, ...attrs}, ...children)
function h(sel, attrs, ...kids) {
  const m = sel.match(/^([a-z0-9]+)?((?:[.#][\w-]+)*)$/i);
  const el = document.createElement((m && m[1]) || "div");
  if (m && m[2]) for (const p of m[2].match(/[.#][\w-]+/g)) {
    if (p[0] === ".") el.classList.add(p.slice(1)); else el.id = p.slice(1);
  }
  if (attrs && (attrs.nodeType || typeof attrs !== "object" || Array.isArray(attrs))) { kids.unshift(attrs); attrs = null; }
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "style" && typeof v === "object") {
      for (const [sk, sv] of Object.entries(v)) { if (sv == null) continue; if (sk.startsWith("--")) el.style.setProperty(sk, sv); else el.style[sk] = sv; }
    }
    else if (k === "html") el.innerHTML = v;
    else if (k === "class") el.className += " " + v;
    else if (k in el && k !== "list") { try { el[k] = v; } catch { el.setAttribute(k, v); } }
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const c of kids.flat(Infinity)) {
    if (c == null || c === false) continue;
    el.append(c.nodeType ? c : document.createTextNode(String(c)));
  }
  return el;
}
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];

// ------------------------------------------------------------------ icons (simple stroke icons)
/* Icons: Lucide (icons.js, ISC licence) - one consistent set everywhere. Only RigLab's own logo is drawn here. */
const LOGO_SVG = '<path d="M12 2.5l9.5 9.5-9.5 9.5L2.5 12z"/><path d="M12 7.5l4.5 4.5-4.5 4.5L7.5 12z" fill="currentColor" stroke="none" opacity=".55"/>';
function icon(name, cls) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "2");
  svg.setAttribute("stroke-linecap", "round");
  svg.setAttribute("stroke-linejoin", "round");
  svg.setAttribute("aria-hidden", "true");
  if (cls) svg.setAttribute("class", cls);
  svg.innerHTML = name === "logo" ? LOGO_SVG : (ICONS[name] || ICONS.info);
  return svg;
}

// ------------------------------------------------------------------ formatting
const fmt = {
  n: (v, d = 0, u = "") => v == null ? "—" : `${Number(v).toLocaleString(undefined, { minimumFractionDigits: d, maximumFractionDigits: d })}${u}`,
  bytes(b) { if (b == null) return "—"; const u = ["B", "KB", "MB", "GB", "TB"]; let i = 0; while (Math.abs(b) >= 1024 && i < 4) { b /= 1024; i++; } return `${b.toFixed(i ? 1 : 0)} ${u[i]}`; },
  rate(b) { return b == null ? "—" : fmt.bytes(b) + "/s"; },
  time(s) { s = Math.floor(s || 0); const m = Math.floor(s / 60); return `${String(m).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`; },
};
const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
function tempColor(t) { return t == null ? css("--muted") : t >= 85 ? css("--bad") : t >= 72 ? css("--warn") : css("--good"); }

// ------------------------------------------------------------------ toasts
function toast(msg, bad = false) {
  let box = $(".toasts");
  if (!box) { box = h("div.toasts"); document.body.append(box); }
  const t = h("div.toast" + (bad ? ".bad" : ""), msg);
  box.append(t);
  setTimeout(() => t.remove(), 4500);
  if (typeof UndoBtn !== "undefined") setTimeout(() => UndoBtn.refresh(), 150);     // something probably changed
}

// ------------------------------------------------------------------ canvas helpers
function fitCanvas(c) {
  const r = c.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
  const w = Math.max(1, Math.round(r.width * dpr)), hgt = Math.max(1, Math.round(r.height * dpr));
  if (c.width !== w || c.height !== hgt) { c.width = w; c.height = hgt; }
  const ctx = c.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return [ctx, r.width, r.height];
}

/* Sparkline: data = [[t, v], ...]; t in seconds relative to now (negative) */
function drawSpark(c, data, color, { max = null, min = 0, window = 120 } = {}) {
  const [ctx, w, hh] = fitCanvas(c);
  ctx.clearRect(0, 0, w, hh);
  if (!data || data.length < 2) return;
  const ys = data.map(d => d[1]);
  const hi = max ?? Math.max(...ys) * 1.15 + 1e-6, lo = min ?? Math.min(...ys);
  const X = t => w + (t / window) * w, Y = v => hh - 3 - ((v - lo) / (hi - lo || 1)) * (hh - 6);
  const g = ctx.createLinearGradient(0, 0, 0, hh);
  g.addColorStop(0, color + "55"); g.addColorStop(1, color + "00");
  ctx.beginPath();
  data.forEach(([t, v], i) => i ? ctx.lineTo(X(t), Y(v)) : ctx.moveTo(X(t), Y(v)));
  ctx.lineWidth = 2; ctx.strokeStyle = color; ctx.lineJoin = "round"; ctx.stroke();
  ctx.lineTo(X(data[data.length - 1][0]), hh); ctx.lineTo(X(data[0][0]), hh); ctx.closePath();
  ctx.fillStyle = g; ctx.fill();
}

/* Line chart with grid + optional right axis.
   series: [{data:[[x,y]], color, dash:bool, right:bool, label}] */
function drawChart(c, series, { xLabel = "", yLabel = "", rLabel = "", yMin = null, yMax = null, rMax = null, xMin = null, xMax = null } = {}) {
  const [ctx, w, hh] = fitCanvas(c);
  ctx.clearRect(0, 0, w, hh);
  const pad = { l: 46, r: rLabel ? 56 : 14, t: 12, b: 26 };
  const all = series.filter(s => !s.right).flatMap(s => s.data);
  const allR = series.filter(s => s.right).flatMap(s => s.data);
  const xs = series.flatMap(s => s.data.map(d => d[0]));
  const x0 = xMin ?? (xs.length ? Math.min(...xs) : 0), x1 = xMax ?? (xs.length ? Math.max(...xs) : 1);
  const ys = all.map(d => d[1]).filter(v => v != null);
  let y0 = yMin ?? (ys.length ? Math.min(...ys) : 0), y1 = yMax ?? (ys.length ? Math.max(...ys) : 1);
  if (yMax == null) y1 = y1 + (y1 - y0) * 0.12 + 1;
  if (yMin == null) y0 = Math.max(0, y0 - (y1 - y0) * 0.1);
  const r1 = rMax ?? (allR.length ? Math.max(...allR.map(d => d[1])) * 1.1 : 1);
  const X = x => pad.l + (x - x0) / ((x1 - x0) || 1) * (w - pad.l - pad.r);
  const Y = y => hh - pad.b - (y - y0) / ((y1 - y0) || 1) * (hh - pad.t - pad.b);
  const YR = y => hh - pad.b - y / (r1 || 1) * (hh - pad.t - pad.b);
  ctx.font = "11px " + css("--mono"); ctx.fillStyle = css("--faint"); ctx.strokeStyle = css("--line");
  ctx.lineWidth = 1;
  for (let i = 0; i <= 4; i++) {
    const v = y0 + (y1 - y0) * i / 4, y = Y(v);
    ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke();
    ctx.textAlign = "right"; ctx.fillText(Math.round(v), pad.l - 8, y + 4);
    if (rLabel) { ctx.textAlign = "left"; ctx.fillText(Math.round(r1 * i / 4), w - pad.r + 8, y + 4); }
  }
  ctx.textAlign = "center";
  for (let i = 0; i <= 5; i++) { const v = x0 + (x1 - x0) * i / 5; ctx.fillText(Math.round(v), X(v), hh - 8); }
  if (yLabel) { ctx.save(); ctx.translate(12, pad.t + 40); ctx.rotate(-Math.PI / 2); ctx.textAlign = "right"; ctx.fillText(yLabel, 0, 0); ctx.restore(); }
  if (rLabel) { ctx.save(); ctx.translate(w - 8, pad.t + 40); ctx.rotate(Math.PI / 2); ctx.textAlign = "left"; ctx.fillText(rLabel, 0, 0); ctx.restore(); }
  if (xLabel) { ctx.textAlign = "right"; ctx.fillText(xLabel, w - pad.r, hh - 8 - 12); }
  for (const s of series) {
    const pts = s.data.filter(d => d[1] != null);
    if (pts.length < 2) continue;
    ctx.beginPath();
    pts.forEach(([x, y], i) => { const px = X(x), py = s.right ? YR(y) : Y(y); i ? ctx.lineTo(px, py) : ctx.moveTo(px, py); });
    ctx.setLineDash(s.dash ? [6, 5] : []); ctx.lineWidth = s.width || 2; ctx.strokeStyle = s.color; ctx.lineJoin = "round"; ctx.stroke();
  }
  ctx.setLineDash([]);
  return { X, Y, pad, w, h: hh };
}

function switchEl(checked, onchange, disabled = false) {
  const inp = h("input", { type: "checkbox", checked, disabled, onchange: (e) => onchange(e.target.checked, e.target) });
  return h("label.switch", inp, h("span"));
}

function sliderRow(label, min, max, value, step, suffix, oninput) {
  const val = h("div.val", value + suffix);
  const r = h("input", { type: "range", min, max, step, value, oninput: (e) => { val.textContent = e.target.value + suffix; oninput(+e.target.value); } });
  return h("div.slider-row", h("div.muted", label), r, val);
}

function pageHead(title, sub, ...actions) {
  return h("div.page-head", h("div", h("h1", title), sub ? h("p", sub) : null), actions.length ? h("div.actions", actions) : null);
}

function banner(kind, iconName, html, action) {
  return h("div.banner." + kind, icon(iconName), h("div.txt", { html }), action || null);
}

function cardHead(title, ic, ...right) {
  return h("div.card-head", ic ? h("div.icon-badge", icon(ic)) : null, h("h3", title), h("div.spacer"), ...right);
}

/* ------------------------------------------------------------------ never show "null", "undefined" or "NaN"
   3.11 showed the word "null" at the top left: the top bar passed `null` (meaning "no preview badge") to a DOM
   method, and DOM methods turn null into the text "null". Two guards so that can't happen anywhere:
   1. append/prepend/replaceChildren/before/after/replaceWith skip null, undefined and false.
   2. a watcher replaces any text that is exactly null / undefined / NaN (or a number that came out as NaN) with
      a dash, and reports it in the console so it can be fixed properly (the click-through test fails on it). */
(function guardDom() {
  const clean = (args) => args.flat(Infinity).filter(a => a !== null && a !== undefined && a !== false);
  for (const proto of [Element.prototype, DocumentFragment.prototype, Document.prototype]) {
    for (const m of ["append", "prepend", "replaceChildren", "before", "after", "replaceWith"]) {
      const orig = proto[m];
      if (typeof orig !== "function" || orig.__guarded) continue;
      const wrapped = function (...a) { return orig.apply(this, clean(a)); };
      wrapped.__guarded = true;
      proto[m] = wrapped;
    }
  }
  const BAD = /(^|[^\w.-])(null|undefined|NaN)(?![\w-])/g;
  const fix = (node) => {
    const t = node.nodeValue;
    if (!t || !/null|undefined|NaN/.test(t)) return;
    const p = node.parentElement;
    if (!p || p.closest("script,style,textarea,input,code,pre,.allow-raw")) return;
    const nt = t.replace(BAD, (m, a) => a + "—");
    if (nt !== t) { console.warn("RigLab fixed missing text:", JSON.stringify(t), "in", p.className || p.tagName); node.nodeValue = nt; }
  };
  const walk = (root) => {
    if (root.nodeType === 3) return fix(root);
    const tw = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    for (let n = tw.nextNode(); n; n = tw.nextNode()) fix(n);
  };
  const start = () => {
    walk(document.body);
    new MutationObserver((ms) => { for (const m of ms) { if (m.type === "characterData") fix(m.target); else m.addedNodes.forEach(walk); } })
      .observe(document.body, { childList: true, subtree: true, characterData: true });
  };
  if (document.body) start(); else document.addEventListener("DOMContentLoaded", start);
})();
/* text for a value that might be missing: safe(v) -> "—" for null/undefined/NaN/"" */
function safe(v, fallback = "—") {
  if (v === null || v === undefined || v === "" || (typeof v === "number" && !Number.isFinite(v))) return fallback;
  return String(v);
}
