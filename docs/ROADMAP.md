# Feuille de route MED

Légende : ✅ livré et testé · 🔶 implémenté mais partiel/non certifié · ⬜ à développer.

## Décisions métier de l'utilisateur (cadrage)

Ces décisions sont des **données d'entrée et des responsabilités**, pas des hypothèses prises par MED :

1. **Catalogues** : l'utilisateur fournit les fiches catalogue. MED n'invente aucune propriété de profilé. L'import CSV existe déjà ; le passage à `verified=True` est une confirmation explicite de l'utilisateur, avec source renseignée.
2. **Maroc / annexes** : le Maroc suit la normalisation française (annexes régionales France) comme base. Seules les **zones territoriales** — sismicité, vent, neige, température et **topographie** — et tout ce qui en découle sont à fournir puis à confirmer pour le site. Champs correspondants : `RegulatorySettings.territory`, `base_annex`, `territorial_zones`, `zones_confirmed`. Les **MO et BCT marocains exigent désormais les Eurocodes** (EC 0 / EC 1 / EC 2 / EC 3), et non plus le BAEL ni les anciennes normes **CM** de charpente métallique.
3. **Coefficients dynamiques** : l'utilisateur est responsable de leurs valeurs et de leur justification. Le **BCT** (bureau de contrôle technique) vérifie et confirme ou rejette (`DynamicLoadFactors.bct_confirmation` = `True` / `False` / en attente). Sans visa BCT confirmé, aucune vérification acier n'est `CONFORME`.
4. **Béton** : **EC 2 / EN 1992-1-1 — Calcul des structures en béton armé — annexes régionales France** est la référence principale et suffisante pour la demande de base. Il constitue l'évolution européenne des règles françaises type BAEL : le vérifier selon EC 2 revient à appliquer cet héritage avec les évolutions Eurocodes. **BAEL 91 modifié 99** n'est donc pas un calcul parallèle à refaire par défaut ; il reste sélectionnable uniquement pour un cas contractuel ou un ouvrage existant qui l'impose explicitement. Ses règles n'étant pas implémentées dans MED, ce choix produit des vérifications `NON VÉRIFIÉ` et un avertissement, jamais une conformité revendiquée.
   - ⚠️ L'équivalence est **conceptuelle**, pas clause par clause : coefficients partiels, combinaisons EN 1990 et dispositions constructives peuvent différer. MED ne déclare jamais « conforme BAEL » à partir d'un calcul EC 2 sans confirmation du bureau d'études.
5. **Charpente métallique** : **EC 3 / EN 1993-1-1** (et EN 1993-6 pour les chemins de roulement) est le référentiel exigé au Maroc. Les anciennes **normes CM** de charpente métallique sont historiques : aucune implémentation parallèle n'est prévue dans MED, sauf demande contractuelle explicite pour un ouvrage existant.

> Le registre des références est dans `med/core/codes.py`. Toute référence non vérifiée est signalée `[texte integral non verifie]`.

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
- ✅ Visa BCT intégré : `bct_confirmation` conditionne le passage à `CONFORME` des vérifications acier.
- ✅ Territoire et zones : avertissement si le Maroc est déclaré sans zones sismique/vent/neige/température/topographie confirmées.
- ✅ Norme béton sélectionnable : EC 2 + annexes régionales France (par défaut) ou BAEL 91 modifié 99 (déclaratif, `NON VÉRIFIÉ`).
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
1. **Catalogues fournis par l'utilisateur** : import des fiches réelles et activation documentée de `verified=True` sans valeur inventée.
2. **Zones territoriales Maroc** : formulaire dédié (sismicité, vent, neige, température, topographie) et arrêté/confirmation BCT ; dérivation explicitée des paramètres qui en dépendent.
3. **BAEL 91 modifié 99 (uniquement si imposé contractuellement)** : aucune implémentation parallèle prévue par défaut ; EC 2 + annexes régionales France couvre le besoin de base. Si un projet exige le BAEL, fournir les textes et définir les écarts à traiter ; le statut `NON VÉRIFIÉ` est maintenu jusque-là.
4. Module d'ancrage certifié : saisie des résistances ETA et vérification complète EN 1992-4.
5. Calcul détaillé des assemblages boulonnés/soudés (EN 1993-1-8) avec tests.
6. Classes de section 1–4 et voilement local (EN 1993-1-5), déversement.
7. Module EN 1993-6 avec contrôle de domaine d'application.
8. Vues transversale, en plan et 3D simplifiée.
9. Interface de saisie tabulaire (pandas) pour travées/consoles multiples.
10. Installation MSI / code signing de l'exécutable.

> Chaque nouvelle fonctionnalité devra conserver le principe : **aucune vérification manquante n'est conforme**.
