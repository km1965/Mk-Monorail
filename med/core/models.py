"""Modeles de donnees MED (Pydantic v2).

Toutes les grandeurs non dimensionnees sont exprimees en unites SI :
    mm, N, MPa, kg, m (longueurs de poutre), kN (charges saisies par l'utilisateur).
"""

from __future__ import annotations

import hashlib
import json
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from med.core.enums import (
    AnchorType,
    BracketType,
    CombinationKind,
    ConcreteStandard,
    MonorailType,
    SupportKind,
)
from med.core.units import kn_to_n, m_to_mm


class SteelMaterial(BaseModel):
    """Nuance d'acier, modifiable et enregistrable en bibliotheque."""

    model_config = ConfigDict(extra="forbid")

    name: str
    fy: float = Field(..., gt=0, description="Limite d'elasticite [MPa]")
    fu: float = Field(..., gt=0, description="Resistance a la rupture [MPa]")
    E: float = Field(210000.0, gt=0, description="Module d'elasticite [MPa]")
    nu: float = Field(0.3, gt=0, lt=0.5)
    density: float = Field(7850.0, gt=0, description="Masse volumique [kg/m3]")
    thermal_expansion: float = Field(1.2e-5, gt=0, description="Coefficient [1/K]")
    gamma_m0: float = Field(1.0, gt=0, description="Coefficient partiel EN 1993")
    gamma_m1: float = Field(1.0, gt=0)
    source: str = "Donnees utilisateur"


class ConcreteMaterial(BaseModel):
    """Classe de beton et donnees de la zone d'ancrage."""

    model_config = ConfigDict(extra="forbid")

    name: str
    fck: float = Field(..., gt=0, description="Resistance caracteristique [MPa]")
    E: float = Field(30000.0, gt=0, description="Module d'elasticite [MPa]")
    density: float = Field(2500.0, gt=0, description="Masse volumique [kg/m3]")
    gamma_c: float = Field(1.5, gt=0)
    exposure_class: str = "A ce confirmer"
    cover_mm: float = Field(30.0, ge=0, description="Enrobage [mm]")
    cracked: bool = Field(True, description="Beton fissure en zone d'ancrage")
    design_code: ConcreteStandard = ConcreteStandard.EC2_ANNFRA
    design_code_source: str = "A confirmer contractuellement"
    source: str = "Donnees utilisateur"

    @field_validator("design_code", mode="before")
    @classmethod
    def _legacy_design_code(cls, value):
        """Accepte l'ancien libelle lors de la relecture de projets JSON."""
        if isinstance(value, str) and value.startswith("EC2 + annexe"):
            return ConcreteStandard.EC2_ANNFRA
        return value

    @property
    def fcd(self) -> float:
        """Resistance de calcul [MPa] (valeur derivee, non saisie)."""
        return self.fck / self.gamma_c


class ReinforcementMaterial(BaseModel):
    """Nuance d'armatures."""

    model_config = ConfigDict(extra="forbid")

    name: str
    fyk: float = Field(500.0, gt=0, description="Limite d'elasticite [MPa]")
    E: float = Field(200000.0, gt=0)
    gamma_s: float = Field(1.15, gt=0)
    source: str = "Donnees utilisateur"

    @property
    def fyd(self) -> float:
        return self.fyk / self.gamma_s


class Section(BaseModel):
    """Profilé métallique.

    Les proprietes d'un profile standard ne sont jamais presentees comme
    exactes sans source : `verified=False` imposera un statut degrade.
    """

    model_config = ConfigDict(extra="forbid")

    name: str
    family: str = "Personnalise"
    h_mm: float = Field(..., gt=0)
    b_mm: float = Field(..., gt=0)
    tw_mm: float = Field(..., gt=0)
    tf_mm: float = Field(..., gt=0)
    A_mm2: float = Field(..., gt=0)
    Iy_mm4: float = Field(..., gt=0, description="Inertie forte [mm4]")
    Iz_mm4: float = Field(..., gt=0, description="Inertie faible [mm4]")
    Wel_y_mm3: float = Field(..., gt=0)
    Wel_z_mm3: float = Field(..., gt=0)
    Wpl_y_mm3: float = Field(..., gt=0)
    Wpl_z_mm3: float = Field(..., gt=0)
    It_mm4: float = Field(0.0, ge=0, description="Constante de torsion [mm4]")
    Iw_mm6: float = Field(0.0, ge=0, description="Constante de gauchissement [mm6]")
    mass_kg_m: float = Field(..., gt=0)
    verified: bool = Field(False, description="Proprietes confirmees par un catalogue certifie")
    source: str = "Saisie utilisateur - a confirmer"

    @property
    def Av_mm2(self) -> float:
        """Aire de cisaillement approximative (ame seule), explicitee."""
        return max(self.h_mm - 2.0 * self.tf_mm, 0.0) * self.tw_mm


