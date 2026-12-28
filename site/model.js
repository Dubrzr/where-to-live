// Même formule que scripts/model.py (un test vérifie l'égalité).
function scores(countries, scenarios, weights) {
  const useful = scenarios.filter(s => s.country_matters);
  const total = useful.reduce((t, s) => t + weights[s.id], 0);
  const out = {};
  for (const c of countries) {
    out[c.id] = total === 0 ? 0 : useful.reduce((t, s) => t + weights[s.id] / total *
      Object.entries(s.weights).reduce((a, [k, w]) => a + w * c.scores[k] / 5, 0), 0);
  }
  return out;
}

// Rang plausible (80 % des tirages) si chaque note est fausse d'un point au plus
// et chaque poids de scénario de 30 % au plus. Tirage à graine fixe.
function rankRanges(countries, scenarios, weights, draws = 400) {
  let seed = 42;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const ranks = Object.fromEntries(countries.map(c => [c.id, []]));
  for (let i = 0; i < draws; i++) {
    const w = Object.fromEntries(Object.entries(weights).map(([k, v]) => [k, v * (0.7 + 0.6 * rnd())]));
    const cs = countries.map(c => ({ id: c.id, scores: Object.fromEntries(Object.entries(c.scores)
      .map(([k, v]) => [k, Math.min(5, Math.max(1, v - 1 + 2 * rnd()))])) }));
    const s = scores(cs, scenarios, w);
    Object.keys(ranks).sort((a, b) => s[b] - s[a]).forEach((id, r) => ranks[id].push(r + 1));
  }
  for (const id in ranks) {
    const r = ranks[id].sort((a, b) => a - b);
    ranks[id] = [r[Math.floor(draws * 0.1)], r[Math.floor(draws * 0.9) - 1]];
  }
  return ranks;
}
if (typeof module !== "undefined") module.exports = { scores, rankRanges };
