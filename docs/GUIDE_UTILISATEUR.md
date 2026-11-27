# Guide utilisateur — MONORAIL ENGINEERING DESIGN (MED) v0.1

## 0. Avertissement

MED est un outil d'aide au calcul pour bureau d'études. **La validation d'un ingénieur structure compétent est obligatoire** avant toute exécution. Les statuts `NON VÉRIFIÉ` et `DONNÉES INSUFFISANTES` ne constituent pas des justifications.

## 1. Démarrage

```powershell
.\.venv\Scripts\python.exe run_med.py
```

Un projet de démonstration est chargé : 2 travées de 6 m, 3 consoles, palan de 10 kN. Ses hypothèses sont explicitement marquées comme « à confirmer ».

## 2. Présentation de l'écran

```
┌──────────────────────────────────────────────────────────────┐
│ Menu : Fichier | Bibliothèques | Calcul | Résultats | Rapports | Aide │
├──────────────┬─────────────────────────────────┬──────────────┤
│ Arborescence │ Tableau de bord / Modèle /      │ Propriétés   │
│ (gauche)     │ Diagrammes / Enveloppes /       │ (droite)     │
│              │ Synthèse                        │              │
├──────────────┴─────────────────────────────────┴──────────────┤
│ Barre d'état : messages, avertissements, statut global        │
└──────────────────────────────────────────────────────────────┘
```

## 3. Menu Fichier

| Commande | Effet |
|---|---|
| Nouveau projet | Réinitialise le projet (confirmation si modifications non enregistrées) |
| Ouvrir projet | Liste les projets SQLite et charge la sélection |
| Enregistrer | Crée ou met à jour le projet dans SQLite |
| Enregistrer sous | Renomme et crée une nouvelle entrée |
| Exporter / Importer JSON | Format d'échange complet et réimportable |
| Quitter | Fermeture avec confirmation si nécessaire |

## 4. Édition des données

Cliquer un élément dans l'arborescence ; le panneau droit affiche ses propriétés.

- **Projet** : identification (nom, référence, client, bureau d'études, ingénieur), notes.
- **Géométrie** : travées, niveau de poutre, dimensions des poteaux. Ajouter plusieurs travées se fait dans le modèle Pydantic / JSON ; l'interface de saisie tabulaire arrive en phase suivante.
- **Matériaux** : fy, E, fck, enrobage, béton fissuré ou non.
- **Profilé** : h, b, tw, tf, A, Iy, Iz, Wel, It, masse. La source et le caractère certifié sont affichés. Un profilé non certifié impose le statut `NON VÉRIFIÉ`.
- **Charges** : poids du palan, du chariot, charge nominale/réelle, équipements, coefficients dynamiques.
- **Combinaisons** : gamma_G, gamma_Q, psi1/psi2, confirmation des coefficients, limite L/x.
- **Consoles** : saillie, hauteur, largeur, épaisseurs, distance de charge.
- **Ancrages** : nombre, diamètre, profondeur, entraxes, distance au bord, fiche certifiée.
- **Poteau BA** : section, armatures, sollicitations préexistantes.

Après modification, le message « Données modifiées — relancer le calcul (F5) » apparaît.

## 5. Calcul et déplacement du palan

1. Onglet **Modèle** : déplacer le curseur *Position du palan*. La vue se met à jour immédiatement.
2. **F5** ou *Calcul → Exécuter le calcul* :
   - construction des cas de charge pour chaque position,
   - recherche de la position critique (échantillonnage + raffinement),
   - calcul des vérifications,
   - affichage automatique de l'onglet *Synthèse*.
3. Onglet **Diagrammes** : N(x), V(x), M(x), T(x), déformée ELS.
4. Onglet **Enveloppes** : évolution des sollicitations selon la position du palan.

## 6. Comprendre les statuts

| Statut | Signification |
|---|---|
| `CONFORME` | Toutes les données nécessaires sont renseignées, confirmées, et le taux ≤ 1 |
| `NON CONFORME` | Le taux de travail dépasse 1 |
| `NON VÉRIFIÉ` | Données présentes mais non confirmées (profilé non certifié, coefficients dynamiques non justifiés, calcul partiel) |
| `DONNÉES INSUFFISANTES` | Donnée indispensable absente (limite de flèche, fiche d'ancrage, disposition de raidisseurs…) |

Le statut global est le plus défavorable des statuts particuliers.

## 7. Bibliothèques

*Bibliothèques → Matériaux et profilés* : consultation des nuances et profilés, sélection d'un profilé appliqué au projet.

*Bibliothèques → Importer un catalogue CSV* : le fichier doit utiliser les en-têtes définis dans `med/libraries/sections.py` (`name;family;h_mm;...;source`). Les profilés importés restent **non certifiés** ; la confirmation relève de l'ingénieur.

## 8. Paramètres

*Calcul → Paramètres* permet de :
- fixer l'annexe nationale et l'édition contractuelle des normes,
- confirmer les coefficients `gamma_G` / `gamma_Q`,
- déclarer les coefficients dynamiques justifiés,
- confirmer la certification du profilé,
- renseigner la limite de flèche L/x.

## 9. Rapports

| Export | Contenu |
|---|---|
| Rapport Word DOCX | Page de garde, sommaire à mettre à jour dans Word, 10 chapitres, annexes (tableaux, diagrammes, tracabilité) |
| Classeur XLSX | 15 feuilles ; cellules jaunes = entrées, bleues = résultats Python ; formules Excel et colonnes d'écart |
| Graphiques PNG/PDF | Modèle, diagrammes, enveloppe |

Dans Word : clic droit sur le sommaire → **Mettre à jour le champ**.

## 10. Bonnes pratiques

- Toujours importer une fiche fabricant pour les profilés utilisés en calcul définitif.
- Ne jamais cocher « coefficients dynamiques justifiés » sans document source (EN 1991-3, EN 13001, FEM ou fiche constructeur).
- Pour les ancrages, fournir l'ETA/ATE du système : sans elle, la vérification reste impossible.
- Archiver les projets avec *Fichier → Enregistrer* et exporter un JSON pour chaque version de calcul.
- Relire systématiquement les avertissements de la barre d'état et de l'onglet Synthèse.
