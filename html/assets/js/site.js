/* Nexid documentation site: theme, navigation, contents filter, scrollspy, search, code copy, diagrams and diagram viewer.
   No dependencies besides the bundled mermaid.min.js (only on pages with diagrams). Works from file://. */
(function () {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const root = document.documentElement;
  const siteRoot = document.body.dataset.root || "./";
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* storage unavailable */ } }
  };

  /* ---------------- theme ---------------- */
  $(".theme-btn").addEventListener("click", () => {
    const t = root.dataset.theme === "dark" ? "light" : "dark";
    root.dataset.theme = t;
    store.set("nexid-docs-theme", t);
    Diagrams.retheme();
  });

  /* ---------------- mobile navigation ---------------- */
  const menuBtn = $(".menu-btn");
  const side = $("#sidenav");
  if (!side) menuBtn.style.visibility = "hidden";
  menuBtn.addEventListener("click", e => {
    e.stopPropagation();
    const open = document.body.classList.toggle("nav-open");
    menuBtn.setAttribute("aria-expanded", String(open));
  });
  document.addEventListener("click", e => {
    if (document.body.classList.contains("nav-open") && (!e.target.closest("#sidenav") || e.target.closest("a"))) {
      document.body.classList.remove("nav-open");
      menuBtn.setAttribute("aria-expanded", "false");
    }
  });

  /* ---------------- keep the current guide visible in the side navigation ---------------- */
  const current = $(".sidenav a.current");
  if (current) current.scrollIntoView({ block: "center" });

  /* ---------------- book contents filter ---------------- */
  const filter = $(".toc-filter");
  if (filter) {
    const items = $$(".booktoc .toc-list li");
    filter.addEventListener("input", () => {
      const q = filter.value.trim().toLowerCase();
      items.forEach(li => {
        const own = li.firstElementChild.textContent.toLowerCase();
        const sub = li.querySelector("ul") ? li.querySelector("ul").textContent.toLowerCase() : "";
        li.classList.toggle("hidden", q.length > 0 && !own.includes(q) && !sub.includes(q));
      });
    });
    filter.addEventListener("keydown", e => {
      if (e.key === "Escape") { filter.value = ""; filter.dispatchEvent(new Event("input")); }
      if (e.key === "Enter") { const a = $(".booktoc .toc-list li:not(.hidden) a"); if (a) location.hash = a.hash; }
    });
  }

  /* ---------------- scrollspy for the page / book contents ---------------- */
  const tocLinks = new Map($$(".pagetoc .toc-list a, .booktoc .toc-list a").map(a => [decodeURIComponent(a.hash.slice(1)), a]));
  if (tocLinks.size && "IntersectionObserver" in window) {
    const heads = $$(".content h2[id], .content h3[id]").filter(h => tocLinks.has(h.id));
    const visible = new Set();
    const panel = $(".booktoc") || $(".pagetoc");
    const spy = new IntersectionObserver(entries => {
      entries.forEach(en => en.isIntersecting ? visible.add(en.target) : visible.delete(en.target));
      let cur = heads.find(h => visible.has(h));
      if (!cur) { const above = heads.filter(h => h.getBoundingClientRect().top < 140); cur = above[above.length - 1]; }
      tocLinks.forEach(a => a.classList.remove("active"));
      if (!cur) return;
      const link = tocLinks.get(cur.id);
      link.classList.add("active");
      const parent = link.closest("ul ul") && link.closest("ul ul").parentElement.querySelector(":scope > a");
      if (parent) parent.classList.add("active");
      const r = link.getBoundingClientRect(), pr = panel.getBoundingClientRect();
      if (r.top < pr.top + 90 || r.bottom > pr.bottom - 30) panel.scrollTop += r.top - pr.top - pr.height / 3;
    }, { rootMargin: "-70px 0px -62% 0px" });
    heads.forEach(h => spy.observe(h));
  }

  /* ---------------- copy buttons ---------------- */
  document.addEventListener("click", async e => {
    const btn = e.target.closest(".copy");
    if (!btn) return;
    const text = btn.closest(".listing").querySelector("pre").innerText;
    try { await navigator.clipboard.writeText(text); }
    catch (err) { const ta = document.createElement("textarea"); ta.value = text; document.body.appendChild(ta); ta.select(); document.execCommand("copy"); ta.remove(); }
    btn.textContent = "Copied"; btn.classList.add("done");
    setTimeout(() => { btn.textContent = "Copy"; btn.classList.remove("done"); }, 1400);
  });

  /* ---------------- back to top ---------------- */
  const top = document.createElement("button");
  top.className = "to-top"; top.type = "button"; top.textContent = "↑"; top.setAttribute("aria-label", "Back to top");
  top.addEventListener("click", () => window.scrollTo({ top: 0, behavior: "smooth" }));
  document.body.appendChild(top);
  addEventListener("scroll", () => top.classList.toggle("show", scrollY > 900), { passive: true });

  /* ---------------- diagrams ---------------- */
  const Diagrams = (function () {
    const titleOf = box => {
      const cap = box.closest("figure") && box.closest("figure").querySelector("figcaption");
      if (cap) return cap.textContent.replace(/^Figure \d+\.\s*/, "").replace(/\s·.*$/, "").trim();
      if (box.dataset.title) return box.dataset.title;
      for (let n = box; n && !n.classList.contains("content"); n = n.parentElement) {
        let p = n.previousElementSibling;
        while (p) { if (/^H[2-4]$/.test(p.tagName)) return p.textContent.replace(/^#\s*/, "").trim(); p = p.previousElementSibling; }
      }
      return document.title.split(" - ")[0];
    };
    const items = $$(".diagram pre.mermaid").map((pre, i) => ({ pre, box: pre.parentElement, src: pre.textContent, rendered: false, title: titleOf(pre.parentElement), n: i + 1 }));
    const statics = $$(".diagram.static").map((box, i) => ({ pre: box, box, src: null, rendered: true, title: titleOf(box), n: items.length + i + 1, name: box.dataset.name }));
    let busy = false, generation = 0;

    function init() {
      if (!window.mermaid) return false;
      mermaid.initialize({
        startOnLoad: false, securityLevel: "strict", theme: root.dataset.theme === "dark" ? "dark" : "default",
        fontFamily: getComputedStyle(document.body).fontFamily,
        flowchart: { htmlLabels: true, curve: "basis", useMaxWidth: true },
        sequence: { useMaxWidth: true, mirrorActors: false }, er: { useMaxWidth: true }, state: { useMaxWidth: true }, class: { useMaxWidth: true }
      });
      return true;
    }
    function tools(it) {
      if ($(".diagram-tools", it.box)) return;
      const t = document.createElement("div");
      t.className = "diagram-tools";
      t.innerHTML = '<button type="button" data-act="expand">Expand</button><button type="button" data-act="svg">SVG</button>' + (it.src ? '<button type="button" data-act="src">Source</button>' : "");
      t.addEventListener("click", async e => {
        const act = e.target.dataset.act;
        if (act === "expand") Viewer.open(it);
        else if (act === "svg") download(it);
        else if (act === "src") {
          try { await navigator.clipboard.writeText(it.src); e.target.textContent = "Copied"; } catch (err) { e.target.textContent = "Copy failed"; }
          setTimeout(() => { e.target.textContent = "Source"; }, 1400);
        }
      });
      it.box.appendChild(t);
    }
    const distance = it => { const r = it.box.getBoundingClientRect(); return r.bottom < 0 ? -r.bottom + 1 : r.top > innerHeight ? r.top - innerHeight + 1 : 0; };
    async function pump() {
      if (busy) return;
      busy = true;
      const gen = generation;
      try {
        for (;;) {
          if (gen !== generation) break;
          const pending = items.filter(i => !i.rendered);
          if (!pending.length) break;
          pending.sort((a, b) => distance(a) - distance(b));
          const it = pending[0];
          try {
            const { svg, bindFunctions } = await mermaid.render("mmd-" + it.n + "-" + gen, it.src);
            if (gen !== generation) break;
            it.pre.innerHTML = svg; it.pre.setAttribute("data-processed", "true"); it.box.classList.remove("error");
            if (bindFunctions) bindFunctions(it.pre);
            tools(it);
          } catch (err) {
            it.box.classList.add("error"); it.pre.setAttribute("data-processed", "true");
            it.pre.textContent = "Diagram error: " + (err && err.message ? err.message : err) + "\n\n" + it.src;
            $$("#dmmd-" + it.n + "-" + gen).forEach(n => n.remove());
          }
          it.rendered = true;
          await new Promise(r => setTimeout(r, 0));
        }
      } finally { busy = false; if (gen !== generation) pump(); }
    }
    function start() {
      statics.forEach(tools);
      if (!items.length) return;
      if (!init()) { items.forEach(it => { it.box.classList.add("error"); it.pre.textContent = "mermaid.min.js failed to load.\n\n" + it.src; }); return; }
      pump();
    }
    function retheme() { if (!items.length || !window.mermaid) return; generation++; init(); items.forEach(it => { it.rendered = false; }); pump(); }
    function download(it) {
      const svg = $("svg", it.pre);
      if (!svg) return;
      const c = svg.cloneNode(true);
      c.setAttribute("xmlns", "http://www.w3.org/2000/svg"); c.setAttribute("xmlns:xlink", "http://www.w3.org/1999/xlink");
      c.style.backgroundColor = getComputedStyle(it.box).backgroundColor;
      const data = '<?xml version="1.0" encoding="UTF-8"?>\n' + new XMLSerializer().serializeToString(c);
      const url = URL.createObjectURL(new Blob([data], { type: "image/svg+xml" }));
      const page = location.pathname.split("/").pop().replace(/\.html$/, "") || "index";
      const slug = it.title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 60) || "diagram";
      const a = document.createElement("a");
      a.href = url; a.download = it.name ? `nexid-${it.name}.svg` : `${page}-${String(it.n).padStart(2, "0")}-${slug}.svg`;
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 2000);
    }
    return { start, retheme, download };
  })();

  /* ---------------- full-screen diagram viewer ---------------- */
  const Viewer = (function () {
    const el = $("#viewer"), stage = $("#viewer-stage");
    let it = null, svg = null, scale = 1, x = 0, y = 0, w = 0, h = 0, drag = null, lastFocus = null;
    const apply = () => { svg.style.transform = `translate(${x}px, ${y}px) scale(${scale})`; };
    function fit() { const sw = stage.clientWidth, sh = stage.clientHeight; scale = Math.min((sw - 48) / w, (sh - 48) / h, 3); x = (sw - w * scale) / 2; y = (sh - h * scale) / 2; apply(); }
    function zoomAt(f, cx, cy) { const ns = Math.min(Math.max(scale * f, 0.1), 12); x = cx - (cx - x) * (ns / scale); y = cy - (cy - y) * (ns / scale); scale = ns; apply(); }
    const centre = () => [stage.clientWidth / 2, stage.clientHeight / 2];
    function open(item) {
      const src = $("svg", item.pre);
      if (!src) return;
      it = item; lastFocus = document.activeElement; stage.innerHTML = "";
      svg = src.cloneNode(true);
      const vb = (svg.getAttribute("viewBox") || "").split(/[\s,]+/).map(Number), box = src.getBoundingClientRect();
      w = vb.length === 4 && vb[2] ? vb[2] : box.width; h = vb.length === 4 && vb[3] ? vb[3] : box.height;
      svg.removeAttribute("style"); svg.setAttribute("width", w); svg.setAttribute("height", h);
      stage.appendChild(svg);
      stage.classList.toggle("paper", item.box.classList.contains("static"));
      $(".viewer-title", el).textContent = `${item.title} — diagram ${item.n}`;
      el.hidden = false; document.body.style.overflow = "hidden"; fit();
      $('[data-act="close"]', el).focus();
    }
    function close() { el.hidden = true; stage.innerHTML = ""; svg = null; document.body.style.overflow = ""; if (lastFocus) lastFocus.focus(); }
    el.addEventListener("click", e => {
      const act = e.target.dataset && e.target.dataset.act;
      if (act === "close") close(); else if (act === "zoom-in") zoomAt(1.25, ...centre()); else if (act === "zoom-out") zoomAt(0.8, ...centre());
      else if (act === "reset") fit(); else if (act === "svg" && it) Diagrams.download(it);
    });
    stage.addEventListener("wheel", e => { if (!svg) return; e.preventDefault(); const r = stage.getBoundingClientRect(); zoomAt(e.deltaY < 0 ? 1.12 : 1 / 1.12, e.clientX - r.left, e.clientY - r.top); }, { passive: false });
    stage.addEventListener("pointerdown", e => { if (!svg) return; drag = { px: e.clientX, py: e.clientY, x, y }; stage.setPointerCapture(e.pointerId); stage.classList.add("dragging"); });
    stage.addEventListener("pointermove", e => { if (!drag) return; x = drag.x + e.clientX - drag.px; y = drag.y + e.clientY - drag.py; apply(); });
    const end = () => { drag = null; stage.classList.remove("dragging"); };
    stage.addEventListener("pointerup", end); stage.addEventListener("pointercancel", end);
    stage.addEventListener("dblclick", e => { const r = stage.getBoundingClientRect(); zoomAt(1.6, e.clientX - r.left, e.clientY - r.top); });
    document.addEventListener("keydown", e => {
      if (el.hidden) return;
      if (e.key === "Escape") close(); else if (e.key === "+" || e.key === "=") zoomAt(1.25, ...centre()); else if (e.key === "-") zoomAt(0.8, ...centre()); else if (e.key === "0") fit();
    });
    addEventListener("resize", () => { if (svg) fit(); });
    return { open };
  })();

  /* ---------------- search ---------------- */
  (function () {
    const input = $("#search"), box = $("#search-results");
    const data = (window.NEXID_SEARCH || []).map(d => ({ ...d, lt: d.t.toLowerCase(), lx: d.x.toLowerCase(), lp: d.p.toLowerCase() }));
    let sel = -1;
    const esc = s => s.replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
    const reEsc = s => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    const mark = (text, terms) => terms.reduce((out, t) => out.replace(new RegExp("(" + reEsc(esc(t)) + ")", "ig"), "<mark>$1</mark>"), esc(text));
    function snippet(x, terms) {
      const lx = x.toLowerCase();
      let i = Math.min(...terms.map(t => { const p = lx.indexOf(t); return p < 0 ? Infinity : p; }));
      if (!isFinite(i)) i = 0;
      const s = Math.max(0, i - 60);
      return (s > 0 ? "…" : "") + x.slice(s, s + 200) + (s + 200 < x.length ? "…" : "");
    }
    function run() {
      const q = input.value.trim().toLowerCase();
      sel = -1;
      if (q.length < 2) { box.hidden = true; box.innerHTML = ""; return; }
      const terms = q.split(/\s+/).filter(Boolean), hits = [];
      for (const d of data) {
        let score = 0, ok = true;
        for (const t of terms) {
          const inT = d.lt.includes(t), inX = d.lx.includes(t), inP = d.lp.includes(t);
          if (!inT && !inX && !inP) { ok = false; break; }
          score += (inT ? 12 : 0) + (d.lt.startsWith(t) ? 4 : 0) + (inP ? 2 : 0) + (inX ? 1 + Math.min(d.lx.split(t).length - 1, 5) * 0.3 : 0);
        }
        if (d.p.startsWith("API")) score *= 0.8; // prefer prose over reference entries
        if (ok) hits.push({ d, score });
      }
      hits.sort((a, b) => b.score - a.score);
      const topHits = hits.slice(0, 14);
      box.innerHTML = topHits.length
        ? topHits.map(({ d }) => `<a href="${esc(siteRoot + d.u)}" role="option"><div class="r-page">${esc(d.p)}</div><div class="r-title">${mark(d.t, terms)}</div><div class="r-snip">${mark(snippet(d.x, terms), terms)}</div></a>`).join("")
        : '<div class="empty">No results for “' + esc(input.value.trim()) + '”</div>';
      box.hidden = false;
    }
    function move(dir) {
      const links = $$("a", box);
      if (!links.length) return;
      sel = (sel + dir + links.length) % links.length;
      links.forEach((a, i) => a.classList.toggle("sel", i === sel));
      links[sel].scrollIntoView({ block: "nearest" });
    }
    input.addEventListener("input", run);
    input.addEventListener("focus", () => { if (input.value.trim().length >= 2) run(); });
    input.addEventListener("keydown", e => {
      if (e.key === "ArrowDown") { e.preventDefault(); move(1); }
      else if (e.key === "ArrowUp") { e.preventDefault(); move(-1); }
      else if (e.key === "Enter") { const a = $$("a", box)[sel < 0 ? 0 : sel]; if (a) location.href = a.href; }
      else if (e.key === "Escape") { box.hidden = true; input.blur(); }
    });
    box.addEventListener("click", e => { if (e.target.closest("a")) box.hidden = true; });
    document.addEventListener("click", e => { if (!e.target.closest(".search")) box.hidden = true; });
    document.addEventListener("keydown", e => {
      if (e.key === "/" && !/^(INPUT|TEXTAREA)$/.test(document.activeElement.tagName) && $("#viewer").hidden) { e.preventDefault(); input.focus(); input.select(); }
    });
  })();

  Diagrams.start();
})();
