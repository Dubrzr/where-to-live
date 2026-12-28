"""Bloque la publication si les données sont incohérentes."""
from model import load


def check():
    criteria = {c["id"] for c in load("criteria.json")}
    scenarios = load("scenarios.json")
    countries = load("countries.json")
    assert sum(s["prior"] for s in scenarios) == 100, "les poids de départ doivent totaliser 100"
    for s in scenarios:
        if s["country_matters"]:
            assert set(s["weights"]) == criteria, f"critères manquants : {s['id']}"
            assert sum(s["weights"].values()) == 100, f"poids différents de 100 : {s['id']}"
    assert len({c["id"] for c in countries}) == len(countries), "pays en double"
    for c in countries:
        assert set(c["scores"]) == criteria, f"critères manquants : {c['id']}"
        assert all(1 <= v <= 5 for v in c["scores"].values()), f"note hors 1 à 5 : {c['id']}"
    for item in load("news.json"):
        assert item["url"].startswith(("https://", "http://")), "lien invalide"


if __name__ == "__main__":
    check()
    print("Données valides")
