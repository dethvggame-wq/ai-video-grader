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
    start: 0, end: 4, textAlign: null, strokes: null, shadow3d: null, loop: "",
  };
  const OUTS = { fade: "Fade", slide_down: "រអិលចុះ", slide_up: "រអិលឡើង", slide_left: "រអិលទៅឆ្វេង", slide_right: "រអិលទៅស្តាំ",
    zoom: "Zoom តូច", pop: "Pop ផ្ទុះ", blur: "Blur", wipe: "Wipe", typewriter: "លុបម្តងមួយតួ", none: "គ្មាន" };
  const IMG_OUTS = { fade: "Fade", slide_down: "រអិលចុះ", slide_up: "រអិលឡើង", zoom: "Zoom តូច", pop: "Pop ផ្ទុះ", spin: "Spin", none: "គ្មាន" };
  const easeIn = p => p * p * p;
  const LOOPS = { "": "គ្មាន", pulse: "លោតញ័រ (Pulse)", float: "អណ្តែត (Float)", wiggle: "យោល (Wiggle)" };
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
  function getStrokes(L) {
    if (Array.isArray(L.strokes) && L.strokes.length) return L.strokes.filter(s => s && s.color);
    return L.stroke ? [{ color: L.stroke, width: L.strokeW || 0.08 }] : [];
  }
  function fontStr(L, px) { return `${L.weight >= 600 ? 700 : 400} ${px}px "${L.font}", "${KM_FALLBACK}", sans-serif`; }

  function drawBullet(ctx, L, i, cx, cy, px) {
    const r = px * 0.5;
    if (L.bullet === "num") {
      ctx.fillStyle = L.bulletColor; ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = L.bulletInk || "#fff"; ctx.font = `700 ${px * 0.5}px "Inter", sans-serif`;
      ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(String(i + 1), cx, cy + px * 0.02);
    } else if (L.bullet === "check") {
      ctx.fillStyle = L.bulletColor; ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = L.bulletInk || "#fff"; ctx.lineWidth = px * 0.09; ctx.lineCap = "round"; ctx.lineJoin = "round";
      ctx.beginPath(); ctx.moveTo(cx - r * 0.45, cy + r * 0.02); ctx.lineTo(cx - r * 0.1, cy + r * 0.38);
      ctx.lineTo(cx + r * 0.5, cy - r * 0.35); ctx.stroke();
    } else if (L.bullet === "dot") {
      ctx.fillStyle = L.bulletColor; ctx.beginPath(); ctx.arc(cx, cy, r * 0.4, 0, Math.PI * 2); ctx.fill();
    }
  }

  /* គូរ layer មួយនៅពេល t (វិនាទីក្នុង video) — ត្រឡប់ bounds សម្រាប់ចុចអូស */
  /* ---------------- Keyframes ---------------- */
  const KFP = { text: ["x", "y", "size", "rotate"], image: ["x", "y", "scale", "rotate", "opacity"], blur: ["x", "y", "w", "h"] };
  const typeOf = L => L.type || "text";
  const smooth = p => p * p * (3 - 2 * p);
  /* តម្លៃ x,y,... នៅពេល t (ពី keyframe) */
  function atTime(L, t) {
    const kf = L.kf;
    if (!kf || !kf.length) return L;
    const rel = t - L.start, props = KFP[typeOf(L)], out = Object.assign({}, L);
    let a = kf[0], b = kf[kf.length - 1];
    if (rel <= a.t) b = a; else if (rel >= b.t) a = b;
    else for (let i = 0; i < kf.length - 1; i++) if (rel >= kf[i].t && rel <= kf[i + 1].t) { a = kf[i]; b = kf[i + 1]; break; }
    const p = a === b ? 0 : smooth(clamp((rel - a.t) / Math.max(1e-6, b.t - a.t)));
    for (const k of props) {
      const va = a[k] ?? L[k], vb = b[k] ?? L[k];
      if (typeof va === "number" && typeof vb === "number") out[k] = va + (vb - va) * p;
    }
    return out;
  }
  function snapshot(L, t) { const v = atTime(L, t), o = {}; for (const k of KFP[typeOf(L)]) if (typeof v[k] === "number") o[k] = v[k]; return o; }
  /* យក keyframe នៅពេល t (បង្កើតថ្មីបើមិនទាន់មាន) */
  function ensureKF(L, t) {
    const rel = clamp(t - L.start, 0, L.end - L.start);
    L.kf = L.kf || [];
    let k = L.kf.find(k => Math.abs(k.t - rel) < 0.04);
    if (!k) { k = Object.assign({ t: rel }, snapshot(L, t)); L.kf.push(k); L.kf.sort((a, b) => a.t - b.t); }
    return k;
  }
  function kfAt(L, t) { const rel = t - L.start; return (L.kf || []).find(k => Math.abs(k.t - rel) < 0.04) || null; }

  /* ---------------- ចលនាចូល/ចេញ សម្រាប់រូបភាព ---------------- */
  function introOutro(L, tl, dur, size) {
    const p = clamp(tl / Math.max(0.05, L.durIn ?? 0.5)), e = easeOut(p);
    const ot = L.animOut ?? "fade", q = ot === "none" ? 0 : 1 - clamp((dur - tl) / Math.max(0.05, L.durOut ?? 0.4));
    let a = 1, dx = 0, dy = 0, sc = 1, rot = 0;
    switch (L.anim) {
      case "fade": a *= e; break;
      case "pop": a *= clamp(p * 3); sc = 0.4 + 0.6 * easeBack(p); break;
      case "zoom": a *= e; sc = 1.6 - 0.6 * e; break;
      case "slide_up": a *= e; dy = (1 - e) * size * 0.8; break;
      case "slide_left": a *= e; dx = -(1 - e) * size * 1.2; break;
      case "bounce": a *= clamp(p * 4); dy = -(1 - easeBounce(p)) * size * 1.5; break;
      case "spin": a *= e; rot = (1 - e) * -180; sc = 0.3 + 0.7 * e; break;
    }
    if (q > 0) {
      const qi = easeIn(q); a *= 1 - q;
      if (ot === "slide_down") dy += qi * size * 0.8; else if (ot === "slide_up") dy -= qi * size * 0.8;
      else if (ot === "zoom") sc *= 1 - 0.7 * qi; else if (ot === "pop") sc *= 1 + 0.5 * q;
      else if (ot === "spin") { rot += qi * 180; sc *= 1 - 0.7 * qi; }
    }
    const lk = clamp((tl - (L.durIn ?? 0.5)) / 0.3);
    if (L.loop === "pulse") sc *= 1 + 0.05 * Math.sin(tl * 6) * lk;
    if (L.loop === "float") dy += Math.sin(tl * 2.2) * size * 0.06 * lk;
    if (L.loop === "wiggle") rot += Math.sin(tl * 5) * 4 * lk;
    return { a, dx, dy, sc, rot };
  }

  /* ---------------- Sticker / Logo ---------------- */
  const IMGS = new Map();
  function getImg(src, onload) {
    let im = IMGS.get(src);
    if (!im) { im = new Image(); im.onload = () => onload && onload(); im.src = src; IMGS.set(src, im); }
    return im;
  }
  async function preloadImages(layers) {
    await Promise.all(layers.filter(l => l.type === "image").map(l => { const im = getImg(l.src); return im.complete ? 0 : im.decode().catch(() => 0); }));
  }
  function drawImageLayer(ctx, W, H, layer, t) {
    if (t < layer.start || t > layer.end) return null;
    const L = atTime(Object.assign({ scale: 0.3, opacity: 1, rotate: 0, anim: "fade", loop: "" }, layer), t);
    const im = getImg(L.src, L.onload);
    const iw = im.naturalWidth || L.iw || 1, ih = im.naturalHeight || L.ih || 1;
    const w = L.scale * Math.min(W, H), h = w * ih / iw, cx = L.x * W, cy = L.y * H;
    const f = introOutro(L, t - L.start, Math.max(0.1, L.end - L.start), w);
    if (im.complete && im.naturalWidth) {
      ctx.save(); ctx.globalAlpha = clamp(L.opacity * f.a);
      ctx.translate(cx + f.dx, cy + f.dy); ctx.rotate(((L.rotate || 0) + f.rot) * Math.PI / 180); ctx.scale(f.sc, f.sc);
      if (L.shadow) { const sa = clamp((L.shadowAmt ?? 50) / 100); ctx.shadowColor = hexA(L.shadowColor || "#000000", (0.2 + 0.7 * sa).toFixed(2));
        ctx.shadowBlur = w * (0.02 + 0.1 * sa); ctx.shadowOffsetY = w * (0.005 + 0.04 * sa); }
      ctx.drawImage(im, -w / 2, -h / 2, w, h); ctx.restore();
    }
    return { x: cx - w / 2, y: cy - h / 2, w, h };
  }

  /* ---------------- Blur / Mosaic ---------------- */
  function blurRect(W, H, layer, t) {
    const L = atTime(layer, t), w = L.w * W, h = L.h * H;
    return { x: L.x * W - w / 2, y: L.y * H - h / 2, w, h, L };
  }
  function shapePath(ctx, r, shape) {
    ctx.beginPath();
    if (shape === "oval") ctx.ellipse(r.x + r.w / 2, r.y + r.h / 2, r.w / 2, r.h / 2, 0, 0, Math.PI * 2);
    else ctx.rect(r.x, r.y, r.w, r.h);
  }
  /* Blur / Mosaic preview — ធ្វើតែលើតំបន់ប្រអប់ប៉ុណ្ណោះ (លឿន សូម្បីពេលចាក់ video) */
  const _tmp = document.createElement("canvas"), _sm = document.createElement("canvas");
  function srcSize(img) {
    return [img.videoWidth || img.naturalWidth || img.width || 1, img.videoHeight || img.naturalHeight || img.height || 1];
  }
  function drawBlurPreview(ctx, W, H, layers, t, img) {
    const out = {};
    for (const l of layers) {
      if (l.type !== "blur" || t < l.start || t > l.end) continue;
      const r = blurRect(W, H, l, t); out[l.id] = { x: r.x, y: r.y, w: r.w, h: r.h };
      if (!img || r.w < 2 || r.h < 2) continue;
      const st = clamp((l.strength ?? 50) / 100), base = Math.min(W, H);
      const rad = Math.max(2, base / 28 * (0.3 + 1.7 * st)), pad = l.mode === "mosaic" ? 0 : Math.ceil(rad * 2);
      const [iw, ih] = srcSize(img), sx = iw / W, sy = ih / H;
      const x0 = Math.max(0, r.x - pad), y0 = Math.max(0, r.y - pad);
      const x1 = Math.min(W, r.x + r.w + pad), y1 = Math.min(H, r.y + r.h + pad), w = Math.ceil(x1 - x0), h = Math.ceil(y1 - y0);
      if (w < 2 || h < 2) continue;
      _tmp.width = w; _tmp.height = h; const tx = _tmp.getContext("2d");
      if (l.mode === "mosaic") {
        const k = Math.max(3, Math.round(base / 36 * (0.4 + 2 * st)));
        _sm.width = Math.max(1, Math.ceil(w / k)); _sm.height = Math.max(1, Math.ceil(h / k));
        _sm.getContext("2d").drawImage(img, x0 * sx, y0 * sy, w * sx, h * sy, 0, 0, _sm.width, _sm.height);
        tx.imageSmoothingEnabled = false; tx.drawImage(_sm, 0, 0, _sm.width * k, _sm.height * k);
      } else {
        tx.filter = `blur(${rad.toFixed(1)}px)`; tx.drawImage(img, x0 * sx, y0 * sy, w * sx, h * sy, 0, 0, w, h);
      }
      ctx.save(); shapePath(ctx, r, l.shape); ctx.clip(); ctx.drawImage(_tmp, x0, y0); ctx.restore();
    }
    return out;
  }
  /* Mask របស់ blur layer មួយ (ស = កន្លែងត្រូវ blur) សម្រាប់ export */
  function drawMaskOne(ctx, W, H, l, t) {
    ctx.save(); ctx.filter = "none"; ctx.fillStyle = "#000"; ctx.fillRect(0, 0, W, H);
    if (t >= l.start - 0.001 && t <= l.end + 0.001) {
      const r = blurRect(W, H, l, Math.max(l.start, Math.min(l.end, t))), fe = (l.feather ?? 0.15) * Math.min(r.w, r.h) * 0.5;
      ctx.filter = fe > 0.5 ? `blur(${fe.toFixed(1)}px)` : "none"; ctx.fillStyle = "#fff"; shapePath(ctx, r, l.shape); ctx.fill();
    }
    ctx.restore();
  }
  /* Mask សម្រាប់ export៖ ក្រហម = blur, បៃតង = mosaic */
  function drawMask(ctx, W, H, layers, t) {
    ctx.save(); ctx.globalCompositeOperation = "source-over"; ctx.fillStyle = "#000"; ctx.fillRect(0, 0, W, H);
    ctx.globalCompositeOperation = "lighter";
    for (const l of layers) {
      if (l.type !== "blur" || t < l.start || t > l.end) continue;
      const r = blurRect(W, H, l, t), fe = (l.feather ?? 0.15) * Math.min(r.w, r.h) * 0.5;
      ctx.filter = fe > 0.5 ? `blur(${fe.toFixed(1)}px)` : "none";
      ctx.fillStyle = l.mode === "mosaic" ? "#00ff00" : "#ff0000";
      shapePath(ctx, r, l.shape); ctx.fill();
    }
    ctx.restore();
  }

  function drawLayer(ctx, W, H, layer, t) {
    if (layer.type === "image") return drawImageLayer(ctx, W, H, layer, t);
    if (layer.type === "blur") return null;
    if (t < layer.start || t > layer.end) return null;
    const L = atTime(Object.assign({}, DEFAULTS, layer), t);
    if (t < L.start || t > L.end) return null;
    const tl = t - L.start, dur = Math.max(0.1, L.end - L.start);
    const px = Math.max(4, L.size * Math.min(W, H));   // គិតតាមជ្រុងខ្លី → video បញ្ឈរ/ផ្តេក ដូចគ្នា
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
    const OT = L.animOut || "fade";
    const outP = OT === "none" ? 1 : clamp((dur - tl) / Math.max(0.05, L.durOut));
    const q = 1 - outP, qi = easeIn(q);                   // ដំណើរការចេញ 0 → 1
    const bcx = left + blockW / 2, bcy = ay;
    const loop = L.loop || (L.wiggle ? "wiggle" : ""), lk = clamp((tl - L.durIn) / 0.3);
    const rot = (L.rotate || 0) + (loop === "wiggle" ? Math.sin(tl * 5) * 3 * lk : 0);
    const lsc = loop === "pulse" ? 1 + 0.045 * Math.sin(tl * 6) * lk : 1;
    const ldy = loop === "float" ? Math.sin(tl * 2.2) * px * 0.12 * lk : 0;
    if (rot || lsc !== 1 || ldy) {
      ctx.translate(bcx, bcy + ldy); ctx.rotate(rot * Math.PI / 180); ctx.scale(lsc, lsc); ctx.translate(-bcx, -bcy);
    }

    // box ធំមួយសម្រាប់ទាំង block
    const firstP = clamp(tl / Math.max(0.05, L.durIn));
    if (box && box.mode !== "line") {
      ctx.save();
      ctx.globalAlpha = (box.opacity ?? 1) * easeOut(firstP) * (OT === "wipe" ? 1 : outP);
      if (L.anim === "wipe" || OT === "wipe") { ctx.beginPath(); const wp = (L.anim === "wipe" ? easeOut(firstP) : 1) * (OT === "wipe" ? 1 - qi : 1);
        ctx.rect(left, top, blockW * wp, blockH); ctx.clip(); }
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
    if (OT === "typewriter" && q > 0) {
      const total = lines.reduce((n, s) => n + graphemes(s).length, 0);
      reveal = Math.min(reveal, Math.floor(total * (1 - q)));
    }

    let used = 0;
    lines.forEach((line, i) => {
      const g = graphemes(line);
      let shown = line;
      if (reveal !== Infinity) { shown = g.slice(0, Math.max(0, reveal - used)).join(""); used += g.length; }
      const p = clamp((tl - i * L.stagger) / Math.max(0.05, L.durIn));
      if (p <= 0 && L.anim !== "typewriter") return;
      if (reveal !== Infinity && !shown) return;
      const e = easeOut(p);
      const w = widths[i];
      const ta = L.textAlign || L.align;
      const lx = ta === "left" ? left + padX : ta === "right" ? left + blockW - padX - w : left + (blockW - w) / 2;
      const ly = top + padY + lineH * i + lineH / 2;
      const cx = lx + w / 2;

      ctx.save();
      let alpha = 1, dx = 0, dy = 0, sc = 1;
      const inP = OT === "same" ? Math.min(p, outP) : p;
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
      if (q > 0 && OT !== "same") {                     // Effect ពេលចេញ
        if (!["wipe", "typewriter", "none"].includes(OT)) alpha *= 1 - q;
        const far = Math.min(W * 0.25, w + px);
        if (OT === "slide_down") dy += qi * px * 0.9; else if (OT === "slide_up") dy -= qi * px * 0.9;
        else if (OT === "slide_left") dx -= qi * far; else if (OT === "slide_right") dx += qi * far;
        else if (OT === "zoom") sc *= 1 - 0.7 * qi; else if (OT === "pop") sc *= 1 + 0.45 * q;
        else if (OT === "blur") ctx.filter = `blur(${(q * px * 0.35).toFixed(1)}px)`;
      } else if (OT === "same") alpha *= 1;
      ctx.globalAlpha = clamp(alpha);
      ctx.translate(cx + dx, ly + dy); ctx.scale(sc, sc); ctx.translate(-cx, -ly);

      if (L.anim === "wipe" || (OT === "wipe" && q > 0)) { ctx.beginPath();
        ctx.rect(lx - padX - bulletW, ly - lineH, (w + padX * 2 + bulletW) * (L.anim === "wipe" ? e : 1) * (OT === "wipe" ? 1 - qi : 1), lineH * 2); ctx.clip(); }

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
      if (L.shadow && !L.glow) { const sa = clamp((L.shadowAmt ?? 50) / 100);
        ctx.shadowColor = hexA(L.shadowColor || "#000000", (0.2 + 0.75 * sa).toFixed(2)); ctx.shadowBlur = px * (0.06 + 0.32 * sa); ctx.shadowOffsetY = px * (0.015 + 0.09 * sa); }
      const ga = clamp((L.glowAmt ?? 60) / 100);         // ✨ កម្រិត Glow 0–100
      if (L.glow) { ctx.shadowColor = L.glow; ctx.shadowBlur = px * (0.12 + 0.9 * ga); ctx.shadowOffsetY = 0; }
      const strokes = getStrokes(L);
      if (L.shadow3d && L.shadow3d.color) {               // ស្រមោល 3D (extrude)
        const depth = px * (L.shadow3d.depth ?? 0.08), step = Math.max(1, px * 0.015);
        const outer = strokes.reduce((a, s) => a + (s.width || 0), 0);
        ctx.save(); ctx.shadowColor = "transparent"; ctx.fillStyle = L.shadow3d.color; ctx.strokeStyle = L.shadow3d.color;
        ctx.lineJoin = "round"; ctx.lineWidth = px * outer * 2;
        for (let d = depth; d > 0; d -= step) { if (outer) ctx.strokeText(shown, tx + d, ly + d); ctx.fillText(shown, tx + d, ly + d); }
        ctx.restore();
      }
      if (strokes.length) {                               // គែមច្រើនជាន់ (ខាងក្រៅ → ខាងក្នុង)
        ctx.lineJoin = "round"; ctx.miterLimit = 2;
        const cum = []; strokes.reduce((a, st, i) => (cum[i] = a + (st.width || 0.06)), 0);
        for (let i = strokes.length - 1; i >= 0; i--) {
          ctx.strokeStyle = strokes[i].color; ctx.lineWidth = px * cum[i] * 2;
          ctx.strokeText(shown, tx, ly); if (i === strokes.length - 1) ctx.shadowColor = "transparent";
        }
      }
      ctx.fillStyle = fill; ctx.fillText(shown, tx, ly);
      if (L.glow) {
        ctx.shadowColor = L.glow; ctx.shadowBlur = px * (0.05 + 0.3 * ga); ctx.fillText(shown, tx, ly);
        if (ga > 0.5) { ctx.shadowBlur = px * (0.3 + 0.9 * ga); ctx.fillText(shown, tx, ly); }      // ខ្លាំង → ភ្លឺបន្ថែម
        if (ga > 0.8) { ctx.shadowBlur = px * 1.4 * ga; ctx.fillText(shown, tx, ly); ctx.fillText(shown, tx, ly); }
      }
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

  return { DEFAULTS, ANIMS, LOOPS, KFP, getStrokes, drawLayer, drawAll, loadFont, isLoaded: f => loaded.has(f),
           OUTS, IMG_OUTS, atTime, ensureKF, kfAt, snapshot, drawBlurPreview, drawMaskOne, blurRect, preloadImages, getImg };
})();
