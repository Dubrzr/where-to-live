"""Calcul du classement. Aucune IA ici : mêmes données, même résultat."""
import json
import math
from datetime import date
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "site" / "data"
HALF_LIFE_DAYS = 30   # un signal perd la moitié de son poids en 30 jours
MAX_SHIFT = 0.35      # borne : la veille multiplie un poids par e^-0,35 à e^0,35
TOP = 20              # pays gardés dans l'historique
SATURATION = 15       # nombre de jours de signal maximal avant de plafonner


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def save(name, value):
    text = json.dumps(value, ensure_ascii=False, indent=1) + "\n"
    (DATA / name).write_text(text, encoding="utf-8")


def scenario_weights(scenarios, news, today):
    """Poids de départ, ajustés par la moyenne quotidienne des signaux.

    On moyenne par source puis par jour : dix articles sur le même sujet
    ne comptent pas dix fois. Un signal dont la citation est introuvable est ignoré.
    """
    raw = {}
    for scenario in scenarios:
        days = {}
        for item in news:
            if item.get("check") == "absent":
                continue
            for signal in item["signals"]:
                if signal["scenario"] == scenario["id"]:
                    by_source = days.setdefault(item["analyzed"], {})
                    by_source.setdefault(item["source"], []).append(signal["direction"])
        net = 0.0
        for day, sources in days.items():
            age = (today - date.fromisoformat(day)).days
            if age < 0:
                continue
            means = [sum(v) / len(v) for v in sources.values()]
            net += sum(means) / len(means) * 0.5 ** (age / HALF_LIFE_DAYS)
        raw[scenario["id"]] = scenario["prior"] * math.exp(MAX_SHIFT * math.tanh(net / SATURATION))
    total = sum(raw.values())
    return {key: 100 * value / total for key, value in raw.items()}


def category_scores(country, criteria):
    """Note de 1 à 5 par catégorie : moyenne pondérée de ses critères."""
    result = {}
    for c in criteria:
        result[c["category"]] = result.get(c["category"], 0) + c["share"] / 100 * country["scores"][c["id"]]
    return result


def country_scores(countries, scenarios, weights, criteria):
    """Score sur 100, sur les seuls scénarios où le pays change quelque chose."""
    useful = [s for s in scenarios if s["country_matters"]]
    total = sum(weights[s["id"]] for s in useful)
    result = {}
    for country in countries:
        score, categories = 0.0, category_scores(country, criteria)
        for s in useful:
            fit = sum(w * categories[c] / 5 for c, w in s["weights"].items())
            score += weights[s["id"]] / total * fit
        result[country["id"]] = round(score, 2)
    return result


def recompute(day):
    """Recalcule l'entrée d'historique d'un jour à partir des données présentes."""
    scenarios = load("scenarios.json")
    weights = scenario_weights(scenarios, load("news.json"), date.fromisoformat(day))
    history = [h for h in load("history.json") if h["date"] != day]
    ranked = [c for c in load("countries.json") if c["ranked"]]
    scores = country_scores(ranked, scenarios, weights, load("criteria.json"))
    history.append({"date": day, "weights": {k: round(v, 2) for k, v in weights.items()},
                    "scores": dict(sorted(scores.items(), key=lambda x: -x[1])[:TOP])})
    save("history.json", sorted(history, key=lambda h: h["date"]))
