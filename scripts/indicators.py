"""Recalcule les notes de tous les pays à partir de données publiques.

python scripts/indicators.py      (télécharge une centaine de fichiers, à lancer une fois par an)

Chaque critère suit une règle : un indicateur, des seuils, une note de 1 à 5. Une donnée manquante
compte 1, pour qu'un trou ne profite jamais à un pays. Aucune note n'est saisie à la main. Les seuils, eux, sont des choix.
"""
import csv
import io
import json
import math
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from model import load, save

RAW = "https://raw.githubusercontent.com/"
WDI_ROOT = RAW + "open-numbers/ddf--open_numbers--world_development_indicators/HEAD/"
WDI = WDI_ROOT + "datapoints/ddf--datapoints--{}--by--geo--time.csv"
FAO = RAW + "open-numbers/ddf--unfao--faostat/HEAD/datapoints/FBS/ddf--datapoints--fbs_{}--by--geo--year.csv"
FAO_GEO = RAW + "open-numbers/ddf--unfao--faostat/HEAD/ddf--entities--geo.csv"
IMF = RAW + "open-numbers/ddf--imf--weo/HEAD/ddf--datapoints--ggr_ngdp--by--country--year.csv"
ENERGY = RAW + "owid/energy-data/master/owid-energy-data.csv"
CO2 = RAW + "owid/co2-data/master/owid-co2-data.csv"
EARTH = RAW + "nvkelso/natural-earth-vector/master/geojson/"

MAX_MISSING = 1        # au-delà, le pays est affiché mais pas classé
RECENT = 2015          # une donnée plus vieille est considérée comme absente
EXTRA = {"PS": "Palestine", "XK": "Kosovo", "TW": "Taïwan"}   # non membres de l'ONU, montrés aussi
NAMES = {"CN": "Chine", "CD": "RD Congo", "CG": "Congo", "FM": "Micronésie", "GM": "Gambie", "BS": "Bahamas"}
REGIONS = {"Africa": "Afrique", "Americas": "Amériques", "Asia": "Asie", "Europe": "Europe", "Oceania": "Océanie"}

# Groupes d'aliments pris à la récolte, pour ne pas compter deux fois l'huile tirée des graines.
FOOD_GROUPS = ["cereals_excluding_beer", "starchy_roots", "sugar_sweeteners", "pulses", "treenuts", "oilcrops",
               "vegetables", "fruits_excluding_wine", "meat", "offals", "animal_fats", "eggs",
               "milk_excluding_butter", "fish_seafood"]
SOY_KCAL_PER_KG = 3350   # soja, FAO : les oléagineux mangés tels quels ne sont pas représentatifs
ANIMAL = {"meat", "offals", "animal_fats", "eggs", "milk_excluding_butter", "fish_seafood"}
FEED_TO_ANIMAL = 0.25   # ordre de grandeur : 4 kcal de grain donnent 1 kcal de viande, lait ou œufs
WORLD = "5000"
CO2_PER_OIL_TWH = 0.25   # millions de tonnes de CO2 par TWh de pétrole, quand la consommation n'est pas publiée

NUCLEAR = {"US", "RU", "CN", "FR", "GB", "IN", "PK", "IL", "KP"}
# Engagement de défense mutuelle avec une puissance nucléaire. Le traité de Rio (Amérique latine)
# n'est pas compté : il n'implique ni commandement ni défense intégrés.
NATO = set("AL BE BG CA HR CZ DK EE FI FR DE GR HU IS IT LV LT LU ME NL MK NO PL PT RO SK SI ES SE TR GB US".split())
ALLIES = NATO | {"JP", "KR", "PH", "AU"} | {"RU", "BY", "KZ", "KG", "TJ"} | {"CN", "KP"} | {"PK", "SA"}
# Dix premiers parcs de calcul IA selon Epoch AI, d'après TRG Datacenters (2025).
AI_TOP10 = {"US", "AE", "SA", "KR", "FR", "IN", "CN", "GB", "FI", "DE"}


def get(url):
    with urllib.request.urlopen(urllib.parse.quote(url, safe=":/%"), timeout=180) as response:
        return response.read().decode("utf-8-sig")


