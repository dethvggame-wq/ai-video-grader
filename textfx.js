/* ==========================================================================
   TextFX — ម៉ាស៊ីនគូរអក្សរមានចលនាលើ canvas (គាំទ្រអក្សរខ្មែរពេញលេញ)
   ទំហំ និងទីតាំងទាំងអស់គិតជាភាគរយនៃ video ដូច្នេះ preview និង export ដូចគ្នា
   ========================================================================== */
const TextFX = (() => {
  const DEFAULTS = {
    text: "Text", font: "Kantumruy Pro", weight: 700, size: 0.08, color: "#ffffff", color2: null,
    stroke: null, strokeW: 0.08, shadow: true, glow: null, box: null, highlight: null,
    bullet: "", bulletColor: "#22c55e", align: "center", x: 0.5, y: 0.5, lineGap: 1.4,
    anim: "fade", animOut: "fade", durIn: 0.6, durOut: 0.4, stagger: 0, wiggle: false, rotate: 0,
    start: 0, end: 4,
  };
  const ANIMS = {
    fade: "Fade", slide_up: "រអិលឡើង", slide_left: "រអិលពីឆ្វេង", pop: "Pop", zoom: "Zoom",
    typewriter: "វាយម្តងមួយតួ", wipe: "Wipe", blur: "Blur", bounce: "Bounce", highlight: "Highlight",
  };
  const KM_FALLBACK = "Kantumruy Pro";

  const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
  const easeOut = p => 1 - Math.pow(1 - p, 3);
  const easeBack = p => { const c = 1.70158, c3 = c + 1; return 1 + c3 * Math.pow(p - 1, 3) + c * Math.pow(p - 1, 2); };
  const easeBounce = p => {
    const n = 7.5625, d = 2.75;
    if (p < 1 / d) return n * p * p;
    if (p < 2 / d) return n * (p -= 1.5 / d) * p + 0.75;
    if (p < 2.5 / d) return n * (p -= 2.25 / d) * p + 0.9375;
    return n * (p -= 2.625 / d) * p + 0.984375;
  };
  const seg = typeof Intl !== "undefined" && Intl.Segmenter ? new Intl.Segmenter("km", { granularity: "grapheme" }) : null;
  const graphemes = s => seg ? Array.from(seg.segment(s), x => x.segment) : Array.from(s);

  function hexA(hex, a) {
    const h = (hex || "#000").replace("#", "");
    const n = parseInt(h.length === 3 ? h.split("").map(c => c + c).join("") : h, 16);
    return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
  }
  function roundRect(ctx, x, y, w, h, r) {
    r = Math.min(r, h / 2, w / 2);
    ctx.beginPath(); ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r); ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
  }
  function fontStr(L, px) { return `${L.weight >= 600 ? 700 : 400} ${px}px "${L.font}", "${KM_FALLBACK}", sans-serif`; }

  function drawBullet(ctx, L, i, cx, cy, px) {
    const r = px * 0.5;
    if (L.bullet === "num") {
      ctx.fillStyle = L.bulletColor; ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#fff"; ctx.font = `700 ${px * 0.5}px "Inter", sans-serif`;
      ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(String(i + 1), cx, cy + px * 0.02);
    } else if (L.bullet === "check") {
      ctx.fillStyle = L.bulletColor; ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = "#fff"; ctx.lineWidth = px * 0.09; ctx.lineCap = "round"; ctx.lineJoin = "round";
      ctx.beginPath(); ctx.moveTo(cx - r * 0.45, cy + r * 0.02); ctx.lineTo(cx - r * 0.1, cy + r * 0.38);
      ctx.lineTo(cx + r * 0.5, cy - r * 0.35); ctx.stroke();
    } else if (L.bullet === "dot") {
      ctx.fillStyle = L.bulletColor; ctx.beginPath(); ctx.arc(cx, cy, r * 0.4, 0, Math.PI * 2); ctx.fill();
    }
  }

  /* គូរ layer មួយនៅពេល t (វិនាទីក្នុង video) — ត្រឡប់ bounds សម្រាប់ចុចអូស */
  function drawLayer(ctx, W, H, layer, t) {
    const L = Object.assign({}, DEFAULTS, layer);
    if (t < L.start || t > L.end) return null;
    const tl = t - L.start, dur = Math.max(0.1, L.end - L.start);
    const px = Math.max(4, L.size * H);
    const lines = String(L.text || "").split("\n");
    const lineH = px * L.lineGap;
    const bulletW = L.bullet ? px * 1.3 : 0;
    const box = L.box;
    const padX = box ? px * (box.padX ?? 0.45) : 0, padY = box ? px * (box.padY ?? 0.2) : 0;

    ctx.save();
    ctx.font = fontStr(L, px);
    const widths = lines.map(s => ctx.measureText(s).width + bulletW);
    const blockW = Math.max(...widths, 1) + padX * 2;
    const blockH = lines.length * lineH + padY * 2 - (box && box.mode === "line" ? 0 : 0);
    const ax = L.x * W, ay = L.y * H;
    const left = L.align === "left" ? ax : L.align === "right" ? ax - blockW : ax - blockW / 2;
    const top = ay - blockH / 2;

    // out (ចាកចេញ)
    const outP = L.animOut === "none" ? 1 : clamp((dur - tl) / Math.max(0.05, L.durOut));
    if (L.rotate || L.wiggle) {
      const rot = (L.rotate || 0) + (L.wiggle ? Math.sin(tl * 5) * 3 * clamp(tl / L.durIn) : 0);
      ctx.translate(ax, ay); ctx.rotate(rot * Math.PI / 180); ctx.translate(-ax, -ay);
    }

    // box ធំមួយសម្រាប់ទាំង block
    const firstP = clamp(tl / Math.max(0.05, L.durIn));
    if (box && box.mode !== "line") {
      ctx.save();
      ctx.globalAlpha = (box.opacity ?? 1) * easeOut(firstP) * (L.animOut === "same" ? outP : outP);
      if (L.anim === "wipe") { ctx.beginPath(); ctx.rect(left, top, blockW * easeOut(firstP), blockH); ctx.clip(); }
      if (L.anim === "pop" || L.anim === "zoom") {
        const s = L.anim === "pop" ? 0.4 + 0.6 * easeBack(firstP) : 1.5 - 0.5 * easeOut(firstP);
        ctx.translate(ax, ay); ctx.scale(s, s); ctx.translate(-ax, -ay);
      }
      ctx.fillStyle = box.color; roundRect(ctx, left, top, blockW, blockH, px * (box.radius ?? 0.2)); ctx.fill();
      ctx.restore();
    }

    // typewriter៖ រាប់តួអក្សរ (grapheme) ដែលបង្ហាញ
    let reveal = Infinity;
    if (L.anim === "typewriter") {
      const total = lines.reduce((n, s) => n + graphemes(s).length, 0);
      const tw = Math.max(L.durIn, total * 0.05);
      reveal = Math.floor(clamp(tl / tw) * total);
    }

    let used = 0;
    lines.forEach((line, i) => {
      const g = graphemes(line);
      let shown = line;
      if (reveal !== Infinity) { shown = g.slice(0, Math.max(0, reveal - used)).join(""); used += g.length; }
      const p = clamp((tl - i * L.stagger) / Math.max(0.05, L.durIn));
      if (p <= 0 && L.anim !== "typewriter") return;
      const e = easeOut(p);
      const w = widths[i];
      const lx = L.align === "left" ? left + padX : L.align === "right" ? left + blockW - padX - w : left + (blockW - w) / 2;
      const ly = top + padY + lineH * i + lineH / 2;
      const cx = lx + w / 2;

      ctx.save();
      let alpha = outP, dx = 0, dy = 0, sc = 1;
      const inP = L.animOut === "same" ? Math.min(p, outP) : p;
      const ie = easeOut(inP);
      switch (L.anim) {
        case "fade": alpha *= ie; break;
        case "slide_up": alpha *= ie; dy = (1 - ie) * px * 0.9; break;
        case "slide_left": alpha *= ie; dx = -(1 - ie) * Math.min(W * 0.25, w + px); break;
        case "pop": alpha *= clamp(inP * 3); sc = 0.4 + 0.6 * easeBack(inP); break;
        case "zoom": alpha *= ie; sc = 1.6 - 0.6 * ie; break;
        case "blur": alpha *= ie; ctx.filter = `blur(${((1 - ie) * px * 0.35).toFixed(1)}px)`; break;
        case "bounce": alpha *= clamp(inP * 4); dy = -(1 - easeBounce(inP)) * px * 2.2; break;
        case "wipe": case "highlight": case "typewriter": break;
      }
      ctx.globalAlpha = clamp(alpha);
      ctx.translate(cx + dx, ly + dy); ctx.scale(sc, sc); ctx.translate(-cx, -ly);

      if (L.anim === "wipe") { ctx.beginPath(); ctx.rect(lx - padX - bulletW, ly - lineH, (w + padX * 2) * e, lineH * 2); ctx.clip(); }

      if (box && box.mode === "line") {
        ctx.save(); ctx.globalAlpha *= (box.opacity ?? 1); ctx.fillStyle = box.color;
        roundRect(ctx, lx - padX, ly - lineH / 2 - padY * 0.3, w + padX * 2, lineH + padY * 0.6, px * (box.radius ?? 0.2));
        ctx.fill(); ctx.restore();
      }
      if (L.highlight) {
        const hp = L.anim === "highlight" ? e : 1;
        ctx.save(); ctx.fillStyle = L.highlight;
        roundRect(ctx, lx - px * 0.2, ly - px * 0.55, (w + px * 0.4) * hp, px * 1.1, px * 0.12); ctx.fill(); ctx.restore();
      }
      if (L.bullet) drawBullet(ctx, L, i, lx + px * 0.5, ly, px);

      ctx.font = fontStr(L, px); ctx.textAlign = "left"; ctx.textBaseline = "middle";
      const tx = lx + bulletW;
      let fill = L.color;
      if (L.color2) { const gr = ctx.createLinearGradient(0, ly - px * 0.55, 0, ly + px * 0.55); gr.addColorStop(0, L.color); gr.addColorStop(1, L.color2); fill = gr; }
      if (L.shadow && !L.glow) { ctx.shadowColor = "rgba(0,0,0,0.55)"; ctx.shadowBlur = px * 0.18; ctx.shadowOffsetY = px * 0.05; }
      if (L.glow) { ctx.shadowColor = L.glow; ctx.shadowBlur = px * 0.6; }
      if (L.stroke) {
        ctx.lineJoin = "round"; ctx.miterLimit = 2; ctx.strokeStyle = L.stroke; ctx.lineWidth = px * L.strokeW * 2;
        ctx.strokeText(shown, tx, ly); ctx.shadowColor = "transparent";
      }
      ctx.fillStyle = fill; ctx.fillText(shown, tx, ly);
      if (L.glow) { ctx.shadowBlur = px * 0.25; ctx.fillText(shown, tx, ly); }
      if (L.anim === "typewriter" && reveal !== Infinity && used - g.length < reveal && reveal < used && Math.floor(tl * 2.5) % 2 === 0) {
        const cw = ctx.measureText(shown).width; ctx.shadowColor = "transparent";
        ctx.fillRect(tx + cw + px * 0.05, ly - px * 0.45, px * 0.06, px * 0.9);
      }
      ctx.restore();
    });
    ctx.restore();
    return { x: left, y: top, w: blockW, h: blockH };
  }

  function drawAll(ctx, W, H, layers, t) {
    const bounds = {};
    for (const L of layers) { const b = drawLayer(ctx, W, H, L, t); if (b) bounds[L.id] = b; }
    return bounds;
  }

  /* ផ្ទុក font ពី base64 (មកពី Python) */
  const loaded = new Set();
  async function loadFont(family, files) {
    if (loaded.has(family) || !files) return;
    const tasks = [];
    for (const [w, b64] of Object.entries(files)) {
      if (!b64) continue;
      const bin = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
      const ff = new FontFace(family, bin.buffer, { weight: String(w) });
      tasks.push(ff.load().then(f => document.fonts.add(f)));
      if (w === "400" && !files["700"]) {   // គ្មាន bold → ប្រើ regular ជំនួស
        const fb = new FontFace(family, bin.buffer.slice(0), { weight: "700" });
        tasks.push(fb.load().then(f => document.fonts.add(f)));
      }
    }
    await Promise.all(tasks); loaded.add(family);
  }

  return { DEFAULTS, ANIMS, drawLayer, drawAll, loadFont, isLoaded: f => loaded.has(f) };
})();
