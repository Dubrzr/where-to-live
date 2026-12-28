"""Recalcule toutes les notes des pays à partir de données publiques.

python scripts/indicators.py      (télécharge environ 60 fichiers, à lancer une fois par an)

Chaque critère suit une règle : un indicateur, des seuils, une note de 1 à 5.
Aucune note n'est saisie à la main. Les seuils, eux, sont des choix : ils sont écrits ici.
"""
import csv
import io
import json
import math
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from model import load, save

RAW = "https://raw.githubusercontent.com/"
WDI = RAW + "open-numbers/ddf--open_numbers--world_development_indicators/HEAD/datapoints/ddf--datapoints--{}--by--geo--time.csv"
FAO = RAW + "open-numbers/ddf--unfao--faostat/HEAD/datapoints/FBS/ddf--datapoints--fbs_{}--by--geo--year.csv"
FAO_GEO = RAW + "open-numbers/ddf--unfao--faostat/HEAD/ddf--entities--geo.csv"
ENERGY = RAW + "owid/energy-data/master/owid-energy-data.csv"
EARTH = RAW + "nvkelso/natural-earth-vector/master/geojson/"

ISO = dict(NZ="NZL", AR="ARG", AU="AUS", UY="URY", PY="PRY", IS="ISL", IE="IRL", CL="CHL", FR="FRA", CH="CHE",
           NO="NOR", SE="SWE", FI="FIN", CA="CAN", BR="BRA", CR="CRI", PT="PRT", JP="JPN", BT="BTN", GY="GUY",
           SG="SGP", US="USA")

# Groupes d'aliments pris à la récolte, pour ne pas compter deux fois l'huile tirée des graines.
FOOD_GROUPS = ["cereals_excluding_beer", "starchy_roots", "sugar_sweeteners", "pulses", "treenuts", "oilcrops",
               "vegetables", "fruits_excluding_wine", "meat", "offals", "animal_fats", "eggs",
               "milk_excluding_butter", "fish_seafood"]
SOY_KCAL_PER_KG = 3350   # soja, FAO : les oléagineux mangés tels quels ne sont pas représentatifs
ANIMAL = {"meat", "offals", "animal_fats", "eggs", "milk_excluding_butter", "fish_seafood"}
FEED_TO_ANIMAL = 0.25   # ordre de grandeur : 4 kcal de grain donnent 1 kcal de viande, lait ou œufs
WORLD = "5000"

# Recettes publiques, % du PIB, toutes administrations, 2024. FMI, Perspectives de l'économie mondiale
# (octobre 2024), lues sur Wikipédia. Bhoutan : Banque mondiale, administration centrale, 2020.
REVENUE = dict(NZ=38.44, AR=31.92, AU=36.35, UY=28.53, PY=18.63, IS=43.55, IE=27.71, CL=24.72, FR=51.27, CH=32.15,
               NO=58.14, SE=47.04, FI=53.09, CA=41.27, BR=39.30, CR=14.90, PT=43.46, JP=36.10, BT=20.03, GY=17.73,
               SG=18.45, US=29.90)

# Indice mondial de cybersécurité, UIT, 2024 (relevé sur datastats.org).
CYBER = dict(NZ=82.6, AR=51.5, AU=96.2, UY=94.7, PY=74.9, IS=98.8, IE=90.9, CL=70.2, FR=99.0, CH=91.3, NO=97.0,
             SE=99.3, FI=100.0, CA=93.2, BR=96.5, CR=75.1, PT=99.9, JP=97.6, BT=60.8, GY=47.4, SG=99.9, US=99.9)

# Alliance militaire active avec les États-Unis : OTAN, traité avec le Japon, ANZUS côté Australie.
# Le traité de Rio (Amérique latine) n'est pas compté : il n'implique ni commandement ni défense intégrés.
ALLIES = {"IS", "FR", "NO", "SE", "FI", "CA", "PT", "US", "AU", "JP"}
# Dix premiers parcs de calcul IA selon Epoch AI, d'après TRG Datacenters (2025).
AI_TOP10 = {"US", "FR", "FI"}
NUCLEAR = {"US": "USA", "FR": "FRA"}
NUCLEAR_STATES = ["USA", "RUS", "CHN", "FRA", "GBR", "IND", "PAK", "ISR", "PRK"]


def get(url):
    with urllib.request.urlopen(urllib.parse.quote(url, safe=":/%"), timeout=120) as response:
        return response.read().decode("utf-8-sig")


