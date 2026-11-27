# Feuille de route MED

Légende : ✅ livré et testé · 🔶 implémenté mais partiel/non certifié · ⬜ à développer.

## Phase 1 — Architecture ✅
- Arborescence modulaire, modèle de données Pydantic, registre normatif, statuts de vérification.
- Documentation d'architecture, convention de signes, stratégie de traçabilité.
- Environnement Python 3.12 (compatible 3.10–3.14) et dépendances installées.

## Phase 2 — Interface graphique ✅
- Menus français, barre d'outils, splitter 3 zones.
- Tableau de bord, arborescence, panneau de propriétés contextuel.
- Barre d'état avec avertissements et statut global.
- Vue du modèle avec déplacement interactif du palan.

## Phase 3 — Modélisation ✅
- Travées, appuis, consoles, poteaux, charges, matériaux, profilés.
- Bibliothèques et import CSV de catalogues.
- Validation Pydantic et empreinte SHA256 du projet.

## Phase 4 — Moteur de calcul 🔶
- ✅ Poutre EF 2D : N, V, M, T, flèche, rotations, réactions ; cas analytiques validés.
- ✅ Combinaisons ELU/ELS configurables, coefficients confirmés explicitement.
- ✅ Enveloppe mobile + raffinement par optimisation bornée.
- ✅ Flexion, cisaillement, interaction, flèche (limites saisies).
- 🔶 Consoles : efforts + flexion/cisaillement simplifiés ; plaques/raidisseurs = DONNÉES INSUFFISANTES.
- 🔶 Assemblages : déclaration des données ; calcul détaillé boulons/soudures = NON VÉRIFIÉ.
- 🔶 Ancrages : vérification acier simplifiée ; résistances beton = DONNÉES INSUFFISANTES sans ETA.
- 🔶 Poteau BA : interaction N-M simplifiée ; second ordre et zone locale = NON VÉRIFIÉ/INSUFFISANT.

## Phase 5 — Visualisation ✅
- Schéma longitudinal, diagrammes N/V/M/T/déformée, enveloppe.
- Export PNG/PDF.

## Phase 6 — Rapports ✅
- DOCX : page de garde, sommaire à champ, 10 chapitres, annexes, en-têtes/pieds de page.
- XLSX : 15 feuilles, cellules d'entrée, résultats Python, formules Excel et colonnes d'écart.

## Phase 7 — Validation 🔶
- ✅ Tests unitaires du solveur (analytique), combinaisons, moteur, exports, SQLite.
- ✅ Test de démarrage de l'interface PySide6 en mode hors écran (21 tests au total).
- ⬜ Campagne de comparaison systématique avec notes de calcul de référence validées.
- ⬜ Revue indépendante des formules et des références normatives.

## Phase 8 — Version exécutable 🔶
- ✅ Spec PyInstaller (`med.spec`) et build Windows généré dans `dist/MED/`.
- ✅ Test de démarrage de l'exécutable en mode hors écran.
- ⬜ Build signé (code signing) et test sur poste vierge.
- ⬜ Installation MSI / programme d'installation.

## Priorités suivantes proposées
1. Calcul détaillé des assemblages boulonnés/soudés (EN 1993-1-8) avec tests.
2. Modèle d'ancrage certifié : saisie des résistances ETA et vérification complète EN 1992-4.
3. Classes de section 1–4 et voilement local (EN 1993-1-5), déversement.
4. Vues transversale, en plan et 3D simplifiée.
5. Module EN 1993-6 avec contrôle de domaine d'application.
6. Gestion avancée des annexes nationales (Maroc) et éditions contractuelles.
7. Interface de saisie tabulaire (pandas) pour travées/consoles multiples.
8. Exécutable PyInstaller + installation MSI.

> Chaque nouvelle fonctionnalité devra conserver le principe : **aucune vérification manquante n'est conforme**.
