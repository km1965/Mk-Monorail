# Note de validation du moteur de calcul

## 1. Principe

Chaque formule implémentée est associée à une référence explicitement déclarée dans `med/core/codes.py`. Lorsque le texte intégral de la norme n'a pas été consulté, la mention `[texte integral non verifie]` est ajoutée au libellé de la référence. MED ne prétend donc jamais avoir vérifié un contenu normatif non disponible.

## 1bis. Références et responsabilités (cadrage utilisateur)

| Sujet | Décision | Traitement dans MED |
|---|---|---|
| Catalogues de profilés | Fournis par l'utilisateur | Import CSV existant ; `verified=True` uniquement sur confirmation explicite avec source. Aucune propriété standard générée. |
| Maroc / annexes | Normalisation française comme base, sauf zones territoriales | `territory`, `base_annex`, `territorial_zones` (sismicité, vent, neige, température, topographie) et `zones_confirmed`. Avertissement tant que les zones ne sont pas confirmées. |
| Coefficients dynamiques | Saisie sous la responsabilité de l'utilisateur ; vérification et confirmation par le BCT | `justifie` = justification fournie ; `bct_confirmation` = `True` / `False` / en attente. Sans visa `True`, pas de `CONFORME`. |
| Béton | EC 2 / EN 1992-1-1 (calcul des structures en béton armé) + annexes régionales France : référence principale, évolution européenne du BAEL. BAEL 91 modifié 99 uniquement si imposé contractuellement | `ConcreteStandard` sélectionnable. EC 2 : vérifications simplifiées `NON VÉRIFIÉ`. BAEL : règles non implémentées, `NON VÉRIFIÉ` et avertissement dédié. Aucune équivalence clause par clause n'est revendiquée entre les deux textes. |
| Charpente métallique | EC 3 / EN 1993-1-1 (+ EN 1993-6 pour chemins de roulement) exigé par les MO/BCT marocains ; anciennes normes CM historiques | Vérifications acier implémentées sur EC 3. Aucune implémentation des règles CM ; un contrat historique imposant CM doit faire l'objet d'une étude dédiée. |

Références ajoutées au registre : `NA_FR`, `MAROC_ZONES`, `RPS2011` (à confirmer contractuellement), `BAEL91`, `CM_HISTORIQUE`. Elles sont toutes marquées `[texte integral non verifie]` : MED ne prétend pas avoir consulté le texte normatif. Les références historiques (BAEL, CM) ne sont jamais appliquées automatiquement : le référentiel par défaut reste Eurocodes, comme l'exigent les maîtres d'ouvrage et bureaux de contrôle marocains.

## 2. Cas de référence du solveur de poutre

| Cas | Charge | Résultat analytique | Résultat MED | Tolérance |
|---|---|---|---|---|
| Poutre simplement appuyée, L=10 m | q = 10 kN/m | R = 50 kN ; M_max = qL²/8 = 125 kNm | voir `tests/test_beam.py` | 0,2 % |
| Poutre simplement appuyée, L=8 m | P = 100 kN au milieu | R = 50 kN ; M_max = PL/4 = 200 kNm | idem | 0,2 % |
| Porte-à-faux, L=5 m | P = 20 kN en tête | M = -P·L = -100 kNm ; f = PL³/(3EI) | idem | 0,2 % |
| Poutre continue 2 travées de 6 m | q = 12 kN/m | R_ext = 0,375 qL ; R_int = 1,25 qL ; M_appui < 0 | idem | 0,5 % |
| Torsion, L=10 m | T = 5 kNm au milieu | Σ R_T = T | idem | 0,01 % |

Ces tests sont exécutés à chaque modification avec :

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## 3. Vérifications acier

| Grandeur | Formule | Référence |
|---|---|---|
| M_Rd | W_el,y · fy / γM0 | EN 1993-1-1 §6.2.5, eq. (6.12) |
| V_Rd | Av · fy / (√3 · γM0) | EN 1993-1-1 §6.2.6, eq. (6.18) |
| Interaction | M_Rd,red = W_pl,y (1-ρ) fy / γM0 ; ρ = (2V_Ed/V_Rd - 1)² | EN 1993-1-1 §6.2.8 |

`Av = (h - 2tf)·tw` est explicitee pour les profiles ouverts.

## 4. Limites connues

- Classes de section 1 à 4, déversement et voilement local : non implémentés → statut dégradé.
- Effets locaux sous semelle : données de diffusion manquantes → `DONNÉES INSUFFISANTES`.
- Ancrages : sans ETA/ATE, aucune résistance de béton n'est calculée.
- Poteau BA : interaction N-M linéaire simplifiée, sans second ordre ni torsion.
- Assemblages boulonnés/soudés : déclaration des données uniquement.

Ces limitations sont volontairement explicites : aucune vérification manquante n'est comptée comme conforme.

## 5. Validation finale attendue avant usage en production

1. Revue indépendante des formules par un ingénieur Eurocodes.
2. Comparaison avec au moins trois notes de calcul réelles (poutre, console, ancrage).
3. Contrôle des annexes régionales françaises applicables et des zones territoriales marocaines (sismicité, vent, neige, température, topographie) selon le contrat et le visa BCT.
4. Confirmation BCT des coefficients dynamiques (`bct_confirmation = True`) et des catalogues utilisés.
5. Confirmation que EC 2 / EN 1992-1-1 + annexes régionales France est retenu comme évolution du BAEL pour le projet ; le BAEL n'est à appliquer que si le contrat ou un ouvrage existant l'impose explicitement.
6. Signature de la version de calcul et archivage SQLite + JSON.
