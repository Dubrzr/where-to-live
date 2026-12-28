import json
import subprocess
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import indicators, ingest, model, validate, verify  # noqa: E402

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

    def test_missing_quote_does_not_count(self):
        self.assertEqual(self.weights([{**item(1), "check": "absent"}]), self.weights([]))
        self.assertNotEqual(self.weights([{**item(1), "check": "inaccessible"}]), self.weights([]))

    def test_quote_check(self):
        page = "<title>T</title><script>secret</script><p>A <b>10%</b> chance, it\u2019s said &amp; done.</p>"
        self.assertEqual(verify.status(page, ["10% chance, it's said"]), "ok")
        self.assertEqual(verify.status(page, ["a 1% chance"]), "absent")
        self.assertEqual(verify.status(page, ["secret"]), "absent")

    def test_ingest(self):
        prob = {"scenario": "bio", "percent": 3.0, "event": "e", "horizon": "h", "author": "a", "quote": "was 3.0% for"}
        good = {"source": "A", "title": "T", "url": "https://a.org", "published": "2026-12-28", "summary": "s",
                "signals": [{"scenario": "bio", "direction": 1, "quote": "q"}], "probabilities": [prob],
                "criterion_idea": ""}
        ids = {s["id"] for s in self.scenarios}
        added, news = ingest.merge([good, good], [], ids, TODAY)
        self.assertEqual((len(added), len(news)), (1, 1))
        bad = [{"url": "javascript:x"}, {"published": "2027-01-01"},
               {"probabilities": [{**prob, "percent": 30}]},
               {"signals": [{"scenario": "zzz", "direction": 1, "quote": "q"}]},
               {"signals": [{"scenario": "bio", "direction": 1, "quote": "mot " * 15}]}]
        for change in bad:
            with self.assertRaises(ValueError):
                ingest.merge([{**good, **change}], [], ids, TODAY)

    def test_splitting_a_criterion_changes_nothing(self):
        """Ajouter un critère identique dans une catégorie ne gonfle pas son thème."""
        countries, criteria = model.load("countries.json"), model.load("criteria.json")
        before = model.country_scores(countries, self.scenarios, self.weights([]), criteria)
        half = [dict(c, share=c["share"] / 2) if c["id"] == "food" else c for c in criteria]
        half.append(next(c for c in half if c["id"] == "food"))
        self.assertEqual(before, model.country_scores(countries, self.scenarios, self.weights([]), half))

    def test_grade(self):
        self.assertEqual([indicators.grade(v, (200, 133, 100, 65)) for v in (200, 199, 100, 65, 64)], [5, 4, 3, 2, 1])
        self.assertEqual([indicators.grade(v, (0, 25, 50, 75)) for v in (-9, 0, 25, 75, 76)], [5, 5, 4, 2, 1])

    def test_missing_data_never_helps(self):
        for country in model.load("countries.json"):
            for criterion in country["missing"]:
                self.assertEqual(country["scores"][criterion], 1)

    def test_browser_matches_python(self):
        countries, weights, criteria = model.load("countries.json"), self.weights([]), model.load("criteria.json")
        code = ("const m=require('./site/model.js');const [c,s,w,k]=JSON.parse(require('fs').readFileSync(0));"
                "console.log(JSON.stringify(m.scores(c,s,w,k)))")
        out = subprocess.run(["node", "-e", code], input=json.dumps([countries, self.scenarios, weights, criteria]),
                             cwd=ROOT, capture_output=True, text=True, check=True).stdout
        for key, value in model.country_scores(countries, self.scenarios, weights, criteria).items():
            self.assertAlmostEqual(json.loads(out)[key], value, places=1)


if __name__ == "__main__":
    unittest.main()