def latest(url, codes, first=0, last=9999, geo="geo", time="time"):
    """Dernière valeur connue par pays : {code: (valeur, année)}."""
    rows = csv.reader(io.StringIO(get(url)))
    head = next(rows)
    g, t = head.index(geo), head.index(time)
    v = ({0, 1, 2} - {g, t}).pop()
    out = {}
    for row in rows:
        if row[g] in codes and row[v] not in ("", "n/a", "--") and first <= int(row[t]) <= last:
            code, year = codes[row[g]], int(row[t])
            if code not in out or year > out[code][1]:
                out[code] = (float(row[v]), year)
    return out


def grade(value, thresholds):
    """thresholds : quatre bornes, de la note 5 à la note 2. Croissantes ou décroissantes."""
    down = thresholds[0] < thresholds[-1]
    for score, bound in zip((5, 4, 3, 2), thresholds):
        if (value <= bound) if down else (value >= bound):
            return score
    return 1


def fr(value, digits=0):
    text = f"{value:,.{digits}f}".replace(",", " ").replace(".", ",")
    return "0" if text.strip("-0,") == "" else text.replace("-", "−")


def sort_key(name):
    return "".join(ch for ch in unicodedata.normalize("NFD", name) if not unicodedata.combining(ch))


def places():
    """Pays suivis, avec nom français, région, capitale et contours."""
    members = {r["iso3166_1_alpha2"]: r["geo"] if "geo" in r else r["country"]
               for r in csv.DictReader(io.StringIO(get(WDI_ROOT + "ddf--entities--geo--country.csv")))
               if r["un_state"] == "TRUE" and r["iso3166_1_alpha2"]}
    out = {}
    for f in json.loads(get(EARTH + "ne_50m_admin_0_countries.geojson"))["features"]:
        p = f["properties"]
        iso2 = "XK" if p["ADM0_A3"] == "KOS" else p["ISO_A2_EH"]
        if iso2 not in members and iso2 not in EXTRA or p["TYPE"] == "Dependency" or iso2 in out:
            continue
        g = f["geometry"]
        out[iso2] = {"name": EXTRA.get(iso2) or NAMES.get(iso2) or p["NAME_FR"], "region": REGIONS[p["REGION_UN"]],
                     "iso3": {"XK": "XKX", "PS": "PSE", "TW": "TWN"}.get(iso2, p["ISO_A3_EH"]), "adm": p["ADM0_A3"],
                     "at": (p["LABEL_X"], p["LABEL_Y"]), "label": (p["LABEL_X"], p["LABEL_Y"]), "size": 0,
                     "polygons": g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]}
    # La Crimée est rattachée à l'Ukraine, conformément à la position de l'ONU.
    crimea = [p for p in out["RU"]["polygons"] if all(32 < x < 36.7 and 44 < y < 46.4 for x, y in p[0])]
    out["RU"]["polygons"] = [p for p in out["RU"]["polygons"] if p not in crimea]
    out["UA"]["polygons"] = out["UA"]["polygons"] + crimea
    codes = {p["adm"]: iso2 for iso2, p in out.items()}
    for f in json.loads(get(EARTH + "ne_50m_populated_places_simple.geojson"))["features"]:
        p = f["properties"]
        c = codes.get(p["adm0_a3"])
        if c and p["adm0cap"] == 1 and p["pop_max"] > out[c]["size"]:
            out[c].update(at=f["geometry"]["coordinates"], size=p["pop_max"])
    return out


def food(iso3):
    """Calories disponibles si les échanges s'arrêtent, en % des calories consommées aujourd'hui.

    Les récoltes vont aux humains, bétail compris, moins les semences. Il ne reste des produits
    animaux que la part qui ne dépend pas de ces récoltes (herbe, pêche).
    """
    codes = {r["geo"]: iso3[r["iso3_code"]] for r in csv.DictReader(io.StringIO(get(FAO_GEO))) if r["iso3_code"] in iso3}
    codes[WORLD] = WORLD
    # Quantités en milliers de tonnes, calories en millions de kcal.
    jobs = [(g, m) for g in FOOD_GROUPS for m in ("production", "feed", "seed", "food", "food_supply_kcal")]
    jobs.append(("grand_total", "food_supply_kcal"))

    def table(job):
        try:
            return latest(FAO.format("_".join(job)), codes, 2020, 2022, time="year")
        except urllib.error.HTTPError as error:
            if error.code == 404 and job[1] in ("feed", "seed"):   # pas de semence pour le lait, par exemple
                return {}
            raise
    with ThreadPoolExecutor(8) as pool:
        t = dict(zip(jobs, pool.map(table, jobs)))
    value = lambda g, m, c: t[g, m].get(c, (0, 0))[0]
    ratios = {}
    for c in t["grand_total", "food_supply_kcal"]:
        crops = animals = feed = 0
        for g in FOOD_GROUPS:
            density = (SOY_KCAL_PER_KG if g == "oilcrops"
                       else value(g, "food_supply_kcal", WORLD) / value(g, "food", WORLD))
            if g in ANIMAL:
                animals += density * value(g, "production", c)
            else:
                crops += density * (value(g, "production", c) - value(g, "seed", c))
                feed += density * value(g, "feed", c)
        ratios[c] = 100 * (crops + max(0, animals - FEED_TO_ANIMAL * feed)) / value("grand_total", "food_supply_kcal", c)
    return ratios


