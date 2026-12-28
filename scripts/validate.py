"""Bloque la publication si les données sont incohérentes."""
from model import load

MAX_CRITERIA = 3   # par catégorie : la grille ne peut pas gonfler sans fin


def check():
    grid, categories = load("criteria.json"), {c["id"] for c in load("categories.json")}
    criteria = {c["id"] for c in grid}
    for category in categories:
        shares = [c["share"] for c in grid if c["category"] == category]
        assert 1 <= len(shares) <= MAX_CRITERIA, f"1 à {MAX_CRITERIA} critères par catégorie : {category}"
        assert sum(shares) == 100, f"parts différentes de 100 : {category}"
    assert {c["category"] for c in grid} == categories, "catégorie inconnue"
    scenarios = load("scenarios.json")
    countries, shapes = load("countries.json"), load("map.json")
    assert sum(s["prior"] for s in scenarios) == 100, "les poids de départ doivent totaliser 100"
    for s in scenarios:
        if s["country_matters"]:
            assert set(s["weights"]) == categories, f"catégories manquantes : {s['id']}"
            assert sum(s["weights"].values()) == 100, f"poids différents de 100 : {s['id']}"
    assert len({c["id"] for c in countries}) == len(countries), "pays en double"
    for c in countries:
        assert set(c["scores"]) == criteria, f"critères manquants : {c['id']}"
        assert all(1 <= v <= 5 for v in c["scores"].values()), f"note hors 1 à 5 : {c['id']}"
        assert set(c["missing"]) <= criteria and c["id"] in shapes, f"pays incomplet : {c['id']}"
        assert set(c["measures"]) == criteria, f"note sans mesure : {c['id']}"
    assert sum(c["ranked"] for c in countries) > 150, "trop peu de pays classés"
    for c in grid:
        assert c["rule"] and c["limit"] and c["source"].startswith("https://"), f"règle ou source absente : {c['id']}"
    for item in load("news.json"):
        assert item["url"].startswith(("https://", "http://")), "lien invalide"


if __name__ == "__main__":
    check()
    print("Données valides")