def latest(url, key, codes, year_max=9999):
    """Dernière valeur connue par pays : {code: (valeur, année)}."""
    rows = csv.reader(io.StringIO(get(url)))
    next(rows)
    out = {}
    for geo, year, value in rows:
        if geo in codes and value and int(year) <= year_max:
            if codes[geo] not in out or int(year) > out[codes[geo]][1]:
                out[codes[geo]] = (float(value), int(year))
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


def food():
    """Calories disponibles si les échanges s'arrêtent, en % des calories consommées aujourd'hui.

    Les récoltes vont aux humains, bétail compris, moins les semences. Il ne reste des produits
    animaux que la part qui ne dépend pas de ces récoltes (herbe, pêche).
    """
    codes = {row["geo"]: iso2 for row in csv.DictReader(io.StringIO(get(FAO_GEO)))
             for iso2, iso3 in ISO.items() if row["iso3_code"] == iso3}
    codes[WORLD] = WORLD
    # Quantités en milliers de tonnes, calories en millions de kcal.
    jobs = [(g, m) for g in FOOD_GROUPS for m in ("production", "feed", "seed", "food", "food_supply_kcal")]
    jobs.append(("grand_total", "food_supply_kcal"))

    def table(job):
        try:
            return latest(FAO.format("_".join(job)), None, codes, 2022)
        except urllib.error.HTTPError as error:
            if error.code == 404 and job[1] in ("feed", "seed"):   # pas de semence pour le lait, par exemple
                return {}
            raise
    with ThreadPoolExecutor(8) as pool:
        t = dict(zip(jobs, pool.map(table, jobs)))
    value = lambda g, m, c: t[g, m][c][0] if c in t[g, m] and t[g, m][c][1] >= 2020 else 0
    ratios = {}
    for c in ISO:
        eaten = value("grand_total", "food_supply_kcal", c)
        if not eaten:
            continue
        crops = animals = feed = 0
        for g in FOOD_GROUPS:
            density = (SOY_KCAL_PER_KG if g == "oilcrops"
                       else value(g, "food_supply_kcal", WORLD) / value(g, "food", WORLD))
            if g in ANIMAL:
                animals += density * value(g, "production", c)
            else:
                crops += density * (value(g, "production", c) - value(g, "seed", c))
                feed += density * value(g, "feed", c)
        ratios[c] = 100 * (crops + max(0, animals - FEED_TO_ANIMAL * feed)) / eaten
    return ratios


def energy_gaps():
    """Islande, Bhoutan, Guyana : absents ou trop anciens à la Banque mondiale, calculés avec OWID."""
    rows = {}
    for r in csv.DictReader(io.StringIO(get(ENERGY))):
        if r["country"] in ("Iceland", "Bhutan", "Guyana") and r["primary_energy_consumption"]:
            rows[r["country"]] = r
    n = lambda r, k: float(r[k] or 0)
    ice, bhu, guy = rows["Iceland"], rows["Bhutan"], rows["Guyana"]
    fossil = n(ice, "oil_consumption") + n(ice, "coal_consumption") + n(ice, "gas_consumption")
    return {"IS": (100 * fossil / n(ice, "primary_energy_consumption"), int(ice["year"])),
            "BT": (100 * (1 - n(bhu, "hydro_electricity") / n(bhu, "primary_energy_consumption")), int(bhu["year"])),
            "GY": (100 * (1 - n(guy, "oil_production") / n(guy, "primary_energy_consumption")), int(guy["year"]))}


def distances():
    """Distance de la capitale au point le plus proche d'un autre État doté de l'arme nucléaire."""
    shapes = {f["properties"]["ADM0_A3"]: f["geometry"]
              for f in json.loads(get(EARTH + "ne_50m_admin_0_countries.geojson"))["features"]}
    capitals = {}
    for f in json.loads(get(EARTH + "ne_50m_populated_places_simple.geojson"))["features"]:
        p = f["properties"]
        if p["adm0cap"] == 1 and p["adm0_a3"] in ISO.values():
            capitals[p["adm0_a3"]] = f["geometry"]["coordinates"]
    points = {}
    for state in NUCLEAR_STATES:
        g = shapes[state]
        polygons = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        points[state] = [xy for polygon in polygons for xy in polygon[0]
                         if state != "FRA" or (-6 < xy[0] < 10 and 41 < xy[1] < 52)]   # métropole seulement
    out = {}
    for iso2, iso3 in ISO.items():
        lon, lat = map(math.radians, capitals[iso3])
        best = (1e9, "")
        for state in NUCLEAR_STATES:
            if state == iso3:
                continue
            for x, y in points[state]:
                x, y = math.radians(x), math.radians(y)
                a = math.sin((y - lat) / 2) ** 2 + math.cos(lat) * math.cos(y) * math.sin((x - lon) / 2) ** 2
                best = min(best, (12742 * math.asin(math.sqrt(a)), state))
        out[iso2] = best
    return out