def oil_and_energy(iso3, rents, gdp):
    """Part du pétrole consommé produite sur place, et importations d'énergie là où la Banque mondiale est muette."""
    last = {}
    for url in (ENERGY, CO2):
        for r in csv.DictReader(io.StringIO(get(url))):
            c = iso3.get(r["iso_code"])
            if c and int(r["year"]) >= RECENT:
                for k in ("oil_production", "gas_production", "coal_production", "oil_consumption", "low_carbon_consumption", "low_carbon_electricity",
                          "primary_energy_consumption" if url == ENERGY else "oil_co2"):
                    if r.get(k):
                        last.setdefault(c, {})[k] = (float(r[k]), int(r["year"]))
    fuel, imports = {}, {}
    for c, d in last.items():
        n = lambda k: d.get(k, (0, 0))[0]
        produced = n("oil_production")
        if not produced and rents.get(c, (0, 0))[0] > 0.1:
            # Producteur absent d'Our World in Data : volume déduit de la rente pétrolière (environ 45 $ par baril).
            produced = rents[c][0] / 100 * gdp[c][0] / 45 * 1.7e-9 if c in gdp else 0
        used = n("oil_consumption") or n("oil_co2") / CO2_PER_OIL_TWH
        if used > 0:
            fuel[c] = 100 * produced / used
        if "primary_energy_consumption" in d and n("primary_energy_consumption") > 0:
            home = produced + n("gas_production") + n("coal_production") + (n("low_carbon_consumption") or n("low_carbon_electricity"))
            imports[c] = (100 * (1 - home / n("primary_energy_consumption")), d["primary_energy_consumption"][1])
    return fuel, imports


def distances(world):
    """Distance de la capitale au point le plus proche d'un autre État doté de l'arme nucléaire."""
    def vector(lon, lat):
        lon, lat = math.radians(lon), math.radians(lat)
        return math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat)
    borders = {}
    for state in NUCLEAR:
        borders[state] = [vector(*xy) for polygon in world[state]["polygons"] for xy in polygon[0]
                          if state != "FR" or (-6 < xy[0] < 10 and 41 < xy[1] < 52)]   # métropole seulement
    out = {}
    for c, place in world.items():
        a, b, z = vector(*place["at"])
        out[c] = min((6371 * math.acos(min(1, max(a * x + b * y + z * w for x, y, w in points))), state)
                     for state, points in borders.items() if state != c)
    return out


