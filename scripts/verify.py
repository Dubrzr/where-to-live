"""Contrôle sur GitHub que chaque citation figure bien dans la page d'origine.

ok : toutes les citations sont retrouvées. absent : au moins une manque, l'article ne
compte plus. inaccessible : la page refuse les robots, l'article compte mais c'est affiché.
"""
import html
import re
import urllib.request

from model import load, recompute, save


def norm(text):
    text = html.unescape(re.sub(r"(?is)<(script|style)\b.*?</\1>|<[^>]+>", " ", text))
    return " ".join(re.findall(r"\w+|%", text.lower()))


def status(page, quotes):
    text = f" {norm(page)} "
    return "ok" if all(f" {norm(q)} " in text for q in quotes) else "absent"


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; where-to-live/1.0)"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read(5_000_000).decode("utf-8", "replace")


def main():
    news, days = load("news.json"), set()
    for item in news:
        if "check" in item:
            continue
        quotes = [e["quote"] for e in item["signals"] + item["probabilities"]]
        try:
            item["check"] = status(fetch(item["url"]), quotes)
        except (OSError, ValueError) as error:
            item["check"] = "inaccessible"
            print(f"{item['url']} : {error}")
        days.add(item["analyzed"])
        print(f"{item['check']} : {item['title']}")
    save("news.json", news)
    for day in sorted(days):
        recompute(day)


if __name__ == "__main__":
    main()
