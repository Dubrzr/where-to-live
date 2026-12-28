import json
import subprocess
import sys
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import model, update, validate  # noqa: E402

TODAY = date(2026, 12, 28)


def item(direction, source="A", day="2026-12-28", scenario="bio"):
    return {"source": source, "analyzed": day, "signals": [{"scenario": scenario, "direction": direction}]}


class Tests(unittest.TestCase):
    def setUp(self):
        self.scenarios = model.load("scenarios.json")

    def weights(self, news):
        return model.scenario_weights(self.scenarios, news, TODAY)

    def test_data(self):
        validate.check()

    def test_no_news_keeps_priors(self):
        for s in self.scenarios:
            self.assertAlmostEqual(self.weights([])[s["id"]], s["prior"])

    def test_volume_does_not_count(self):
        self.assertAlmostEqual(self.weights([item(1)])["bio"], self.weights([item(1)] * 50)["bio"])

    def test_one_day_moves_little(self):
        self.assertLess(abs(self.weights([item(1)])["bio"] - 10), 0.5)

    def test_bounded(self):
        news = [item(1, day=date.fromordinal(TODAY.toordinal() - i).isoformat()) for i in range(180)]
        self.assertLess(self.weights(news)["bio"], 14.2)

    def test_invented_quotes_rejected(self):
        article = {"title": "T", "text": "Experts give a 10% chance of doom by 2050.", "source": "A",
                   "url": "https://x.org", "published": "2026-12-28"}
        prob = {"scenario": "hostile", "event": "e", "horizon": "2050", "author": "x"}
        result = {"index": 0, "summary": "s", "criterion_idea": "",
                  "signals": [{"scenario": "bio", "direction": 1, "quote": "never written"}],
                  "probabilities": [{**prob, "percent": 10, "quote": "a 10% chance of doom"},
                                    {**prob, "percent": 1, "quote": "a 10% chance of doom"}]}
        out = update.to_records([result, {**result, "index": 9}], [article], TODAY)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["signals"], [])
        self.assertEqual([p["percent"] for p in out[0]["probabilities"]], [10])

    def test_feed(self):
        def node(title, link, day):
            return f"<item><title>{title}</title><link>{link}</link><pubDate>{day} 10:00:00 GMT</pubDate></item>"
        raw = ("<rss><channel>" + node("AI risk", "https://a.org", "Sun, 27 Dec 2026")
               + node("AI old", "https://b.org", "Tue, 01 Dec 2026")
               + node("AI bad", "javascript:x", "Sun, 27 Dec 2026")
               + node("Insects", "https://c.org", "Sun, 27 Dec 2026") + "</channel></rss>")
        got = update.parse_feed(raw, "A", datetime(2026, 12, 28, tzinfo=timezone.utc))
        self.assertEqual([a["url"] for a in got], ["https://a.org"])

    def test_browser_matches_python(self):
        countries, weights = model.load("countries.json"), self.weights([])
        code = ("const m=require('./site/model.js');const [c,s,w]=JSON.parse(process.argv[1]);"
                "console.log(JSON.stringify(m.scores(c,s,w)))")
        out = subprocess.run(["node", "-e", code, json.dumps([countries, self.scenarios, weights])],
                             cwd=ROOT, capture_output=True, text=True, check=True).stdout
        for key, value in model.country_scores(countries, self.scenarios, weights).items():
            self.assertAlmostEqual(json.loads(out)[key], value, places=1)


if __name__ == "__main__":
    unittest.main()