def main():
    world = places()
    iso3 = {p["iso3"]: c for c, p in world.items()}
    codes = {k.lower(): c for k, c in iso3.items()} | {"kos": "XK", "pse": "PS"}
    names = ["eg_imp_cons_zs", "ag_lnd_agri_k2", "sp_pop_totl", "gov_wgi_pv_sc", "gov_wgi_rl_sc", "ny_gdp_pcap_pp_cd",
             "nv_ind_manf_cd", "nv_mnf_tech_zs_un", "er_h2o_fwst_zs", "vc_btl_deth", "ny_gdp_petr_rt_zs", "ny_gdp_mktp_cd"]
    with ThreadPoolExecutor(6) as pool:
        w = dict(zip(names, pool.map(lambda n: latest(WDI.format(n), codes, RECENT), names)))
    revenue = latest(IMF, codes, RECENT, 2024, geo="country", time="year")
    cyber = json.loads((Path(__file__).parent / "cyber_2024.json").read_text())
    ratio, far = food(iso3), distances(world)
    fuel, estimated = oil_and_energy(iso3, w["ny_gdp_petr_rt_zs"], w["ny_gdp_mktp_cd"])

    countries = []
    for c, place in world.items():
        s, m = {}, {}
        v = {n: w[n].get(c, (None, 0))[0] for n in names}
        people = v["sp_pop_totl"]
        hectares = v["ag_lnd_agri_k2"] * 100 / people if v["ag_lnd_agri_k2"] is not None and people else None

        # 200 : tient si la récolte est divisée par deux. 133 : tient avec un quart en moins.
        # 100 : couvre tout juste. 65 : couvre une ration de survie (2 100 kcal par jour).
        # Un point de moins au-delà de 25 % de stress hydrique, seuil d'alerte de l'ONU.
        stress = v["er_h2o_fwst_zs"]
        water = f", stress hydrique {fr(stress)} %" if stress is not None else ""
        if c in ratio:
            s["food"] = max(1, grade(ratio[c], (200, 133, 100, 65)) - ((stress or 0) > 25))
            m["food"] = f"{fr(ratio[c])} % des besoins couverts sans importations{water} (2022)"
        elif hectares is not None and hectares < 0.01:
            s["food"], m["food"] = 1, f"presque aucune terre agricole{water}"

        if c in w["eg_imp_cons_zs"] or c in estimated:
            value, year = w["eg_imp_cons_zs"].get(c) or estimated[c]
            s["energy"] = grade(value, (0, 25, 50, 75))
            m["energy"] = (f"exportateur net ({year})" if value < 0 else f"{fr(min(value, 100))} % importés ({year})")
            m["energy"] += "" if c in w["eg_imp_cons_zs"] else ", estimation"

        if c in fuel:
            s["fuel"] = grade(fuel[c], (100, 75, 50, 25))
            m["fuel"] = ("produit plus de pétrole qu'il n'en consomme" if fuel[c] >= 100 else
                         f"{fr(fuel[c])} % du pétrole consommé produit sur place" if fuel[c] >= 1 else "tout le pétrole est importé")

        km, state = far[c]
        deaths = v["vc_btl_deth"] if w["vc_btl_deth"].get(c, (0, 0))[1] >= 2023 else 0
        s["isolation"] = max(1, grade(km, (6000, 3000, 1500, 500)) - (2 if deaths >= 1000 else 1 if deaths >= 25 else 0))
        m["isolation"] = f"{fr(round(km, -1))} km, {world[state]['name']}"
        if deaths >= 25:
            m["isolation"] += f", conflit armé en cours ({fr(deaths)} morts au combat en {w['vc_btl_deth'][c][1]})"

        reasons = [t for t, yes in (("puissance nucléaire", c in NUCLEAR), ("alliance avec une puissance nucléaire", c in ALLIES),
                                    ("grand parc de calcul IA", c in AI_TOP10)) if yes]
        s["target"] = max(1, 5 - 2 * (c in NUCLEAR) - 2 * (c in ALLIES) - (c in AI_TOP10))
        m["target"] = ", ".join(reasons) or "aucun des trois facteurs"

        if hectares is not None:
            s["density"] = grade(hectares, (2, 1, 0.5, 0.2))
            m["density"] = f"{fr(hectares, 2)} ha agricole par habitant"

        if v["gov_wgi_pv_sc"] is not None and v["gov_wgi_rl_sc"] is not None:
            value = (v["gov_wgi_pv_sc"] + v["gov_wgi_rl_sc"]) / 2
            s["cohesion"], m["cohesion"] = grade(value, (85, 75, 65, 55)), f"{fr(value)} sur 100"

        if c in revenue and v["ny_gdp_pcap_pp_cd"]:
            dollars = revenue[c][0] / 100 * v["ny_gdp_pcap_pp_cd"]
            s["state"] = grade(dollars, (25000, 15000, 8000, 4000))
            m["state"] = f"{fr(round(dollars, -2))} $ de recettes publiques par habitant"

        if v["nv_ind_manf_cd"] is not None and people:
            each = lambda total: math.ceil((grade(total / people, (3000, 1200, 500, 200))
                                            + grade(total / 1e9, (100, 30, 8, 2))) / 2)
            if v["nv_mnf_tech_zs_un"] is not None:
                # Moyenne de la taille du tissu industriel et de son intensité, arrondie au point supérieur.
                total = v["nv_ind_manf_cd"] * v["nv_mnf_tech_zs_un"] / 100
                s["autonomy"] = each(total)
                m["autonomy"] = f"{fr(total / 1e9, 1)} Md$ d'industrie avancée, {fr(total / people)} $ par habitant"
            elif each(v["nv_ind_manf_cd"]) == 1:   # même si toute l'industrie était avancée, la note serait 1
                s["autonomy"], m["autonomy"] = 1, f"{fr(v['nv_ind_manf_cd'] / 1e9, 1)} Md$ d'industrie au total"

        if c in cyber:
            s["cyber"], m["cyber"] = grade(cyber[c], (95, 85, 55, 20)), f"{fr(cyber[c], 1)} sur 100"

        ids = [k["id"] for k in load("criteria.json")]
        missing = [k for k in ids if k not in s]
        countries.append({"id": c, "name": place["name"], "region": place["region"], "ranked": len(missing) <= MAX_MISSING,
                          "missing": missing,
                          "scores": {k: s.get(k, 1) for k in ids},
                          "measures": {k: m.get(k, "pas de donnée, compté 1 par prudence") for k in ids}})
    save("countries.json", sorted(countries, key=lambda x: sort_key(x["name"])))
    draw_map(world)
    print(sum(x["ranked"] for x in countries), "pays classés sur", len(countries))