class Support(BaseModel):
    """Appui de la poutre."""

    model_config = ConfigDict(extra="forbid")

    index: int = Field(..., ge=1)
    x_m: float = Field(0.0, ge=0, description="Abscisse depuis l'extremite gauche [m]")
    kind: SupportKind = SupportKind.SIMPLE
    stiffness_kN_m: Optional[float] = Field(None, gt=0, description="Raideur si appui elastique")


class Bracket(BaseModel):
    """Console metallique fixee sur un poteau / voile."""

    model_config = ConfigDict(extra="forbid")

    id: str
    support_index: int = Field(1, ge=1)
    saillie_mm: float = Field(..., gt=0)
    hauteur_mm: float = Field(..., gt=0)
    largeur_mm: float = Field(..., gt=0)
    epaisseur_platine_mm: float = Field(..., gt=0)
    epaisseur_ame_mm: float = Field(..., gt=0)
    distance_charge_mm: float = Field(..., gt=0, description="Distance axe de charge / nu du poteau")
    type: BracketType = BracketType.SIMPLE
    nombre_boulons: int = Field(0, ge=0)
    diametre_boulon_mm: Optional[float] = None
    classe_boulon: str = "A confirmer"


class Geometry(BaseModel):
    """Geometrie du monorail et de ses supports."""

    model_config = ConfigDict(extra="forbid")

    monorail_type: MonorailType = MonorailType.PORTE
    spans_m: list[float] = Field(default_factory=lambda: [6.0], description="Longueurs de travées [m]")
    supports: list[Support] = Field(default_factory=list)
    hauteur_installation_m: float = Field(3.0, gt=0)
    niveau_poutre_m: float = Field(3.0, gt=0)
    poteau_largeur_mm: float = Field(300.0, gt=0)
    poteau_profondeur_mm: float = Field(300.0, gt=0)
    voile_epaisseur_mm: Optional[float] = Field(None, gt=0)
    torsion_restraintee_aux_appuis: bool = True
    brackets: list[Bracket] = Field(default_factory=list)

    @property
    def total_length_m(self) -> float:
        return sum(self.spans_m)

    @model_validator(mode="after")
    def _build_supports(self) -> "Geometry":
        if not self.supports:
            x = 0.0
            supports: list[Support] = []
            for i in range(len(self.spans_m) + 1):
                supports.append(Support(index=i + 1, x_m=x, kind=SupportKind.SIMPLE))
                if i < len(self.spans_m):
                    x += self.spans_m[i]
            self.supports = supports
        return self


class PermanentLoads(BaseModel):
    """Actions permanentes G."""

    model_config = ConfigDict(extra="forbid")

    poids_propre_poutre: bool = True
    poids_propre_consoles: bool = False
    equipements_fixes_kN: float = Field(0.0, ge=0)
    accessoires_kN: float = Field(0.0, ge=0)
    autres_kN: float = Field(0.0, ge=0)
    source: str = "Donnees utilisateur"


class VariableLoads(BaseModel):
    """Actions variables Q liees au palan et a la charge levee."""

    model_config = ConfigDict(extra="forbid")

    poids_palan_kN: float = Field(0.0, ge=0)
    poids_chariot_kN: float = Field(0.0, ge=0)
    charge_nominale_kN: float = Field(0.0, ge=0)
    charge_reelle_kN: float = Field(0.0, ge=0, description="Charge effectivement manutentionnee")
    nature_charge: str = "Pompe / moteur / piece"
    positions_m: list[float] = Field(default_factory=list, description="Positions du palan [m]")
    source: str = "Donnees utilisateur"


