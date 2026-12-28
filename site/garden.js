// Le jardin : quatre collines dont la hauteur est la note de chaque catégorie.
// Verger (subsistance), pins (retrait), village (société), moulin (technique).
const Garden = (() => {
  const curve = t => Math.abs(t) >= 1 ? 0 : (0.5 + 0.5 * Math.cos(Math.PI * t)) ** 1.15;
  const f = n => n.toFixed(1);
  const fill = (v, o = 1) => `style="fill:var(--${v})${o < 1 ? `;opacity:${o}` : ""}"`;

  function hillPath(cx, half, base, height) {
    let d = `M${f(cx - half)} ${base}`;
    for (let i = -20; i <= 20; i++) d += `L${f(cx + half * i / 20)} ${f(base - height * curve(i / 20))}`;
    return d + "Z";
  }

  // Chaque plante est dessinée autour de (0,0), son pied sur le sol.
  const fruitTree = s => `<g transform="scale(${s})"><rect x="-1.6" y="-13" width="3.2" height="14" rx="1.4" ${fill("wood")}/>
    <circle cx="-7" cy="-18" r="8" ${fill("leaf2")}/><circle cx="7" cy="-18" r="8" ${fill("leaf2")}/><circle cy="-25" r="10" ${fill("leaf")}/>
    <circle cx="-6" cy="-19" r="1.9" ${fill("fruit")}/><circle cx="4" cy="-25" r="1.9" ${fill("fruit")}/><circle cx="8" cy="-16" r="1.9" ${fill("fruit")}/></g>`;
  const pine = s => `<g transform="scale(${s})"><rect x="-1.3" y="-6" width="2.6" height="7" ${fill("wood")}/><path d="M0-40C5-28 9-14 8-5Q0-2-8-5C-9-14-5-28 0-40Z" ${fill("pine")}/></g>`;
  const house = (s, w) => `<g transform="scale(${s})"><rect x="${-w}" y="-13" width="${2 * w}" height="14" ${fill("wall")}/><path d="M${-w - 3}-12L0-23L${w + 3}-12Z" ${fill("roof")}/>
    <rect x="-2.6" y="-9" width="5.2" height="5.6" rx="2.4" ${fill("window")}/></g>`;
  const mill = s => `<g transform="scale(${s})"><path d="M-6 1L-3.6-24H3.6L6 1Z" ${fill("wall")}/><path d="M-4.6-23Q0-32 4.6-23Z" ${fill("roof")}/><rect x="-1.7" y="-7" width="3.4" height="8" rx="1.6" ${fill("wood")}/>
    <g transform="translate(0 -24)"><g class="sails">${[0, 90, 180, 270].map(a => `<path transform="rotate(${a})" d="M-.8 0L-.8-19L4.4-17V-4L.8 0Z" ${fill("sail")}/>`).join("")}</g></g></g>`;
  const cloud = (x, y, s, c) => `<g class="${c}"><g transform="translate(${f(x)} ${f(y)}) scale(${s})" ${fill("cloud", .8)}><ellipse rx="46" ry="11"/><ellipse cx="-14" cy="-8" rx="19" ry="13"/><ellipse cx="13" cy="-11" rx="23" ry="16"/></g></g>`;
  const bird = (x, y, s) => `<path d="M${f(x)} ${f(y)}q${4 * s} ${-5 * s} ${8 * s} 0q${4 * s} ${-5 * s} ${8 * s} 0" style="fill:none;stroke:var(--bird);stroke-width:1.5;stroke-linecap:round"/>`;

  const plants = [
    [[-.5, fruitTree(.72)], [-.2, fruitTree(.95)], [.12, fruitTree(1.05)], [.42, fruitTree(.75)]],
    [[-.46, pine(.62)], [-.26, pine(.85)], [-.05, pine(1.08)], [.13, pine(.9)], [.36, pine(.66)]],
    [[-.4, fruitTree(.55)], [-.2, house(.92, 9)], [.06, house(1.12, 11)], [.31, house(.85, 8)]],
    [[-.42, pine(.5)], [-.04, mill(1.2)], [.32, fruitTree(.62)], [.5, fruitTree(.5)]]];

  function flowers(w, h, n) {
    // Suite fixe : le parterre est le même à chaque visite.
    let seed = 7, out = "";
    const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    for (let i = 0; i < n; i++) {
      const x = w * (i + rnd()) / n, tall = 12 + rnd() * (h * .42), lean = (rnd() - .5) * 10, kind = Math.floor(rnd() * 5), foot = rnd() * 9;
      out += `<path d="M${f(x)} ${f(h - foot)}q${f(lean / 3)} ${f((foot - tall) / 2)} ${f(lean)} ${f(foot - tall)}" style="fill:none;stroke:var(--stem);stroke-width:1.8;stroke-linecap:round"/>`;
      const X = x + lean, Y = h - tall, c = ["petal1", "petal2", "petal3"][kind];
      if (c) out += [0, 72, 144, 216, 288].map(a => `<ellipse transform="translate(${f(X)} ${f(Y)}) rotate(${a}) translate(0 -3.4)" rx="2.3" ry="3.6" ${fill(c)}/>`).join("") + `<circle cx="${f(X)}" cy="${f(Y)}" r="1.9" ${fill("heart")}/>`;
      else out += `<ellipse transform="translate(${f(X)} ${f(Y)}) rotate(${f(lean * 5)})" rx="2.4" ry="7" ${fill("leaf")}/>`;
    }
    return out;
  }

  function draw(svg, categories) {
    const w = svg.clientWidth, h = svg.clientHeight, shore = Math.round(h * .74), max = shore * .62, step = w / 4, half = step * 1.12;
    const size = Math.min(1.55, Math.max(.78, w / 760));
    svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
    const hill = (c, i, mirror) => `<g class="rise" data-cat="${c.id}" data-max="${mirror ? -max * .62 : max}"><path class="hill" d="${hillPath(step * (i + .5), half, 0, max)}" fill="url(#g-${c.id})"/></g>`;
    svg.innerHTML = `<defs>${categories.map(c => `<linearGradient id="g-${c.id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" style="stop-color:var(--${c.id})"/><stop offset="1" style="stop-color:var(--meadow)"/></linearGradient>`).join("")}
      <radialGradient id="glow"><stop offset="0" style="stop-color:var(--sun);stop-opacity:.95"/><stop offset=".22" style="stop-color:var(--sun);stop-opacity:.5"/><stop offset="1" style="stop-color:var(--sun);stop-opacity:0"/></radialGradient>
      <linearGradient id="lake" x1="0" y1="0" x2="0" y2="1"><stop offset="0" style="stop-color:var(--water1)"/><stop offset="1" style="stop-color:var(--water2)"/></linearGradient></defs>
      <circle cx="${w * .5}" cy="${shore * .5}" r="${Math.max(w * .3, 190)}" fill="url(#glow)"/><circle cx="${w * .5}" cy="${shore * .42}" r="${22 * size}" ${fill("sun")}/>
      ${cloud(w * .14, shore * .2, .7 * size, "drift")}${cloud(w * .85, shore * .12, .85 * size, "drift slow")}
      ${bird(w * .3, shore * .22, size)}${bird(w * .34, shore * .28, size * .7)}${bird(w * .69, shore * .3, size * .8)}
      <path d="M0 ${shore}V${shore * .66}Q${w * .2} ${shore * .5} ${w * .42} ${shore * .68}T${w} ${shore * .58}V${shore}Z" ${fill("far", .75)}/>
      <g transform="translate(0 ${shore})">${categories.map((c, i) => hill(c, i, false)).join("")}
      ${categories.map((c, i) => plants[i].map(([t, art]) => `<g transform="translate(${f(step * (i + .5) + half * t)} 1)"><g class="stand" data-cat="${c.id}" data-y="${f(max * curve(t))}"><g transform="scale(${f(size)})">${art}</g></g></g>`).join("")).join("")}</g>
      <rect y="${shore}" width="${w}" height="${h - shore}" fill="url(#lake)"/>
      <g transform="translate(0 ${shore})" opacity=".34">${categories.map((c, i) => hill(c, i, true)).join("")}</g>
      ${[.16, .34, .55].map((y, i) => `<path class="ripple" d="M${w * (.12 + i * .2)} ${shore + (h - shore) * y}h${w * (.2 + i * .06)}" style="stroke:var(--cloud);stroke-width:1.6;stroke-linecap:round;opacity:.55"/>`).join("")}
      <path d="M0 ${h}V${h * .93}Q${w * .25} ${h * .86} ${w * .5} ${h * .94}T${w} ${h * .9}V${h}Z" ${fill("meadow")}/>
      ${`<g transform="translate(0 ${h * .8})">${flowers(w, h * .2, Math.round(w / 17))}</g>`}`;
  }

  // Fait monter les collines et ce qui pousse dessus. notes : {catégorie: note sur 5}
  function rise(svg, notes) {
    svg.querySelectorAll(".rise").forEach(g => { const mirrored = +g.dataset.max < 0; g.style.transform = `scaleY(${(mirrored ? -.62 : 1) * notes[g.dataset.cat] / 5})`; });
    svg.querySelectorAll(".stand").forEach(g => { g.style.transform = `translateY(${-g.dataset.y * notes[g.dataset.cat] / 5}px)`; });
  }

  function meadow(svg) {
    const w = svg.clientWidth, h = svg.clientHeight;
    svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
    svg.innerHTML = `<path d="M0 ${h}V${h * .62}Q${w * .25} ${h * .4} ${w * .5} ${h * .6}T${w} ${h * .5}V${h}Z" ${fill("meadow")}/>${flowers(w, h, Math.round(w / 13))}`;
  }

  const mini = (categories, notes) => `<svg class="mini" viewBox="0 0 150 50" preserveAspectRatio="none" aria-hidden="true">` +
    categories.map((c, i) => `<path d="${hillPath(24 + i * 34, 33, 50, 46 * notes[c.id] / 5)}" ${fill(c.id, .9)}/>`).join("") + "</svg>";

  return { draw, rise, meadow, mini };
})();
