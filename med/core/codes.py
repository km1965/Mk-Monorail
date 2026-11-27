"""Registre reglementaire explicite.

REGLE IMPERATIVE : aucune reference n'est inventee. Seules les references
declarees ici peuvent etre citees dans une verification. Lorsque le texte
integral d'une norme n'est pas disponible, le champ `full_text_available`
est False et la verification doit le signaler.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RegulatoryReference:
    code: str
    title: str
    scope: str
    clause: str
    equation: str = ""
    full_text_available: bool = False
    note: str = ""


REFERENCE_REGISTRY: dict[str, RegulatoryReference] = {
    "EN1990-6.4.3": RegulatoryReference(
        code="EN 1990",
        title="Eurocode 0 - Bases de calcul des structures",
        scope="Combinaisons d'actions, situations de projet courantes",
        clause="6.4.3",
        equation="(6.10)",
        note="Coefficients a confirmer selon l'annexe nationale du projet.",
    ),
    "EN1991-1-1": RegulatoryReference(
        code="EN 1991-1-1",
        title="Eurocode 1 - Poids propres, charges imposees",
        scope="Actions permanentes et charges d'exploitation",
        clause="A1 / 6",
        note="Domaine d'application a verifier pour chaque action.",
    ),
    "EN1991-3": RegulatoryReference(
        code="EN 1991-3",
        title="Eurocode 1 - Actions induites par appareils de levage et machines",
        scope="Actions dynamiques des appareils de levage",
        clause="2 / 4",
        note="Les coefficients doivent provenir des caracteristiques reelles de l'appareil.",
    ),
    "EN1993-1-1-6.2.5": RegulatoryReference(
        code="EN 1993-1-1",
        title="Eurocode 3 - Regles generales et regles pour les batiments",
        scope="Resistance des sections en acier",
        clause="6.2.5",
        equation="(6.12)",
        note="Referentiel metallique exige au Maroc par les MO/BCT. M_Rd = W_el * fy / gamma_M0 pour une section de classe 1/2.",
    ),
    "EN1993-1-1-6.2.6": RegulatoryReference(
        code="EN 1993-1-1",
        title="Eurocode 3 - Regles generales et regles pour les batiments",
        scope="Resistance au cisaillement",
        clause="6.2.6",
        equation="(6.18)",
        note="V_Rd = Av * fy / (sqrt(3) * gamma_M0).",
    ),
    "EN1993-1-1-6.2.8": RegulatoryReference(
        code="EN 1993-1-1",
        title="Eurocode 3 - Regles generales et regles pour les batiments",
        scope="Interaction flexion-cisaillement",
        clause="6.2.8",
        equation="(6.27)",
        note="A appliquer lorsque V_Ed > 0.5 V_Rd.",
    ),
    "EN1993-1-5": RegulatoryReference(
        code="EN 1993-1-5",
        title="Eurocode 3 - Elements de plaque",
        scope="Voilement local, classes de section, Resistance transversale",
        clause="2 / 4 / 6",
        note="Verifications locales distinctes des verifications globales.",
    ),
    "EN1993-1-8": RegulatoryReference(
        code="EN 1993-1-8",
        title="Eurocode 3 - Calcul des assemblages",
        scope="Boulons, soudures, platines",
        clause="3 / 4",
        note="A n'utiliser que pour les assemblages metal metal.",
    ),
    "EN1993-6": RegulatoryReference(
        code="EN 1993-6",
        title="Eurocode 3 - Chemins de roulement",
        scope="Chemins de roulement (domaines 1 a 5 non couverts par EN 1993-1-1)",
        clause="—",
        note="Verifier le domaine d'application avant toute utilisation.",
    ),
    "EN1992-1-1": RegulatoryReference(
        code="EN 1992-1-1",
        title="Eurocode 2 - Calcul des structures en beton arme - Regles generales et regles pour les batiments",
        scope="Poteaux en beton arme, flexion composée, cisaillement ; annexes regionales francaises",
        clause="5 / 6",
        note="Reference principale de la demande de base : evolution europeenne des regles francaises type BAEL. Verifications locales au droit de la fixation non couvertes automatiquement.",
    ),
    "EN1992-4": RegulatoryReference(
        code="EN 1992-4",
        title="Eurocode 2 - Calcul des fixations pour beton",
        scope="Ancrages dans le beton (acier, cones, bords, groupe)",
        clause="4 / 5 / 6 / 7",
        note="Necessite les caracteristiques certifiees du systeme d'ancrage retenu.",
    ),
    "EN13001": RegulatoryReference(
        code="EN 13001",
        title="Appareils de levage - Conception generale",
        scope="Appareils de levage, lorsque applicable",
        clause="—",
        note="A utiliser uniquement si le domaine d'application est confirme.",
    ),
    "NA_FR": RegulatoryReference(
        code="Annexes nationales francaises (Eurocodes)",
        title="Annexes regionales francaises aux Eurocodes",
        scope="Valeurs regionales des parametres Eurocodes (EC 0 a EC 8)",
        clause="—",
        note="Base declarative pour le Maroc sous reserve des zones territoriales. Texte integral non verifie.",
    ),
    "MAROC_ZONES": RegulatoryReference(
        code="Donnees territoriales Maroc (a fournir)",
        title="Zones sismique, de vent, de neige, de temperature et topographie du site",
        scope="Parametres locaux a fournir par le maitre d'ouvrage ou le BCT",
        clause="—",
        note="Aucune valeur n'est generee par MED. Texte integral non verifie.",
    ),
    "RPS2011": RegulatoryReference(
        code="RPS 2011 (a confirmer)",
        title="Regles parasismiques applicables au Maroc",
        scope="Zonage sismique et regles associees, sous reserve de confirmation contractuelle",
        clause="—",
        note="Reference a confirmer avec le maitre d'ouvrage / le BCT. Texte integral non verifie.",
    ),
    "BAEL91": RegulatoryReference(
        code="BAEL 91 modifie 99",
        title="Regles techniques de conception et de calcul des ouvrages et constructions en beton arme",
        scope="Calcul des poteaux en beton arme selon les regles francaises anterieures aux Eurocodes",
        clause="—",
        note="Reference historique, a n'utiliser que si imposee contractuellement ; EC 2 + annexes regionales France en est l'evolution europeenne pour la demande de base. Regles BAEL non implementees : NON VERIFIE. Texte integral non verifie.",
    ),
    "CM_HISTORIQUE": RegulatoryReference(
        code="Regles CM - charpente metallique (historique)",
        title="Regles francaises de calcul des structures metalliques anterieures aux Eurocodes",
        scope="Charpente metallique : reference historique, plus exigee par les MO/BCT marocains",
        clause="—",
        note="Reference historique non implementee dans MED. Le referentiel applique est EC 3 / EN 1993-1-1 (et EN 1993-6 pour les chemins de roulement). Texte integral non verifie.",
    ),
    "FEM": RegulatoryReference(
        code="FEM 1.001",
        title="Regles pour la conception des appareils de manutention",
        scope="Recommandations techniques appareils de levage",
        clause="—",
        note="Reference indicative, a confirmer contractuellement.",
    ),
}


def reference(key: str) -> RegulatoryReference:
    """Retourne une reference connue ou une reference explicitement non verifiee."""
    if key in REFERENCE_REGISTRY:
        return REFERENCE_REGISTRY[key]
    return RegulatoryReference(
        code=key,
        title="REFERENCE NON VERIFIEE",
        scope="Reference non declaree dans le registre MED",
        clause="—",
        full_text_available=False,
        note="Ne pas utiliser comme justification reglementaire.",
    )


def reference_label(key: str) -> str:
    ref = reference(key)
    label = f"{ref.code}"
    if ref.clause != "—":
        label += f" §{ref.clause}"
    if ref.equation:
        label += f" eq. {ref.equation}"
    if not ref.full_text_available:
        label += " [texte integral non verifie]"
    return label