class DynamicLoadFactors(BaseModel):
    """Coefficients dynamiques : NEVER generes par le logiciel.

    Chaque coefficient est saisi sous la responsabilite de l'utilisateur, puis
    verifie et confirme (ou rejete) par le bureau de controle technique (BCT).
    `justifie` enregistre la justification fournie ; `bct_confirmation`
    enregistre le visa BCT (None = en attente). Tant que le visa n'est pas
    confirme, les verifications concernees restent NON VERIFIE.
    """

    model_config = ConfigDict(extra="forbid")

    levage: Optional[float] = Field(None, gt=0)
    demarrage: Optional[float] = Field(None, gt=0)
    freinage: Optional[float] = Field(None, gt=0)
    deplacement_chariot: Optional[float] = Field(None, gt=0)
    transversal: Optional[float] = Field(None, gt=0)
    longitudinal: Optional[float] = Field(None, gt=0)
    justifie: bool = Field(False, description="Justification fournie sous la responsabilite de l'utilisateur")
    bct_confirmation: Optional[bool] = Field(
        None, description="True = confirme par le BCT ; False = rejete par le BCT ; None = en attente"
    )
    bct_reference: str = Field("", description="Reference du visa ou rapport BCT")
    source: str = ""

    @property
    def vertical(self) -> Optional[float]:
        """Facteur vertical unique = maximum des facteurs fournis."""
        values = [v for v in (self.levage, self.demarrage, self.freinage, self.deplacement_chariot) if v is not None]
        return max(values) if values else None


class CombinationRule(BaseModel):
    """Regle de combinaison, modifiable selon l'annexe nationale."""

    model_config = ConfigDict(extra="forbid")

    kind: CombinationKind
    gamma_g: float = Field(1.35, gt=0)
    gamma_q: float = Field(1.5, gt=0)
    psi0: float = Field(0.0, ge=0)
    psi1: Optional[float] = Field(None, ge=0)
    psi2: Optional[float] = Field(None, ge=0)
    reference_key: str = "EN1990-6.4.3"
    confirmed: bool = Field(False, description="Coefficients confirmes pour le projet")
    note: str = ""


class RegulatorySettings(BaseModel):
    """Parametres regimelementaires configurables."""

    model_config = ConfigDict(extra="forbid")

    national_annex: str = "Maroc - annexe francaise"
    edition: str = "A confirmer contractuellement"
    territory: str = "Maroc"
    base_annex: str = "France"
    territorial_zones: dict[str, str] = Field(
        default_factory=lambda: {
            "sismicite": "",
            "vent": "",
            "neige": "",
            "temperature": "",
            "topographie": "",
        },
        description="Zones territoriales a fournir par le maitre d'ouvrage / le BCT",
    )
    zones_confirmed: bool = Field(False, description="Zones territoriales validees pour le projet")
    rules: list[CombinationRule] = Field(default_factory=list)
    notes: str = ""

    @model_validator(mode="after")
    def _default_rules(self) -> "RegulatorySettings":
        if not self.rules:
            self.rules = [
                CombinationRule(kind=CombinationKind.ELU_FONDAMENTALE, gamma_g=1.35, gamma_q=1.5, psi0=0.0),
                CombinationRule(kind=CombinationKind.ELS_CARACTERISTIQUE, gamma_g=1.0, gamma_q=1.0, psi0=0.0, psi1=1.0, psi2=1.0),
                CombinationRule(kind=CombinationKind.ELS_FREQUENTE, gamma_g=1.0, gamma_q=1.0, psi0=0.0, psi1=None, psi2=None),
                CombinationRule(kind=CombinationKind.ELS_QUASI_PERMANENTE, gamma_g=1.0, gamma_q=1.0, psi0=0.0, psi2=None),
            ]
        return self


class LimitState(BaseModel):
    """Limites de deformation (a justifier par le projet)."""

    model_config = ConfigDict(extra="forbid")

    deflection_span_ratio: Optional[float] = Field(None, gt=0, description="Limite L/x")
    deflection_absolute_mm: Optional[float] = Field(None, gt=0)
    source: str = ""


class ProjectMetadata(BaseModel):
    """Page de garde et identification du projet."""

    model_config = ConfigDict(extra="forbid")

    name: str = "Nouveau projet monorail"
    reference: str = "A renseigner"
    client: str = "A renseigner"
    design_office: str = "A renseigner"
    date: str = "A renseigner"
    version: str = "v0.1"
    engineer: str = "A renseigner"


