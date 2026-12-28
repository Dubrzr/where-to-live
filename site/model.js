// Même formule que scripts/model.py (un test vérifie l'égalité).
function categoryScores(country, criteria) {
  const out = {};
  for (const c of criteria) out[c.category] = (out[c.category] || 0) + c.share / 100 * country.scores[c.id];
  return out;
}

function scores(countries, scenarios, weights, criteria) {
  const useful = scenarios.filter(s => s.country_matters);
  const total = useful.reduce((t, s) => t + weights[s.id], 0);
  const out = {};
  for (const c of countries) {
    const cat = categoryScores(c, criteria);
    out[c.id] = total === 0 ? 0 : useful.reduce((t, s) => t + weights[s.id] / total *
      Object.entries(s.weights).reduce((a, [k, w]) => a + w * cat[k] / 5, 0), 0);
  }
  return out;
}

// Rang plausible (80 % des tirages) si chaque note est fausse d'un point au plus
// et chaque poids de scénario de 30 % au plus. Tirage à graine fixe.
function rankRanges(countries, scenarios, weights, criteria, draws = 200) {
  let seed = 42;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const useful = scenarios.filter(s => s.country_matters), n = countries.length;
  const notes = countries.map(c => criteria.map(k => c.scores[k.id]));
  const ranks = countries.map(() => new Uint16Array(draws)), value = new Float64Array(n), order = [...Array(n).keys()];
  for (let d = 0; d < draws; d++) {
    // Le score est linéaire : on calcule d'abord le poids effectif de chaque critère.
    const w = useful.map(s => weights[s.id] * (0.7 + 0.6 * rnd()));
    const effective = criteria.map(k => useful.reduce((t, s, i) => t + w[i] * s.weights[k.category] * k.share, 0));
    for (let i = 0; i < n; i++) {
      let t = 0;
      for (let j = 0; j < effective.length; j++) t += effective[j] * Math.min(5, Math.max(1, notes[i][j] - 1 + 2 * rnd()));
      value[i] = t;
    }
    order.sort((a, b) => value[b] - value[a]).forEach((i, r) => { ranks[i][d] = r + 1; });
  }
  return Object.fromEntries(countries.map((c, i) => {
    const r = ranks[i].sort();
    return [c.id, [r[Math.floor(draws * 0.1)], r[Math.floor(draws * 0.9) - 1]]];
  }));
}
if (typeof module !== "undefined") module.exports = { categoryScores, scores, rankRanges };
