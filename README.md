# MONORAIL ENGINEERING DESIGN — MED

Logiciel Python de **calcul, dimensionnement et vérification des monorails industriels** supportés par des structures métalliques et en béton armé.

> ⚠️ **Avertissement professionnel** : MED est un outil d'aide au calcul. Ses résultats doivent être **validés par un ingénieur structure compétent** avant toute exécution. Une vérification marquée `NON VÉRIFIÉ` ou `DONNÉES INSUFFISANTES` n'est **jamais** une justification réglementaire.

---

## 1. État actuel (version 0.1.1 — base fonctionnelle)

La base livrée contient réellement :

| Domaine | Implémenté |
|---|---|
| Interface PySide6 | menus FR, arborescence, tableau de bord, vues modèle/diagrammes/enveloppes/synthèse, panneau de propriétés, barre d'état |
| Modélisation | travées, appuis (simples / encastrés / élastiques), consoles, poteaux, position du palan |
| Bibliothèques | aciers S235/S275/S355, bétons C20/25→C35/45, armatures B500B/B500C, profilés IPE/HEA/HEB + import CSV |
| Moteur de calcul | poutre continue par éléments finis 2D (N, V, M, T, flèche, rotations), combinaisons EN 1990, enveloppe mobile avec recherche raffinée |
| Vérifications | flexion, cisaillement, interaction flexion-cisaillement, flèche, effets locaux, consoles, assemblages, ancrages, poteau BA |
| Traçabilité | empreinte SHA256 du projet, horodatage, statut de chaque vérification |
| Graphiques | modèle, diagrammes, enveloppe — export PNG/PDF |
| Rapports | note de calcul DOCX complète (10 chapitres + annexes), classeur XLSX 15 feuilles avec formules et contrôles |
| Sauvegarde | SQLite : création, ouverture, duplication, archivage, export/import JSON, historique des calculs |
| Tests | `pytest` sur le solveur (cas analytiques), combinaisons, moteur, exports, base de données |

**Non encore implémenté / explicitement dégradé** (voir [feuille de route](docs/ROADMAP.md)) : calcul détaillé boulons/soudures, résistances certifiées d'ancrages, vérification EN 1993-6 complète, classes de section 1 à 4, voilement local, vue 3D, seconde ordre des poteaux. Ces points sont signalés `NON VÉRIFIÉ` ou `DONNÉES INSUFFISANTES`, jamais `CONFORME`.

**Nouveauté 0.1.1 — cadrage métier** : visa BCT obligatoire pour les coefficients dynamiques, zones territoriales marocaines (sismicité, vent, neige, température, topographie) à confirmer, catalogues fournis par l'utilisateur, sélection EC 2 / EN 1992-1-1 + annexes régionales France ou BAEL 91 modifié 99 (déclaratif, non implémenté).

---

## 2. Installation

### Prérequis

- Python **3.10 à 3.14** (développement et validation effectués avec **Python 3.12**).
- Windows 10/11 (le code reste multiplateforme).

### Environnement virtuel

