"""Enumerations utilisees dans tout le logiciel MED."""

from __future__ import annotations

from enum import Enum


class VerificationStatus(str, Enum):
    """Statut obligatoire de toute verification.

    Une verification absente n'est JAMAIS consideree comme conforme.
    """

    CONFORME = "CONFORME"
    NON_CONFORME = "NON CONFORME"
    NON_VERIFIE = "NON VERIFIE"
    DONNEES_INSUFFISANTES = "DONNEES INSUFFISANTES"


class MonorailType(str, Enum):
    SUSPENDU = "Suspendu"
    PORTE = "Porte sur consoles"


class SupportKind(str, Enum):
    SIMPLE = "Appui simple"
    ENCASTRE = "Encastrement"
    ELASTIQUE = "Appui elastique"


class BracketType(str, Enum):
    SIMPLE = "Console simple"
    TRIANGULEE = "Console triangulee"
    GOUSSET = "Console avec gousset"


class AnchorType(str, Enum):
    SCELLEE = "Tige scellee"
    MECANIQUE = "Ancrage mecanique"
    CHIMIQUE = "Ancrage chimique"
    PREINSTALLEE = "Ancrage preinstalle"


class ConcreteStandard(str, Enum):
    """Regles de calcul du beton retenues contractuellement."""

    EC2_ANNFRA = "EC 2 + annexes régionales France"
    BAEL91_MOD99 = "BAEL 91 modifie 99"


class CombinationKind(str, Enum):
    ELU_FONDAMENTALE = "ELU fondamentale"
    ELS_CARACTERISTIQUE = "ELS caracteristique"
    ELS_FREQUENTE = "ELS frequente"
    ELS_QUASI_PERMANENTE = "ELS quasi permanente"
    ACCIDENTELLE = "Situation accidentelle"
