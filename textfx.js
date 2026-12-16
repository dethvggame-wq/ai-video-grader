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
  const LOOPS = { "": "គ្មាន", pulse: "លោតញ័រ (Pulse)", float: "អណ្តែត (Float)", wiggle: "យោល (Wiggle)",
    shine: "ពន្លឺឆ្លុះ (Shine)", glitch: "Glitch", shake: "ញ័រ (Shake)", wave: "រលកតួអក្សរ (Wave)",
    flicker: "ភ្លឹបភ្លែត Neon", rainbow: "ឥន្ទធនូ (Rainbow)", jump: "លោតម្តងមួយតួ", heartbeat: "បេះដូងលោត", swing: "យោលដូចប៉ោល" };
  const ANIMS = {
    fade: "Fade", slide_up: "រអិលឡើង", slide_left: "រអិលពីឆ្វេង", pop: "Pop", zoom: "Zoom",
    typewriter: "វាយម្តងមួយតួ", wipe: "Wipe", blur: "Blur", bounce: "Bounce", highlight: "Highlight",
    // ✨ បែប CapCut
    l_pop: "តួអក្សរ Pop", l_drop: "តួអក្សរធ្លាក់", l_up: "តួអក្សររលកឡើង", l_blur: "តួអក្សរ Blur", l_spin: "តួអក្សរវិល",
    l_random: "តួអក្សរចៃដន្យ", zoom_big: "Zoom ធំ → តូច", motion: "រត់លឿន (Motion)", rise: "ងើបពីក្រោម",
    glitch_in: "Glitch ចូល", shake_in: "ញ័រចូល", squash: "ច្របាច់ (Squash)", flip: "ត្រឡប់ (Flip)",
    // ✨ ថ្មី v2.6
    l_flip: "តួអក្សរត្រឡប់", l_slide: "តួអក្សររត់ពីស្តាំ", l_zoom_out: "តួអក្សរធំ → តូច", l_wave_in: "តួអក្សររលកចូល",
    l_swing: "តួអក្សរយោល", l_elastic: "តួអក្សរយឺត (Elastic)", l_neon: "Neon ភ្លឺឡើង", l_glow_in: "តួអក្សរពន្លឺ",
    l_scatter: "តួអក្សរហោះមកជុំ", l_fall: "តួអក្សរជ្រុះវិល", split_open: "បើកពីកណ្តាល", slide_down: "រអិលចុះ",
    slide_right: "រអិលពីស្តាំ", stretch: "លាតផ្តេក (Stretch)", spiral: "វិលចូល (Spiral)", drop_bounce: "ធ្លាក់លោត",
    swing_in: "បើកដូចទ្វារ",
  };
  const LETTER_ANIMS = new Set(["l_pop", "l_drop", "l_up", "l_blur", "l_spin", "l_random", "l_flip", "l_slide", "l_zoom_out",
    "l_wave_in", "l_swing", "l_elastic", "l_neon", "l_glow_in", "l_scatter", "l_fall"]);
  const easeElastic = x => x <= 0 ? 0 : x >= 1 ? 1 : Math.pow(2, -10 * x) * Math.sin((x * 10 - 0.75) * (2 * Math.PI) / 3) + 1;
  const hash = n => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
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
  function fontStr(L, px) { return `${L.italic ? "italic " : ""}${L.weight >= 600 ? 700 : 400} ${px}px "${L.font}", "${KM_FALLBACK}", sans-serif`; }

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
    } else if (L.bullet === "sqcheck") {                    // ☑ ការ៉េជ្រុងមូល + ✓
      ctx.fillStyle = L.bulletColor; roundRect(ctx, cx - r, cy - r, r * 2, r * 2, r * 0.35); ctx.fill();
      ctx.strokeStyle = L.bulletInk || "#fff"; ctx.lineWidth = px * 0.09; ctx.lineCap = "round"; ctx.lineJoin = "round";
      ctx.beginPath(); ctx.moveTo(cx - r * 0.45, cy + r * 0.02); ctx.lineTo(cx - r * 0.1, cy + r * 0.38); ctx.lineTo(cx + r * 0.5, cy - r * 0.35); ctx.stroke();
    } else if (L.bullet === "sqnum" || L.bullet === "kmnum") {   // លេខក្នុងការ៉េ / លេខខ្មែរ ១ ២ ៣
      ctx.fillStyle = L.bulletColor;
      if (L.bullet === "sqnum") roundRect(ctx, cx - r, cy - r, r * 2, r * 2, r * 0.35); else { ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); }
      ctx.fill(); ctx.fillStyle = L.bulletInk || "#fff";
      const n = L.bullet === "kmnum" ? String(i + 1).replace(/\d/g, d => "០១២៣៤៥៦៧៨៩"[d]) : String(i + 1);
      ctx.font = `700 ${px * (L.bullet === "kmnum" ? 0.55 : 0.5)}px "Kantumruy Pro", "Inter", sans-serif`;
      ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(n, cx, cy + px * 0.03);
    } else if (L.bullet === "star" || L.bullet === "sparkle") {  // ★ / ✦
      const k = L.bullet === "star" ? 5 : 4, ro = r * 1.02, ri = L.bullet === "star" ? r * 0.45 : r * 0.28;
      ctx.fillStyle = L.bulletColor; ctx.beginPath();
      for (let j = 0; j < k * 2; j++) { const a = -Math.PI / 2 + j * Math.PI / k, rr = j % 2 ? ri : ro; ctx.lineTo(cx + Math.cos(a) * rr, cy + Math.sin(a) * rr); }
      ctx.closePath(); ctx.fill();
    } else if (L.bullet === "heart") {                       // ♥
      const s = r * 0.95; ctx.fillStyle = L.bulletColor; ctx.beginPath();
      ctx.moveTo(cx, cy + s * 0.85);
      ctx.bezierCurveTo(cx - s * 1.3, cy - s * 0.1, cx - s * 0.6, cy - s * 1.05, cx, cy - s * 0.4);
      ctx.bezierCurveTo(cx + s * 0.6, cy - s * 1.05, cx + s * 1.3, cy - s * 0.1, cx, cy + s * 0.85); ctx.fill();
    } else if (L.bullet === "arrow") {                       // ➜ ក្នុងរង្វង់
      ctx.fillStyle = L.bulletColor; ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = L.bulletInk || "#fff"; ctx.lineWidth = px * 0.09; ctx.lineCap = "round"; ctx.lineJoin = "round";
      ctx.beginPath(); ctx.moveTo(cx - r * 0.45, cy); ctx.lineTo(cx + r * 0.42, cy); ctx.moveTo(cx + r * 0.05, cy - r * 0.38);
      ctx.lineTo(cx + r * 0.45, cy); ctx.lineTo(cx + r * 0.05, cy + r * 0.38); ctx.stroke();
    } else if (L.bullet === "diamond") {                     // ◆
      ctx.fillStyle = L.bulletColor; ctx.beginPath(); ctx.moveTo(cx, cy - r * 0.8); ctx.lineTo(cx + r * 0.6, cy);
      ctx.lineTo(cx, cy + r * 0.8); ctx.lineTo(cx - r * 0.6, cy); ctx.closePath(); ctx.fill();
    } else if (L.bullet === "ring") {                         // ◎ រង្វង់មានចំណុច
      ctx.strokeStyle = L.bulletColor; ctx.lineWidth = px * 0.08; ctx.beginPath(); ctx.arc(cx, cy, r * 0.62, 0, Math.PI * 2); ctx.stroke();
      ctx.fillStyle = L.bulletColor; ctx.beginPath(); ctx.arc(cx, cy, r * 0.28, 0, Math.PI * 2); ctx.fill();
    } else if (L.bullet === "plus") {                         // ＋ ក្នុងរង្វង់
      ctx.fillStyle = L.bulletColor; ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = L.bulletInk || "#fff"; ctx.lineWidth = px * 0.1; ctx.lineCap = "round";
      ctx.beginPath(); ctx.moveTo(cx - r * 0.45, cy); ctx.lineTo(cx + r * 0.45, cy); ctx.moveTo(cx, cy - r * 0.45); ctx.lineTo(cx, cy + r * 0.45); ctx.stroke();
    } else if (L.bullet === "dash") {                         // ▬
      ctx.fillStyle = L.bulletColor; roundRect(ctx, cx - r * 0.7, cy - r * 0.14, r * 1.4, r * 0.28, r * 0.14); ctx.fill();
    }
  }

  /* គូរ layer មួយនៅពេល t (វិនាទីក្នុង video) — ត្រឡប់ bounds សម្រាប់ចុចអូស */
  /* ---------------- Keyframes ---------------- */
  const KFP = { text: ["x", "y", "size", "rotate"], image: ["x", "y", "scale", "rotate", "opacity"], blur: ["x", "y", "w", "h"],
                shape: ["x", "y", "w", "h", "rotate", "opacity"] };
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
    if (L.loop === "shake") { dx += Math.sin(tl * 61) * size * 0.02 * lk; dy += Math.cos(tl * 47) * size * 0.02 * lk; }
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

  /* ---------------- ⬛ Shape (ផ្ទាំង / ស្រមោល Gradient) ---------------- */
  const SHAPE_ANIMS = { drop: "ធ្លាក់ពីលើ", reveal_down: "លាតចុះ", reveal_up: "លាតឡើង", wipe: "លាតពីឆ្វេង", fade: "Fade",
    pop: "Pop", zoom: "Zoom", slide_up: "រអិលឡើង", slide_left: "រអិលពីឆ្វេង", none: "គ្មាន" };
  function shapeFill(ctx, L, w, h) {          // ពណ៌ ១ (opacity) → ពណ៌ ២ (opacity2) — opacity2 = 0 → ស្រមោលរលាយបាត់
    const o1 = clamp(L.opacity ?? 1), c1 = L.color || "#000000";
    if (!L.grad) return hexA(c1, o1);
    const o2 = clamp(L.opacity2 ?? o1), c2 = L.color2 || c1, d = L.gdir || "down";
    let g;
    if (d === "radial") g = ctx.createRadialGradient(0, 0, 0, 0, 0, Math.max(w, h) / 2);
    else if (d === "up") g = ctx.createLinearGradient(0, h / 2, 0, -h / 2);
    else if (d === "left") g = ctx.createLinearGradient(w / 2, 0, -w / 2, 0);
    else if (d === "right") g = ctx.createLinearGradient(-w / 2, 0, w / 2, 0);
    else g = ctx.createLinearGradient(0, -h / 2, 0, h / 2);
    const mid = clamp(L.gmid ?? 0);                 // ចំណែកពណ៌ដិត មុនចាប់ផ្តើមរលាយ
    g.addColorStop(0, hexA(c1, o1)); if (mid > 0.01) g.addColorStop(mid, hexA(c1, o1)); g.addColorStop(1, hexA(c2, o2));
    return g;
  }
  function drawShapeLayer(ctx, W, H, layer, t) {
    if (t < layer.start || t > layer.end) return null;
    const L = atTime(Object.assign({ shape: "rect", w: 0.6, h: 0.2, opacity: 1, rotate: 0, anim: "fade", durIn: 0.5, durOut: 0.3 }, layer), t);
    const w = L.w * W, h = L.h * H, cx = L.x * W, cy = L.y * H, tl = t - L.start, dur = Math.max(0.1, L.end - L.start);
    const p = clamp(tl / Math.max(0.05, L.durIn ?? 0.5)), e = easeOut(p);
    const base = Object.assign({}, L, { anim: ["fade", "pop", "zoom", "slide_up", "slide_left"].includes(L.anim) ? L.anim : "none" });
    const f = introOutro(base, tl, dur, Math.min(w, h));
    let clipR = null;
    if (L.anim === "drop") { f.dy -= (1 - e) * (h * 0.9 + H * 0.05); f.a *= clamp(p * 2.5); }
    if (L.anim === "reveal_down") clipR = [-w / 2, -h / 2, w, h * e];
    if (L.anim === "reveal_up") clipR = [-w / 2, h / 2 - h * e, w, h * e];
    if (L.anim === "wipe") clipR = [-w / 2, -h / 2, w * e, h];
    ctx.save(); ctx.globalAlpha = clamp(f.a);
    ctx.translate(cx + f.dx, cy + f.dy); ctx.rotate(((L.rotate || 0) + f.rot) * Math.PI / 180); ctx.scale(f.sc, f.sc);
    if (clipR) { ctx.beginPath(); ctx.rect(clipR[0] - 2, clipR[1] - 2, clipR[2] + 4, clipR[3] + 4); ctx.clip(); }
    if (L.shadow) { const sa = clamp((L.shadowAmt ?? 50) / 100); ctx.shadowColor = hexA(L.shadowColor || "#000000", (0.2 + 0.6 * sa).toFixed(2));
      ctx.shadowBlur = Math.min(w, h) * (0.04 + 0.2 * sa); ctx.shadowOffsetY = Math.min(w, h) * (0.01 + 0.05 * sa); }
    const fe = clamp(L.feather ?? 0) * Math.min(w, h) * 0.25;
    if (fe > 0.5) ctx.filter = `blur(${fe.toFixed(1)}px)`;
    const path = () => {
      ctx.beginPath();
      if (L.shape === "ellipse") ctx.ellipse(0, 0, w / 2, h / 2, 0, 0, Math.PI * 2);
      else if (L.shape === "round" || L.shape === "pill") roundRect(ctx, -w / 2, -h / 2, w, h, L.shape === "pill" ? Math.min(w, h) / 2 : clamp(L.radius ?? 0.25) * Math.min(w, h) / 2);
      else ctx.rect(-w / 2, -h / 2, w, h);
    };
    path(); ctx.fillStyle = shapeFill(ctx, L, w, h); ctx.fill();
    if (L.borderW > 0) { ctx.shadowColor = "transparent"; ctx.filter = "none"; ctx.lineWidth = L.borderW * Math.min(W, H) * 0.01;
      ctx.strokeStyle = L.borderColor || "#ffffff"; path(); ctx.stroke(); }
    ctx.restore();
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
    if (layer.type === "shape") return drawShapeLayer(ctx, W, H, layer, t);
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
        case "zoom_big": alpha *= clamp(inP * 3); sc = 2.4 - 1.4 * easeBack(inP); break;
        case "motion": alpha *= clamp(inP * 2); dx = -(1 - ie) * W * 0.45; break;
        case "rise": dy = (1 - easeBack(inP)) * lineH * 1.05; break;
        case "glitch_in": alpha *= inP < 1 ? (hash(Math.floor(tl * 24)) > 0.25 ? 1 : 0.2) : 1;
          dx = inP < 1 ? (hash(Math.floor(tl * 30) + 7) - 0.5) * px * 0.6 * (1 - inP) : 0; break;
        case "shake_in": alpha *= clamp(inP * 4); dx = Math.sin(tl * 70) * px * 0.22 * (1 - inP); dy = Math.cos(tl * 55) * px * 0.12 * (1 - inP); break;
        case "squash": alpha *= clamp(inP * 4); break;
        case "flip": alpha *= clamp(inP * 3); break;
        case "slide_down": alpha *= ie; dy = -(1 - ie) * px * 0.9; break;
        case "slide_right": alpha *= ie; dx = (1 - ie) * Math.min(W * 0.25, w + px); break;
        case "stretch": alpha *= clamp(inP * 2.5); ctx.filter = `blur(${((1 - ie) * px * 0.2).toFixed(1)}px)`; break;
        case "spiral": alpha *= clamp(inP * 2.5); sc = Math.max(0.01, easeBack(inP)); break;
        case "drop_bounce": alpha *= clamp(inP * 4); dy = -(1 - easeBounce(inP)) * (ly + lineH); break;
        case "split_open": case "swing_in": alpha *= clamp(inP * 3); break;
        case "wipe": case "highlight": case "typewriter": break;
      }
      if (loop === "shake") { dx += Math.sin(tl * 61) * px * 0.03 * lk; dy += Math.cos(tl * 47) * px * 0.03 * lk; }
      if (loop === "flicker" && lk > 0) { const fk = hash(Math.floor(tl * 14)); if (fk > 0.86) alpha *= 0.25; else if (fk > 0.78) alpha *= 0.6; }
      if (loop === "heartbeat") { const ph = tl % 1.2; sc *= 1 + lk * (0.09 * Math.exp(-Math.pow((ph - 0.1) / 0.06, 2)) + 0.06 * Math.exp(-Math.pow((ph - 0.32) / 0.06, 2))); }
      if (loop === "rainbow" && lk > 0) ctx.filter = `hue-rotate(${((tl * 120) % 360).toFixed(0)}deg) saturate(1.6)`;
      let glitchNow = L.anim === "glitch_in" && inP < 1 ? 1 - inP : 0;
      if (loop === "glitch" && lk > 0) { const ph = (tl % 1.7) / 1.7; if (ph > 0.88) { glitchNow = 0.8; dx += (hash(Math.floor(tl * 30)) - 0.5) * px * 0.35; } }
      if (q > 0 && OT !== "same") {                     // Effect ពេលចេញ
        if (!["wipe", "typewriter", "none"].includes(OT)) alpha *= 1 - q;
        const far = Math.min(W * 0.25, w + px);
        if (OT === "slide_down") dy += qi * px * 0.9; else if (OT === "slide_up") dy -= qi * px * 0.9;
        else if (OT === "slide_left") dx -= qi * far; else if (OT === "slide_right") dx += qi * far;
        else if (OT === "zoom") sc *= 1 - 0.7 * qi; else if (OT === "pop") sc *= 1 + 0.45 * q;
        else if (OT === "blur") ctx.filter = `blur(${(q * px * 0.35).toFixed(1)}px)`;
      } else if (OT === "same") alpha *= 1;
      ctx.globalAlpha = clamp(alpha);
      let sx = sc, sy = sc;
      if (L.anim === "squash" && inP < 1) { const eb = easeBack(inP); sx *= 1.7 - 0.7 * eb; sy *= 0.2 + 0.8 * eb; }
      if (L.anim === "flip" && inP < 1) sy *= Math.max(0.02, easeBack(inP));
      if (L.anim === "stretch" && inP < 1) { sx *= 2.6 - 1.6 * easeOut(inP); sy *= 0.6 + 0.4 * easeOut(inP); }
      let rotIn = 0;
      if (L.anim === "spiral" && inP < 1) rotIn = (1 - easeOut(inP)) * -360;
      if (loop === "swing") rotIn += Math.sin(tl * 3) * 6 * lk;
      if (L.anim === "split_open" && inP < 1) { const hw = (w / 2 + px) * easeOut(inP); ctx.beginPath(); ctx.rect(cx - hw, ly - lineH, hw * 2, lineH * 2); ctx.clip(); }
      if (L.anim === "swing_in" && inP < 1) { const a = (1 - easeBack(inP)) * -90; ctx.translate(lx, ly); ctx.rotate(a * Math.PI / 180); ctx.translate(-lx, -ly); }
      if (L.anim === "rise" && inP < 1) { ctx.beginPath(); ctx.rect(lx - px * 2, ly - lineH * 0.62, w + px * 4, lineH * 1.24); ctx.clip(); }
      ctx.translate(cx + dx, ly + dy); if (rotIn) ctx.rotate(rotIn * Math.PI / 180); ctx.scale(sx, sy); ctx.translate(-cx, -ly);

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
      const ga = clamp((L.glowAmt ?? 60) / 100);         // ✨ កម្រិត Glow 0–100
      const strokes = getStrokes(L);
      const cum = []; strokes.reduce((a, st, k) => (cum[k] = a + (st.width || 0.06)), 0);
      const setShadow = () => {
        ctx.shadowOffsetX = 0; ctx.shadowOffsetY = 0; ctx.shadowBlur = 0; ctx.shadowColor = "transparent";
        if (L.shadow && !L.glow) { const sa = clamp((L.shadowAmt ?? 50) / 100);
          ctx.shadowColor = hexA(L.shadowColor || "#000000", (0.2 + 0.75 * sa).toFixed(2)); ctx.shadowBlur = px * (0.06 + 0.32 * sa); ctx.shadowOffsetY = px * (0.015 + 0.09 * sa); }
        if (L.glow) { ctx.shadowColor = L.glow; ctx.shadowBlur = px * (0.12 + 0.9 * ga); ctx.shadowOffsetY = 0; }
      };
      /* គូរអក្សរ៖ "back" = ស្រមោល 3D + គែម, "front" = ពណ៌ + Glow (បំបែកដើម្បីគូរម្តងមួយតួបានស្អាត) */
      const paint = (str, x, y, phase, tint) => {
        if (phase !== "front") {
          setShadow();
          if (L.shadow3d && L.shadow3d.color && !tint) {
            const depth = px * (L.shadow3d.depth ?? 0.08), step = Math.max(1, px * 0.015);
            const outer = strokes.reduce((a, st) => a + (st.width || 0), 0);
            ctx.save(); ctx.shadowColor = "transparent"; ctx.fillStyle = L.shadow3d.color; ctx.strokeStyle = L.shadow3d.color;
            ctx.lineJoin = "round"; ctx.lineWidth = px * outer * 2;
            for (let d = depth; d > 0; d -= step) { if (outer) ctx.strokeText(str, x + d, y + d); ctx.fillText(str, x + d, y + d); }
            ctx.restore();
          }
          if (strokes.length) {                               // គែមច្រើនជាន់ (ខាងក្រៅ → ខាងក្នុង)
            ctx.lineJoin = "round"; ctx.miterLimit = 2;
            for (let k = strokes.length - 1; k >= 0; k--) {
              ctx.strokeStyle = tint || strokes[k].color; ctx.lineWidth = px * cum[k] * 2;
              ctx.strokeText(str, x, y); if (k === strokes.length - 1) ctx.shadowColor = "transparent";
            }
          }
          if (phase === "back") return;
        }
        if (!strokes.length || phase === "front") setShadow();
        if (strokes.length) ctx.shadowColor = "transparent";
        ctx.fillStyle = tint || fill; ctx.fillText(str, x, y);
        if (L.glow && !tint) {
          ctx.shadowColor = L.glow; ctx.shadowBlur = px * (0.05 + 0.3 * ga); ctx.fillText(str, x, y);
          if (ga > 0.5) { ctx.shadowBlur = px * (0.3 + 0.9 * ga); ctx.fillText(str, x, y); }      // ខ្លាំង → ភ្លឺបន្ថែម
          if (ga > 0.8) { ctx.shadowBlur = px * 1.4 * ga; ctx.fillText(str, x, y); ctx.fillText(str, x, y); }
        }
        ctx.shadowColor = "transparent";
      };
      const gsAll = graphemes(shown);
      if (LETTER_ANIMS.has(L.anim) && gsAll.length) {     // ✨ ចលនាម្តងមួយតួ (ដូច CapCut)
        const n = gsAll.length, off = [0];
        for (let k = 1; k <= n; k++) off.push(ctx.measureText(gsAll.slice(0, k).join("")).width);
        const each = Math.max(0.12, L.durIn * 0.55), gap = n > 1 ? (L.durIn - each) / (n - 1) : 0;
        const order = gsAll.map((_, k) => L.anim === "l_random" ? hash(k + i * 31) : k);
        const rank = order.map(v => order.filter(o => o < v).length);
        const st = gsAll.map((_, k) => {
          const lp = clamp((tl - i * L.stagger - rank[k] * gap) / each), le = easeOut(lp);
          const o = { a: 1, dx: 0, dy: 0, sc: 1, rot: 0, blur: 0 };
          switch (L.anim) {
            case "l_pop": case "l_random": o.a = clamp(lp * 4); o.sc = Math.max(0.001, easeBack(lp)); break;
            case "l_drop": o.a = clamp(lp * 4); o.dy = -(1 - easeBounce(lp)) * px * 1.4; break;
            case "l_up": o.a = le; o.dy = (1 - easeBack(lp)) * px * 0.8; break;
            case "l_blur": o.a = le; o.sc = 1.4 - 0.4 * le; o.blur = (1 - le) * px * 0.3; break;
            case "l_spin": o.a = clamp(lp * 3); o.rot = (1 - easeBack(lp)) * -110; o.sc = 0.3 + 0.7 * le; break;
            case "l_flip": o.a = clamp(lp * 3); o.sy = Math.max(0.02, easeBack(lp)); break;
            case "l_slide": o.a = le; o.dx = (1 - easeOut(lp)) * px * 1.6; break;
            case "l_zoom_out": o.a = clamp(lp * 2); o.sc = 3 - 2 * easeOut(lp); o.blur = (1 - le) * px * 0.15; break;
            case "l_wave_in": o.a = clamp(lp * 2.5); o.dy = Math.sin(lp * Math.PI * 2.5) * (1 - lp) * px * 0.7; break;
            case "l_swing": o.a = clamp(lp * 3); o.rot = Math.sin(lp * Math.PI * 3) * (1 - lp) * 55 + (1 - lp) * -40; o.pivot = -0.5; break;
            case "l_elastic": { const el = easeElastic(lp); o.a = clamp(lp * 4); o.sy = Math.max(0.02, el); o.sx = Math.max(0.5, 1 + (1 - el) * 0.6); break; }
            case "l_neon": { const on = lp >= 1 ? 1 : (hash(k * 7 + Math.floor(tl * 18)) < lp * 1.15 ? 1 : 0.08); o.a = lp > 0 ? on : 0; o.glow = lp < 1 ? 1 : 0; break; }
            case "l_glow_in": o.a = le; o.glow = 1 - le; o.sc = 1.15 - 0.15 * le; break;
            case "l_scatter": { const ang = hash(k * 13 + 3) * Math.PI * 2, dist = (1 - easeOut(lp)) * px * 3;
              o.a = clamp(lp * 2); o.dx = Math.cos(ang) * dist; o.dy = Math.sin(ang) * dist; o.rot = (1 - lp) * (hash(k) - 0.5) * 360; break; }
            case "l_fall": o.a = clamp(lp * 3); o.dy = -(1 - easeBounce(lp)) * px * 2.2; o.rot = (1 - easeOut(lp)) * (k % 2 ? 160 : -160); break;
          }
          if (loop === "wave") o.dy += Math.sin(tl * 5 - k * 0.6) * px * 0.08 * lk;
          if (loop === "jump") { const ph = (tl * 1.6 - k * 0.12) % 1.6; o.dy -= ph > 0 && ph < 0.4 ? Math.sin(ph / 0.4 * Math.PI) * px * 0.35 * lk : 0; }
          return o;
        });
        for (const phase of ["back", "front"]) gsAll.forEach((ch, k) => {
          const o = st[k]; if (o.a <= 0.001) return;
          const x = tx + off[k], mx = x + (off[k + 1] - off[k]) / 2;
          ctx.save(); ctx.globalAlpha *= o.a; if (o.blur > 0.3) ctx.filter = `blur(${o.blur.toFixed(1)}px)`;
          const py = ly + (o.pivot || 0) * px;               // จุดหมุน (យោល៖ ផ្នែកខាងលើតួអក្សរ)
          ctx.translate(mx + (o.dx || 0), py + o.dy); ctx.rotate(o.rot * Math.PI / 180);
          ctx.scale(o.sc * (o.sx || 1), o.sc * (o.sy || 1)); ctx.translate(-mx, -py);
          if (o.glow > 0.01 && phase === "front") { ctx.shadowColor = L.glow || "#ffffff"; ctx.shadowBlur = px * 0.9 * o.glow; ctx.fillStyle = "#ffffff";
            ctx.globalAlpha *= o.glow; ctx.fillText(ch, x, ly); ctx.globalAlpha /= o.glow || 1; }
          paint(ch, x, ly, phase); ctx.restore();
        });
      } else if ((loop === "wave" || loop === "jump") && gsAll.length > 1) {   // រលក / លោតម្តងមួយតួ
        const off = [0]; for (let k = 1; k <= gsAll.length; k++) off.push(ctx.measureText(gsAll.slice(0, k).join("")).width);
        const yk = k => { if (loop === "wave") return Math.sin(tl * 5 - k * 0.6) * px * 0.08 * lk;
          const ph = (tl * 1.6 - k * 0.12) % 1.6; return ph > 0 && ph < 0.4 ? -Math.sin(ph / 0.4 * Math.PI) * px * 0.35 * lk : 0; };
        for (const phase of ["back", "front"]) gsAll.forEach((ch, k) => paint(ch, tx + off[k], ly + yk(k), phase));
      } else {
        if (L.anim === "motion" && inP < 1) {             // ស្នាមរត់ (motion trail)
          const sp = (1 - ie) * W * 0.45;
          for (let k = 3; k >= 1; k--) { ctx.save(); ctx.globalAlpha *= 0.18 * (1 - inP); ctx.filter = `blur(${(px * 0.12 * k).toFixed(1)}px)`;
            paint(shown, tx - sp * 0.12 * k, ly, "all"); ctx.restore(); }
          ctx.filter = `blur(${((1 - ie) * px * 0.25).toFixed(1)}px)`;
        }
        if (glitchNow > 0) {                               // Glitch៖ ពណ៌ក្រហម/ខៀវ បំបែក
          const o = px * 0.2 * glitchNow;
          ctx.save(); ctx.globalAlpha *= 0.75; ctx.globalCompositeOperation = "lighter";
          paint(shown, tx - o, ly, "front", "#ff1744"); paint(shown, tx + o, ly + o * 0.3, "front", "#00e5ff"); ctx.restore();
        }
        paint(shown, tx, ly, "all");
      }
      if ((loop === "shine" && lk > 0) || L.shine) {      // ✨ ពន្លឺឆ្លុះកាត់អក្សរ
        const per = 2.4, ph = ((tl - L.durIn) % per) / per;
        if (ph >= 0 && ph < 0.35) {
          const tw = ctx.measureText(shown).width, bx = tx - px + (tw + px * 2) * (ph / 0.35);
          ctx.save(); ctx.beginPath(); ctx.rect(tx - px * 0.8, ly - px * 1.3, tw + px * 1.6, px * 2.6); ctx.clip();
          const gl = ctx.createLinearGradient(bx - px * 0.6, 0, bx + px * 0.6, 0);
          gl.addColorStop(0, "rgba(255,255,255,0)"); gl.addColorStop(0.5, "rgba(255,255,255,0.95)"); gl.addColorStop(1, "rgba(255,255,255,0)");
          shineText(ctx, shown, tx, ly, gl, px);
          ctx.restore();
        }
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

  /* ពន្លឺតែលើរាងអក្សរ (មិនប៉ះ video ខាងក្រោម) — គូរក្នុង canvas បណ្តោះអាសន្ន */
  let _sh = null;
  function shineText(ctx, str, x, y, grad, px) {
    const m = ctx.getTransform(), w = Math.ceil(ctx.measureText(str).width + px), h = Math.ceil(px * 1.6);
    if (!_sh) { _sh = document.createElement("canvas"); _sh.ctx = _sh.getContext("2d"); }
    if (_sh.width < w || _sh.height < h) { _sh.width = Math.max(w, _sh.width); _sh.height = Math.max(h, _sh.height); }
    const c = _sh.ctx; c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, _sh.width, _sh.height);
    c.font = ctx.font; c.textAlign = "left"; c.textBaseline = "middle"; c.fillStyle = "#fff";
    c.fillText(str, px * 0.5, h / 2);
    c.globalCompositeOperation = "source-in"; c.translate(px * 0.5 - x, h / 2 - y); c.fillStyle = grad; c.fillRect(x - px, y - h, w + px * 2, h * 2);
    c.globalCompositeOperation = "source-over"; c.setTransform(1, 0, 0, 1, 0, 0);
    ctx.save(); ctx.setTransform(m); ctx.filter = "none";
    ctx.shadowColor = "rgba(255,255,255,0.95)"; ctx.shadowBlur = px * 0.5 * Math.hypot(m.a, m.b);   // ពន្លឺរីកជុំវិញ (មើលឃើញលើអក្សរសដែរ)
    ctx.drawImage(_sh, 0, 0, w, h, x - px * 0.5, y - h / 2, w, h); ctx.drawImage(_sh, 0, 0, w, h, x - px * 0.5, y - h / 2, w, h); ctx.restore();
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

  return { DEFAULTS, ANIMS, LOOPS, KFP, SHAPE_ANIMS, getStrokes, drawLayer, drawAll, loadFont, isLoaded: f => loaded.has(f),
           OUTS, IMG_OUTS, atTime, ensureKF, kfAt, snapshot, drawBlurPreview, drawMaskOne, blurRect, preloadImages, getImg };
})();
