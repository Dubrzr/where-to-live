// Carte du monde : couleur selon la note, zoom par région, molette, pincement ou boutons.
const WorldMap = (() => {
  const NS = "http://www.w3.org/2000/svg";
  // Une seule teinte, du clair au foncé : plus c'est foncé, plus la note est haute.
  const STEPS = [[70, "#1f6b55", "70 et plus"], [60, "#4b9a72", "60 à 70"], [50, "#86bf87", "50 à 60"], [40, "#bcdba6", "40 à 50"], [0, "#e6f0cf", "moins de 40"]];
  const NONE = "#d9d5cc";
  const REGIONS = { Monde: [118, 2, 880, 425], Europe: [428, 12, 150, 118], Afrique: [410, 135, 215, 235], Asie: [570, 60, 330, 235], Amériques: [70, 20, 370, 430], Océanie: [770, 215, 230, 185] };
  const colour = v => v == null ? NONE : STEPS.find(s => v >= s[0])[1];
  const make = (tag, attrs) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); return e; };

  return function (box, shapes, names, onPick) {
    const svg = box.querySelector("svg"), tip = box.querySelector(".tip");
    const land = make("g", {}), dots = make("g", {}), pins = make("g", {}), ring = make("path", { class: "ring" });
    svg.append(land, ring, dots, pins);
    const paths = {}, circles = {};
    for (const [id, s] of Object.entries(shapes)) {
      if (s.d) land.append(paths[id] = make("path", { d: s.d, "data-id": id }));
      if (s.small) dots.append(circles[id] = make("circle", { cx: s.x, cy: s.y, "data-id": id }));
    }
    let view = [...REGIONS.Monde], values = {}, top = [], picked = null, frame = 0;
    const size = () => [svg.clientWidth || 1, svg.clientHeight || 1];

    // Ajuste un cadre aux proportions de la carte, sans sortir du monde.
    function fit([x, y, w, h]) {
      const [W, H] = size(), ratio = W / H;
      if (w / h < ratio) { const n = h * ratio; x -= (n - w) / 2; w = n; } else { const n = w / ratio; y -= (n - h) / 2; h = n; }
      const max = Math.max(1000, 470 * ratio);
      if (w > max) { x += (w - max) / 2; y += (h - max / ratio) / 2; w = max; h = max / ratio; }
      x = w >= 1000 ? (1000 - w) / 2 : Math.min(1000 - w, Math.max(0, x));
      y = h >= 470 ? (470 - h) / 2 : Math.min(470 - h, Math.max(0, y));
      return [x, y, w, h];
    }
    function show() {
      svg.setAttribute("viewBox", view.join(" "));
      const unit = view[2] / size()[0];
      for (const id in circles) { circles[id].setAttribute("r", (picked === id ? 5.5 : 3.4) * unit); circles[id].setAttribute("stroke-width", unit); }
      pins.replaceChildren(...top.map((id, i) => {
        const g = make("g", { transform: `translate(${shapes[id].x} ${shapes[id].y}) scale(${unit})` }), t = make("text", { y: 4.5, "text-anchor": "middle" });
        t.textContent = i + 1;
        g.append(make("circle", { r: 10 }), t);
        return g;
      }));
      svg.style.touchAction = view[2] < 990 && view[2] < fit(REGIONS.Monde)[2] * .98 ? "none" : "pan-y";
    }
    function go(target, quick) {
      cancelAnimationFrame(frame);
      target = fit(target);
      if (quick || matchMedia("(prefers-reduced-motion:reduce)").matches) { view = target; return show(); }
      const from = view, start = performance.now();
      const step = now => {
        const t = Math.min(1, (now - start) / 600), e = 1 - (1 - t) ** 3;
        view = from.map((v, i) => v + (target[i] - v) * e);
        show();
        if (t < 1) frame = requestAnimationFrame(step);
      };
      frame = requestAnimationFrame(step);
    }
    function zoom(factor, px, py, quick = true) {
      const [W, H] = size(), w = Math.max(28, view[2] * factor), k = w / view[2];
      go([view[0] + px / W * view[2] * (1 - k), view[1] + py / H * view[3] * (1 - k), w, view[3] * k], quick);
    }

    // Le plus proche petit pays à portée de doigt, sinon le pays sous le doigt.
    function under(event, reach) {
      const r = svg.getBoundingClientRect(), unit = view[2] / r.width, x = view[0] + (event.clientX - r.left) * unit, y = view[1] + (event.clientY - r.top) * unit;
      let best = null, distance = reach * unit;
      for (const id in circles) { const d = Math.hypot(shapes[id].x - x, shapes[id].y - y); if (d < distance) { distance = d; best = id; } }
      const hit = document.elementsFromPoint(event.clientX, event.clientY).find(e => e.dataset && e.dataset.id);
      return best || (hit ? hit.dataset.id : null);
    }
    const label = id => names[id] + (values[id] == null ? ", données insuffisantes" : ` : ${Math.round(values[id])}`);
    const fingers = new Map();
    let moved = 0, gap = 0;
    svg.addEventListener("pointerdown", e => { fingers.set(e.pointerId, [e.clientX, e.clientY]); if (fingers.size === 1) moved = 0; gap = 0; cancelAnimationFrame(frame); });
    svg.addEventListener("pointermove", e => {
      if (!fingers.has(e.pointerId)) {
        if (e.pointerType !== "mouse") return;
        const id = under(e, 7), r = box.getBoundingClientRect();
        tip.hidden = !id; svg.style.cursor = id ? "pointer" : "grab";
        if (id) { tip.textContent = label(id); tip.style.left = Math.min(r.width - 90, Math.max(90, e.clientX - r.left)) + "px"; tip.style.top = e.clientY - r.top - 14 + "px"; }
        return;
      }
      const [x0, y0] = fingers.get(e.pointerId);
      fingers.set(e.pointerId, [e.clientX, e.clientY]);
      tip.hidden = true;
      const [W, H] = size(), r = svg.getBoundingClientRect();
      moved += Math.hypot(e.clientX - x0, e.clientY - y0);
      if (fingers.size === 1) {
        if (moved > 4 && !svg.hasPointerCapture(e.pointerId)) svg.setPointerCapture(e.pointerId);
        if (moved > 4) go([view[0] - (e.clientX - x0) / W * view[2], view[1] - (e.clientY - y0) / H * view[3], view[2], view[3]], true);
      } else {
        const [a, b] = [...fingers.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]);
        if (gap) zoom(gap / d, (a[0] + b[0]) / 2 - r.left, (a[1] + b[1]) / 2 - r.top);
        gap = d; moved = 99;
      }
    });
    const release = e => {
      const tap = fingers.has(e.pointerId) && e.type === "pointerup" && moved <= 6;
      fingers.delete(e.pointerId); gap = 0;
      if (tap) { const id = under(e, 13); if (id) onPick(id); }
    };
    for (const type of ["pointerup", "pointercancel"]) svg.addEventListener(type, release);
    svg.addEventListener("pointerleave", () => { tip.hidden = true; });
    svg.addEventListener("touchstart", e => { if (e.touches.length > 1) e.preventDefault(); }, { passive: false });
    svg.addEventListener("wheel", e => {
      if (!e.ctrlKey && !e.metaKey) return;   // la molette seule fait défiler la page
      e.preventDefault();
      const r = svg.getBoundingClientRect();
      zoom(e.deltaY > 0 ? 1.18 : .85, e.clientX - r.left, e.clientY - r.top);
    }, { passive: false });
    let width = 0;
    new ResizeObserver(() => { if (svg.clientWidth !== width) { width = svg.clientWidth; go(view, true); } }).observe(svg);
    go(REGIONS.Monde, true);

    return {
      regions: Object.keys(REGIONS),
      legend: [...STEPS].reverse().map(s => [s[1], s[2]]).concat([[NONE, "non classé"]]),
      region: name => go(REGIONS[name]),
      zoom: factor => zoom(factor, size()[0] / 2, size()[1] / 2, false),
      paint(next, best) {
        values = next; top = best;
        for (const id in shapes) for (const e of [paths[id], circles[id]]) if (e) e.style.fill = colour(next[id]);
        show();
      },
      pick(id, move) {
        picked = id;
        ring.setAttribute("d", id && shapes[id].d ? shapes[id].d : "M0 0");
        if (id && move) { const s = shapes[id], w = Math.min(view[2], 260); go([s.x - w / 2, s.y - w * .28, w, w * .56]); } else show();
      }
    };
  };
})();