```powershell
# Depuis le dossier du projet
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Pour le développement et la génération de l'exécutable :

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

### Lancement

```powershell
.\.venv\Scripts\python.exe run_med.py
# ou
.\.venv\Scripts\python.exe -m med
```

### Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

### Livrables de démonstration

```powershell
.\.venv\Scripts\python.exe examples\generate_demo_outputs.py
```

Ce script génère dans `med_output/` : une note de calcul DOCX, un classeur XLSX 15 feuilles et les graphiques PNG/PDF du projet de démonstration.

### Icône de l'application

L'icône MED est un monogramme **MK** dessiné localement (fond bleu acier, cadre hexagonal, rail ambre) :

```powershell
.\.venv\Scripts\python.exe assets\build_icon.py
```

Fichiers produits dans `assets/` : `med_icon.svg` (source vectorielle), `med_icon.png`, `med_icon_256.png` et `med_icon.ico` (7 tailles, 16 à 256 px). L'ICO est intégrée à l'exécutable Windows ; le PNG est utilisé comme icône de fenêtre.

---

## 3. Utilisation rapide

1. Au lancement, un **projet de démonstration** est chargé (2 travées de 6 m, 3 consoles).
2. Cliquer dans l'arborescence de gauche pour éditer les propriétés à droite.
3. Déplacer le curseur **Palan** dans l'onglet *Modèle*.
4. Appuyer sur **F5** (menu *Calcul → Exécuter le calcul*) pour lancer l'analyse.
5. Consulter *Synthèse* : chaque ligne indique formule, substitution, taux de travail et statut.
6. Exporter *Rapport Word*, *Classeur Excel* ou *Graphiques* depuis le menu *Rapports*.
7. Enregistrer dans SQLite via *Fichier → Enregistrer*.

Voir le [guide utilisateur complet](docs/GUIDE_UTILISATEUR.md).

---

## 4. Architecture

```
med/
├─ core/          modèles Pydantic, unités, statuts, registre normatif, projet de démo
├─ libraries/     matériaux et profilés (import CSV)
├─ loads/         charges permanentes, variables, dynamiques, palan
├─ calculations/  beam, combinations, steel_checks, brackets, anchors, concrete, engine
├─ viz/           figures Matplotlib
├─ reports/       DOCX, XLSX
├─ persistence/   SQLite
└─ ui/            PySide6 : main_window, panels, model_view, style.qss
```

Séparation stricte : **le moteur de calcul n'importe jamais PySide6**. Les modules de calcul retournent des objets de résultats sérialisables, consommés ensuite par l'interface et les rapports.

Détails : [ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## 5. Convention de calcul et réglementaire

- Unités internes : mm, N, N·mm, MPa ; affichage kN, kN·m, m, mm.
- Poutre : éléments finis Euler-Bernoulli 2D + degré de liberté de torsion.
- Signes : `N > 0` traction, `M > 0` sagging, `V = -dM/dx`, `w < 0` flèche descendante.
- Combinaisons : coefficients `gamma_G`, `gamma_Q`, `psi` **configurables** et confirmés explicitement par projet.
- Coefficients dynamiques : **fournis par l'utilisateur** sous sa responsabilité, puis **vérifiés et confirmés par le BCT** (`bct_confirmation`) ; sans visa confirmé, les vérifications acier restent `NON VÉRIFIÉ`.
- Profilés standards : valeurs préchargées **marquées non certifiées** ; importer le catalogue fourni par l'utilisateur et confirmer `verified=True` avec sa source.
- Maroc : annexes régionales françaises comme base ; zones **sismique, vent, neige, température et topographie** à fournir puis confirmer (`territorial_zones`, `zones_confirmed`). Les MO/BCT exigent les **Eurocodes** : EC 0/EC 1 pour les actions et combinaisons, EC 2 pour le béton, EC 3 pour la charpente métallique ; le BAEL et les anciennes normes CM sont historiques.
- Béton : **EC 2 / EN 1992-1-1 (calcul des structures en béton armé) + annexes régionales France** est la référence de la demande de base : évolution européenne des règles BAEL. **BAEL 91 modifié 99** ne sert que si un contrat ou un ouvrage existant l'impose explicitement (déclaratif ; règles non implémentées → `NON VÉRIFIÉ`). Aucune équivalence clause par clause n'est revendiquée.
- Références : uniquement celles du registre `med/core/codes.py`, avec clause et limitation « texte intégral non vérifié » lorsque c'est le cas.

---

## 6. Exécutable Windows (PyInstaller)

```powershell
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --windowed ^
  --name "MED" ^
  --add-data "med/ui/style.qss;med/ui" ^
  --add-data "docs/GUIDE_UTILISATEUR.md;docs" ^
  --hidden-import matplotlib.backends.backend_qtagg ^
  run_med.py
```

L'exécutable est généré dans `dist/MED/`. Vérifier que `med/ui/style.qss` et le guide sont bien embarqués.

Un build Windows est déjà présent dans `dist/MED/MED.exe` (non signé). Il a été testé en démarrage hors écran ; la signature code signing et le test sur poste vierge restent à faire.

---

## 7. Licence et responsabilité

Licence **MIT** — voir [LICENSE](LICENSE). Copyright © 2026 Mostafa Karim Soussi (km1965).

Logiciel destiné à un usage professionnel sous la responsabilité de l'utilisateur. Aucune valeur réglementaire n'est inventée par le programme : toute donnée non justifiée est signalée. La licence MIT ne retire pas l'obligation de validation finale par un ingénieur structure compétent.
