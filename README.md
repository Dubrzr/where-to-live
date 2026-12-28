# Où vivre face à l'IA avancée ?

Classement ouvert et réglable de 22 pays selon leur résilience aux risques liés à l'AGI et à l'ASI, publié sur GitHub Pages et alimenté par une veille quotidienne.

## Principe

| Élément | Rythme | Qui décide |
|---|---|---|
| Notes des pays (`site/data/countries.json`) | Rare | Un humain, par commit ou pull request |
| Critères et scénarios | Rare | Un humain, par commit ou pull request |
| Importance des scénarios | Chaque jour, bornée | Calcul fixe, à partir des signaux relevés |
| Signaux et probabilités citées | Chaque jour | Claude, avec citation vérifiée |

L'actualité du jour ne change pas l'agriculture d'un pays. Elle peut changer la plausibilité d'un scénario : c'est donc le seul réglage qu'elle touche.

## Garde-fous

- Une citation absente du texte de l'article est rejetée.
- Une probabilité dont le chiffre n'est pas dans la citation est rejetée.
- Dix articles sur un même sujet ne pèsent pas plus qu'un seul.
- Avant normalisation, la veille multiplie le poids d'un scénario par 0,70 à 1,42. Un signal perd la moitié de son effet en 30 jours.
- Les probabilités citées sont affichées sans modifier le calcul, car leurs événements et leurs horizons diffèrent.

## Mise en route

1. Settings, Pages, Source : choisir **GitHub Actions**.
2. Settings, Secrets and variables, Actions : créer le secret `ANTHROPIC_API_KEY`.
3. Actions, « Veille et publication », Run workflow.

La variable `CLAUDE_MODEL` permet de changer de modèle (par défaut `claude-sonnet-5-6`).

## En local

```
python -m unittest discover tests
python -m http.server -d site
```

Python 3.13 et Node (pour un test), sans dépendance à installer.

## Limites

- Les notes des pays et les poids de départ sont des jugements. Prochaine étape : les remplacer par des indicateurs publics sourcés.
- Les flux suivis sont anglophones et peu nombreux. La liste est dans `site/data/feeds.json`.
- Aucun pays ne protège d'une ASI hostile.