class ColumnData(BaseModel):
    """Poteau en beton arme et sollicitations existantes."""

    model_config = ConfigDict(extra="forbid")

    largeur_mm: float = Field(300.0, gt=0)
    profondeur_mm: float = Field(300.0, gt=0)
    hauteur_m: float = Field(3.0, gt=0)
    nombre_barres: int = Field(4, ge=0)
    diametre_barre_mm: float = Field(16.0, gt=0)
    diametre_cadre_mm: float = Field(8.0, gt=0)
    espacement_cadres_mm: float = Field(150.0, gt=0)
    N_existant_kN: float = Field(0.0, description="Effort normal preexistant, compression positive")
    M_existant_kNm: float = Field(0.0)
    V_existant_kN: float = Field(0.0)

    @property
    def As_mm2(self) -> float:
        import math

        return self.nombre_barres * math.pi * self.diametre_barre_mm**2 / 4.0


class AnchorageData(BaseModel):
    """Donnees d'un systeme d'ancrage (certificats obligationnels)."""

    model_config = ConfigDict(extra="forbid")

    type: AnchorType = AnchorType.MECANIQUE
    nombre: int = Field(0, ge=0)
    diametre_mm: Optional[float] = Field(None, gt=0)
    profondeur_ancrage_mm: Optional[float] = Field(None, gt=0)
    entraxe_horizontal_mm: Optional[float] = Field(None, gt=0)
    entraxe_vertical_mm: Optional[float] = Field(None, gt=0)
    distance_bord_mm: Optional[float] = Field(None, gt=0)
    platine_epaisseur_mm: Optional[float] = Field(None, gt=0)
    certified_data_available: bool = Field(False, description="Fiche technique certifiee du systeme disponible")
    certificate_reference: str = ""


class MonorailProject(BaseModel):
    """Projet MED complet, sérialisable en SQLite / JSON."""

    model_config = ConfigDict(extra="forbid")

    metadata: ProjectMetadata = Field(default_factory=ProjectMetadata)
    geometry: Geometry = Field(default_factory=Geometry)
    steel: SteelMaterial = Field(default_factory=lambda: SteelMaterial(name="S355", fy=355.0, fu=470.0, source="Nuance courante - a confirmer"))
    concrete: ConcreteMaterial = Field(default_factory=lambda: ConcreteMaterial(name="C30/37", fck=30.0))
    reinforcement: ReinforcementMaterial = Field(default_factory=lambda: ReinforcementMaterial(name="B500B"))
    section: Section
    permanent: PermanentLoads = Field(default_factory=PermanentLoads)
    variable: VariableLoads = Field(default_factory=VariableLoads)
    dynamic: DynamicLoadFactors = Field(default_factory=DynamicLoadFactors)
    regulatory: RegulatorySettings = Field(default_factory=RegulatorySettings)
    limits: LimitState = Field(default_factory=LimitState)
    column: ColumnData = Field(default_factory=ColumnData)
    anchorage: AnchorageData = Field(default_factory=AnchorageData)
    notes: str = ""

    def digest(self) -> str:
        """Empreinte SHA256 du projet pour tracabilite des calculs."""
        payload = json.dumps(self.model_dump(mode="json"), sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def default_section() -> Section:
    """Section neutre : geometrie saisie, proprietes non certifiees."""
    return Section(
        name="IPE 300 (proprietes a confirmer)",
        family="IPE",
        h_mm=300.0,
        b_mm=150.0,
        tw_mm=7.1,
        tf_mm=10.7,
        A_mm2=5380.0,
        Iy_mm4=83560000.0,
        Iz_mm4=8030000.0,
        Wel_y_mm3=557000.0,
        Wel_z_mm3=107000.0,
        Wpl_y_mm3=627000.0,
        Wpl_z_mm3=163000.0,
        It_mm4=170000.0,
        Iw_mm6=0.0,
        mass_kg_m=42.2,
        verified=False,
        source="Valeurs indicatives - importer un catalogue certifie",
    )


def quantities_from_geometry(project: MonorailProject) -> dict[str, float]:
    """Quelques conversions utiles pour les formulaires et rapports."""
    return {
        "longueur_totale_m": project.geometry.total_length_m,
        "longueur_totale_mm": m_to_mm(project.geometry.total_length_m),
        "charge_palan_N": kn_to_n(
            project.variable.poids_palan_kN
            + project.variable.poids_chariot_kN
            + max(project.variable.charge_nominale_kN, project.variable.charge_reelle_kN)
        ),
    }