def draw_map(world):
    """Contours simplifiés en projection Equal Earth, pour la carte du site (largeur 1000)."""
    def project(lon, lat):
        t = math.asin(math.sqrt(3) / 2 * math.sin(math.radians(lat)))
        a = (1.340264, -0.081106, 0.000893, 0.003796)
        x = 2 * math.sqrt(3) * math.radians(lon - 11) * math.cos(t) / (3 * (9 * a[3] * t ** 8 + 7 * a[2] * t ** 6 + 3 * a[1] * t ** 2 + a[0]))
        return x, -(a[3] * t ** 9 + a[2] * t ** 7 + a[1] * t ** 3 + a[0] * t)
    scale = 1000 / (project(191, 0)[0] - project(-169, 0)[0])

    def flat(lon, lat, shift=0):
        x, y = project(lon + shift, lat)
        return 500 + x * scale, 232 + y * scale

    def simplify(points, tolerance=0.2):
        keep, stack = {0, len(points) - 1}, [(0, len(points) - 1)]
        while stack:
            a, b = stack.pop()
            (x1, y1), (x2, y2) = points[a], points[b]
            length = math.hypot(x2 - x1, y2 - y1)
            far, index = 0, 0
            for i in range(a + 1, b):
                x, y = points[i]
                d = (abs((y2 - y1) * x - (x2 - x1) * y + x2 * y1 - y2 * x1) / length if length > 1e-9 else math.hypot(x - x1, y - y1))
                if d > far:
                    far, index = d, i
            if far > tolerance:
                keep.add(index)
                stack += [(a, index), (index, b)]
        return [points[i] for i in sorted(keep)]

    out = {}
    for c, place in world.items():
        path, box = "", [1e9, 1e9, -1e9, -1e9]
        for polygon in place["polygons"]:
            overseas = c == "FR" and not (-6 < polygon[0][0][0] < 10 and 41 < polygon[0][0][1] < 52)
            for ring in polygon:
                # Un morceau situé au-delà de l'antiméridien (Tchoukotka, Fidji) est dessiné à l'est.
                shift = 360 if c != "US" and all(xy[0] < -168.9 for xy in ring) else 0
                points = [flat(*xy, shift) for xy in ring]
                xs, ys = [p[0] for p in points], [p[1] for p in points]
                if overseas or (max(xs) - min(xs)) * (max(ys) - min(ys)) < 0.25:
                    continue
                points = simplify(points)
                if len(points) > 3:
                    path += "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points) + "Z"
                    box = [min(box[0], *xs), min(box[1], *ys), max(box[2], *xs), max(box[3], *ys)]
        lon, lat = place["label"]
        x, y = flat(lon, lat, 360 if lon < -168.9 else 0)
        small = not path or (box[2] - box[0]) * (box[3] - box[1]) < 30
        out[c] = {"d": path, "x": round(x, 1), "y": round(y, 1), "small": small}
    save("map.json", out)


if __name__ == "__main__":
    main()
