# Où vivre face à l'IA avancée ?

Carte et classement ouverts et réglables de 180 pays selon leur résilience aux risques liés à l'AGI et à l'ASI, publié sur GitHub Pages et alimenté par une veille quotidienne.

## Principe

| Élément | Rythme | Qui décide |
|---|---|---|
| Notes des pays (`site/data/countries.json`) | Une fois par an | Script `scripts/indicators.py`, à partir de données publiques |
| Critères et scénarios | Rare | Un humain, par commit ou pull request |
| Importance des scénarios | Chaque jour, bornée | Calcul fixe, à partir des signaux relevés |
| Signaux et probabilités citées | Chaque jour | Claude, citations contrôlées par GitHub Actions |

L'actualité du jour ne change pas l'agriculture d'un pays. Elle peut changer la plausibilité d'un scénario : c'est donc le seul réglage qu'elle touche.

## Quatre catégories, pas plus

Subsistance, Retrait, Société, Technique. Un scénario pondère les catégories, et chaque catégorie répartit 100 % entre ses critères (3 au maximum). Ajouter un critère affine donc sa catégorie sans lui donner plus de poids. Un critère n'entre que s'il distingue vraiment les pays, repose si possible sur une donnée publique et ne répète pas un critère existant.

## Garde-fous

- Chaque citation est cherchée dans la page d'origine par un script. Si elle est introuvable, l'article ne compte pas. Si la page refuse les robots, il compte et le site l'indique.
- Une probabilité dont le chiffre n'est pas dans la citation est rejetée.
- Dix articles sur un même sujet ne pèsent pas plus qu'un seul.
- Avant normalisation, la veille multiplie le poids d'un scénario par 0,70 à 1,42. Un signal perd la moitié de son effet en 30 jours.
- Les probabilités citées sont affichées sans modifier le calcul, car leurs événements et leurs horizons diffèrent.

## Fonctionnement

1. Une tâche planifiée Claude suit [VEILLE.md](VEILLE.md) chaque matin et pousse les nouveaux articles. Aucune clé API n'est nécessaire.
2. GitHub Actions contrôle les citations, recalcule et publie.

Seul réglage requis : Settings, Pages, Source, **GitHub Actions**.

## En local

```
python -m unittest discover tests
python -m http.server -d site
python scripts/indicators.py     # recalcule les notes des pays
```

Python 3.13 et Node (pour un test), sans dépendance à installer.

## Licences

Police Alegreya Sans sous licence SIL OFL (`site/fonts/LICENSE`).

## Carte

Contours : Natural Earth (domaine public), projection Equal Earth, `site/data/map.json` produit par `scripts/indicators.py`. La Crimée est rattachée à l'Ukraine, conformément à la position de l'ONU.

## Limites

- Une donnée manquante compte comme la note la plus basse. Au-delà d'une donnée manquante, le pays n'est pas classé.
- Les notes sont calculées, mais les seuils, les parts des critères et les poids des catégories restent des choix.
- FAO et Banque mondiale sont lues par les miroirs GitHub d'Open Numbers. L'indice cyber (UIT) a été relevé sur un site qui le republie (`scripts/cyber_2024.json`).
- La sélection des articles dépend des recherches de Claude, un modèle d'Anthropic, y compris quand un article parle d'Anthropic.
- Aucun pays ne protège d'une ASI hostile.
