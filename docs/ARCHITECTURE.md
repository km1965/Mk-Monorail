# Architecture logicielle MED

## 1. Principes directeurs

1. **Séparation stricte** : calcul ↔ interface ↔ rapports ↔ persistance.
2. **Traçabilité** : chaque vérification porte données, hypothèses, formule, substitution, résultat, critère, taux, statut, référence.
3. **Statut honnête** : `CONFORME`, `NON CONFORME`, `NON VÉRIFIÉ`, `DONNÉES INSUFFISANTES`. Une absence n'est jamais une conformité.
4. **Pas de valeurs normatives inventées** : registre de références centralisé ; coefficients et propriétés certifiées saisis ou importés par l'utilisateur.
5. **Dégradation explicite** : toute vérification non implémentée renvoie un statut dégradé et un message, jamais un résultat favorable.

## 2. Arborescence

```
Mk-Monorail/
├─ run_med.py, requirements.txt, requirements-dev.txt, README.md
├─ assets/ ( med_icon.svg, med_icon.png, med_icon.ico, build_icon.py )
├─ docs/ ( ARCHITECTURE.md, ROADMAP.md, GUIDE_UTILISATEUR.md )
├─ med/
│  ├─ __init__.py, __main__.py
│  ├─ core/
│  │  ├─ enums.py        : statuts, types de monorail, appuis, consoles, ancrages
│  │  ├─ units.py        : conversions et formatage SI
│  │  ├─ results.py      : VerificationResult, BeamDiagram, CalculationTrace, CalculationReport
│  │  ├─ codes.py        : REFERENCE_REGISTRY (normes, clauses, limites de texte disponible)
│  │  ├─ models.py       : modèles Pydantic du projet (digest SHA256)
│  │  └─ demo.py         : projet de démonstration aux hypothèses explicitées
│  ├─ libraries/
│  │  ├─ materials.py    : aciers, bétons, armatures
│  │  └─ sections.py     : IPE/HEA/HEB + import/export CSV
│  ├─ loads/
│  │  └─ load_cases.py   : poids propre, charges G/Q,effets dynamiques, cas par position
│  ├─ calculations/
│  │  ├─ beam.py         : solveur EF 2D + torsion, diagrammes, réactions
│  │  ├─ combinations.py : ELU/ELS, coefficients configurables
│  │  ├─ steel_checks.py : flexion, cisaillement, interaction, flèche, effets locaux
│  │  ├─ brackets.py     : efforts de consoles et vérifications
│  │  ├─ anchors.py      : ancrages EN 1992-4 (données certifiées obligatoires)
│  │  ├─ concrete.py     : poteau BA, N-M simplifié, cisaillement, zone locale
│  │  └─ engine.py       : orchestration, enveloppe mobile, raffinement, rapports
│  ├─ viz/plots.py       : figures Matplotlib indépendantes du GUI
│  ├─ reports/           : docx_report.py, xlsx_report.py
│  ├─ persistence/store.py : SQLite projets + historique de calculs
│  └─ ui/                : main_window.py, panels.py, model_view.py, style.qss
└─ tests/                : pytest
```

## 3. Flux de données

```
MonorailProject (Pydantic)
   │
   ├─> evaluate_combinations()  ─> CombinationResult[]
   ├─> build_load_case()        ─> LoadCase (q, points)
   ├─> BeamSolver.solve()       ─> BeamSolution (N,V,M,T,w, réactions)
   ├─> envelope + raffinement   ─> positions critiques
   └─> checks (acier/console/ancrage/BA) ─> VerificationResult[]
                         │
                         v
                  CalculationReport
                 ├─> Dashboard / ResultsTable / Diagrams (PySide6)
                 ├─> DOCX (python-docx)
                 ├─> XLSX (openpyxl, formules + contrôle)
                 └─> SQLite (store)
```

## 4. Solveur de poutre

- Maillage : points de rupture = travées + appuis, subdivisés en 8 éléments par intervalle (configurable).
- 4 DDL par nœud : `u, w, θ, φ` (axial, vertical, rotation, torsion).
- Rigidité locale :
  - axial `EA/L`,
  - flexion Euler-Bernoulli `12EI/L³, 6EI/L², 4EI/L, 2EI/L`,
  - torsion de Saint-Venant `GIt/L`.
- Charges : réparties (vecteur équivalent cohérent) et ponctuelles (fonctions de forme de Hermite) ; moments concentrés via dérivées des fonctions de forme.
- Appuis : appui simple (w bloqué), encastrement (u, w, θ, φ bloqués), élastique (ressort sur w). Ancrage axial et référence de torsion au premier appui.
- Efforts internes : `N = -N1 - qx·x`, `V = -V1 - qy·x`, `M = -M1 + V1·x + qy·x²/2`, `T = -T1`.
- Conventions : `N>0` traction, `M>0` sagging, `w<0` flèche descendante.

Cas de référence validés dans `tests/test_beam.py` : poutre simplement appuyée sous charge uniforme et sous charge ponctuelle centrale, porte-à-faux, poutre continue deux travées, équilibre de torsion.

## 5. Stratégie réglementaire

| Norme | Utilisation | Limite explicite |
|---|---|---|
| EN 1990 §6.4.3 | combinaisons | coefficients à confirmer par annexe nationale |
| EN 1991-1-1 | charges permanentes / exploitation | domaine d'application à vérifier |
| EN 1991-3 | actions dynamiques de levage | facteurs issus de l'appareil réel |
| EN 1993-1-1 §6.2.5/6.2.6/6.2.8 | flexion, cisaillement, interaction | classes de section à confirmer |
| EN 1993-1-5 | effets locaux, voilement | verification locale non fusionnée avec la globale |
| EN 1993-1-8 | boulons, soudures | calcul détaillé en cours |
| EN 1993-6 | chemins de roulement | domaine d'application à vérifier |
| EN 1992-1-1 | poteaux BA | second ordre et zone locale non traités automatiquement |
| EN 1992-4 | ancrages | données certifiées du système obligatoires |
| EN 13001 / FEM | appareils de levage | uniquement si applicables contractuellement |

Le champ `full_text_available=False` signale que le texte intégral de la norme n'a pas été vérifié dans l'environnement de développement.

## 6. Extensibilité

- Ajouter un type de console : étendre `BracketType`, `Bracket`, puis `calculations/brackets.py`.
- Ajouter une vérification : créer une fonction retournant `VerificationResult`, l'appeler dans `engine.analyse_project`.
- Ajouter un catalogue : CSV conforme à `sections.CSV_COLUMNS`; importer via le menu *Bibliothèques*.
- Ajouter un rapport : consommer `CalculationReport.as_dict()` sans modifier le moteur.
