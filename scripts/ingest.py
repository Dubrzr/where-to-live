"""Ajoute une veille au site : python scripts/ingest.py veille.json

Le fichier est une liste d'articles (format décrit dans VEILLE.md).
Toute entrée mal formée arrête l'import, sans rien écrire.
"""
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone

from model import load, recompute, save

KEEP_DAYS = 180
MAX_WORDS = 14
FIELDS = {"source", "title", "url", "published", "summary", "signals", "probabilities", "criterion_idea"}
PROBABILITY = {"scenario", "percent", "event", "horizon", "author", "quote"}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def check_item(item, scenario_ids, today):
    name = item.get("title", "sans titre")
    need(set(item) == FIELDS, f"champs incorrects : {name}")
    need(item["url"].startswith("https://"), f"lien non sécurisé : {name}")
    need(date.fromisoformat(item["published"]) <= today, f"date future : {name}")
    for s in item["signals"]:
        need(set(s) == {"scenario", "direction", "quote"} and s["direction"] in (-1, 1), f"signal incorrect : {name}")
    for p in item["probabilities"]:
        need(set(p) == PROBABILITY and 0 <= p["percent"] <= 100, f"probabilité incorrecte : {name}")
        numbers = [float(n.replace(",", ".")) for n in re.findall(r"\d+(?:[.,]\d+)?", p["quote"])]
        need(p["percent"] in numbers, f"chiffre absent de la citation : {name}")
    for entry in item["signals"] + item["probabilities"]:
        need(entry["scenario"] in scenario_ids, f"scénario inconnu : {name}")
        need(1 <= len(entry["quote"].split()) <= MAX_WORDS, f"citation trop longue ou vide : {name}")
    seen = [s["scenario"] for s in item["signals"]]
    need(len(seen) == len(set(seen)), f"scénario en double : {name}")


def merge(items, news, scenario_ids, today):
    for item in items:
        check_item(item, scenario_ids, today)
    known, added = {n["url"] for n in news}, []
    for item in items:
        if item["url"] not in known:
            known.add(item["url"])
            added.append({"analyzed": today.isoformat(), **item})
    limit = (today - timedelta(days=KEEP_DAYS)).isoformat()
    return added, [n for n in added + news if n["analyzed"] >= limit]


if __name__ == "__main__":
    now = datetime.now(timezone.utc).date()
    with open(sys.argv[1], encoding="utf-8") as file:
        entries = json.load(file)
    new, everything = merge(entries, load("news.json"), {s["id"] for s in load("scenarios.json")}, now)
    save("news.json", everything)
    recompute(now.isoformat())
    print(f"{len(new)} articles ajoutés, {len(entries) - len(new)} déjà connus")