def main():
    codes = {iso3.lower(): iso2 for iso2, iso3 in ISO.items()}
    names = ["eg_imp_cons_zs", "ag_lnd_agri_k2", "sp_pop_totl", "gov_wgi_pv_sc", "gov_wgi_rl_sc", "ny_gdp_pcap_pp_cd",
             "nv_ind_manf_cd", "nv_mnf_tech_zs_un", "er_h2o_fwst_zs"]
    w = {n: latest(WDI.format(n), None, codes) for n in names}
    ratio, far = food(), distances()
    w["eg_imp_cons_zs"].update(energy_gaps())
    states = dict(USA="États-Unis", RUS="Russie", CHN="Chine", FRA="France", GBR="Royaume-Uni", IND="Inde",
                  PAK="Pakistan", ISR="Israël", PRK="Corée du Nord")
    countries = load("countries.json")
    for country in countries:
        c = country["id"]
        s, m = {}, {}
        people = w["sp_pop_totl"][c][0]

        stress = w["er_h2o_fwst_zs"][c][0]
        if c in ratio:
            # 200 : tient si la récolte est divisée par deux. 133 : tient avec un quart en moins.
            # 100 : couvre tout juste. 65 : couvre une ration de survie (2 100 kcal par jour).
            # Un point de moins au-delà de 25 % de stress hydrique, seuil d'alerte de l'ONU.
            s["food"] = max(1, grade(ratio[c], (200, 133, 100, 65)) - (stress > 25))
            m["food"] = f"{fr(ratio[c])} % des besoins couverts sans importations, stress hydrique {fr(stress)} % (2022)"
        else:
            s["food"], m["food"] = 1, f"moins de 10 % des besoins couverts sans importations, stress hydrique {fr(stress)} % (2022)"

        imports, year = w["eg_imp_cons_zs"][c]
        s["energy"] = grade(imports, (0, 25, 50, 75))
        m["energy"] = (f"exportateur net ({year})" if imports < 0 else f"{fr(imports)} % importés ({year})")

        km, state = far[c]
        s["isolation"] = grade(km, (6000, 3000, 1500, 500))
        m["isolation"] = f"{fr(round(km, -1))} km, {states[state]}"

        reasons = [t for t, yes in (("puissance nucléaire", c in NUCLEAR), ("alliance militaire", c in ALLIES),
                                    ("grand parc de calcul IA", c in AI_TOP10)) if yes]
        s["target"] = max(1, 5 - 2 * (c in NUCLEAR) - 2 * (c in ALLIES) - (c in AI_TOP10))
        m["target"] = ", ".join(reasons) or "aucun des trois facteurs"

        hectares = w["ag_lnd_agri_k2"][c][0] * 100 / people
        s["density"] = grade(hectares, (2, 1, 0.5, 0.2))
        m["density"] = f"{fr(hectares, 2)} ha agricole par habitant (2024)"

        cohesion = (w["gov_wgi_pv_sc"][c][0] + w["gov_wgi_rl_sc"][c][0]) / 2
        s["cohesion"] = grade(cohesion, (85, 75, 65, 55))
        m["cohesion"] = f"{fr(cohesion)} sur 100 (2025)"

        dollars = REVENUE[c] / 100 * w["ny_gdp_pcap_pp_cd"][c][0]
        s["state"] = grade(dollars, (25000, 15000, 8000, 4000))
        m["state"] = f"{fr(round(dollars, -2))} $ de recettes publiques par habitant"

        if c in w["nv_mnf_tech_zs_un"]:
            total = w["nv_ind_manf_cd"][c][0] * w["nv_mnf_tech_zs_un"][c][0] / 100
            each = total / people
            # Moyenne de la taille du tissu industriel et de son intensité, arrondie au point supérieur.
            s["autonomy"] = math.ceil((grade(each, (3000, 1200, 500, 200)) + grade(total / 1e9, (100, 30, 8, 2))) / 2)
            m["autonomy"] = f"{fr(total / 1e9, 1)} Md$ d'industrie avancée, {fr(each)} $ par habitant"
        else:
            s["autonomy"], m["autonomy"] = 1, "pas de donnée, industrie très réduite"

        s["cyber"] = grade(CYBER[c], (95, 85, 55, 20))
        m["cyber"] = f"{fr(CYBER[c], 1)} sur 100 (2024)"
        country.update(scores=s, measures=m)
        print(c, s, {k: m[k] for k in ("food", "isolation", "autonomy", "state")})
    save("countries.json", countries)


if __name__ == "__main__":
    main()
