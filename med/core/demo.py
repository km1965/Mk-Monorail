"""Projet de demonstration.

Toutes les valeurs non normatives sont explicitement declarees comme
hypotheses de demonstration fournies par l'utilisateur. Le logiciel ne les
presente jamais comme des valeurs certifiees.
"""

from __future__ import annotations

from med.core.enums import AnchorType, BracketType, CombinationKind, MonorailType
from med.core.models import (
    AnchorageData,
    Bracket,
    ColumnData,
    CombinationRule,
    ConcreteMaterial,
    DynamicLoadFactors,
    Geometry,
    LimitState,
    MonorailProject,
    PermanentLoads,
    ProjectMetadata,
    RegulatorySettings,
    ReinforcementMaterial,
    SteelMaterial,
    VariableLoads,
)
from med.libraries.sections import SECTIONS

DEMO_NOTE = "Hypotheses de demonstration fournies par l'utilisateur - a confirmer par le bureau d'etudes."


def demo_project() -> MonorailProject:
    """Projet type : 2 travées de 6 m, 3 consoles, palan mobile."""
    return MonorailProject(
        metadata=ProjectMetadata(
            name="Local technique - station de pompage",
            reference="DEMO-MED-001",
            client="Client de demonstration",
            design_office="Bureau d'etudes structures",
            date="2026-11-27",
            version="v0.1",
            engineer="Ingenieur structures",
        ),
        geometry=Geometry(
            monorail_type=MonorailType.PORTE,
            spans_m=[6.0, 6.0],
            hauteur_installation_m=3.0,
            niveau_poutre_m=3.0,
            poteau_largeur_mm=300.0,
            poteau_profondeur_mm=300.0,
            brackets=[
                Bracket(
                    id="C1", support_index=1, saillie_mm=450, hauteur_mm=300, largeur_mm=200,
                    epaisseur_platine_mm=16, epaisseur_ame_mm=12, distance_charge_mm=500,
                    type=BracketType.TRIANGULEE, nombre_boulons=4, diametre_boulon_mm=16,
                    classe_boulon="8.8",
                ),
                Bracket(
                    id="C2", support_index=2, saillie_mm=450, hauteur_mm=300, largeur_mm=200,
                    epaisseur_platine_mm=16, epaisseur_ame_mm=12, distance_charge_mm=500,
                    type=BracketType.TRIANGULEE, nombre_boulons=4, diametre_boulon_mm=16,
                    classe_boulon="8.8",
                ),
                Bracket(
                    id="C3", support_index=3, saillie_mm=450, hauteur_mm=300, largeur_mm=200,
                    epaisseur_platine_mm=16, epaisseur_ame_mm=12, distance_charge_mm=500,
                    type=BracketType.TRIANGULEE, nombre_boulons=4, diametre_boulon_mm=16,
                    classe_boulon="8.8",
                ),
            ],
        ),
        steel=SteelMaterial(name="S355", fy=355.0, fu=470.0, source=DEMO_NOTE),
        concrete=ConcreteMaterial(name="C30/37", fck=30.0, source=DEMO_NOTE, cracked=True),
        reinforcement=ReinforcementMaterial(name="B500B", fyk=500.0, source=DEMO_NOTE),
        section=SECTIONS["IPE 300"].model_copy(deep=True),
        permanent=PermanentLoads(
            poids_propre_poutre=True, equipements_fixes_kN=1.0, accessoires_kN=0.5, source=DEMO_NOTE
        ),
        variable=VariableLoads(
            poids_palan_kN=2.5,
            poids_chariot_kN=0.8,
            charge_nominale_kN=10.0,
            charge_reelle_kN=8.0,
            nature_charge="Pompe de transfert",
            positions_m=[],
            source=DEMO_NOTE,
        ),
        dynamic=DynamicLoadFactors(
            levage=1.2,
            demarrage=1.1,
            freinage=1.1,
            deplacement_chariot=1.0,
            transversal=0.1,
            longitudinal=0.05,
            justifie=True,
            bct_confirmation=None,
            bct_reference="",
            source=DEMO_NOTE,
        ),
        regulatory=RegulatorySettings(
            national_annex="Maroc - annexe francaise",
            edition="A confirmer contractuellement",
            territory="Maroc",
            base_annex="France",
            zones_confirmed=False,
            rules=[
                CombinationRule(kind=CombinationKind.ELU_FONDAMENTALE, gamma_g=1.35, gamma_q=1.5, psi0=0.0, confirmed=True, note=DEMO_NOTE),
                CombinationRule(kind=CombinationKind.ELS_CARACTERISTIQUE, gamma_g=1.0, gamma_q=1.0, psi0=0.0, psi1=1.0, psi2=1.0, confirmed=True, note=DEMO_NOTE),
                CombinationRule(kind=CombinationKind.ELS_FREQUENTE, gamma_g=1.0, gamma_q=1.0, psi0=0.0, psi1=0.9, psi2=0.9, confirmed=False, note="psi non confirme - combinaison non verifiee"),
                CombinationRule(kind=CombinationKind.ELS_QUASI_PERMANENTE, gamma_g=1.0, gamma_q=1.0, psi0=0.0, psi2=0.5, confirmed=False, note="psi non confirme - combinaison non verifiee"),
            ],
        ),
        limits=LimitState(deflection_span_ratio=500.0, source=DEMO_NOTE),
        column=ColumnData(
            largeur_mm=300, profondeur_mm=300, hauteur_m=3.0,
            nombre_barres=4, diametre_barre_mm=16, diametre_cadre_mm=8,
            espacement_cadres_mm=150, N_existant_kN=250, M_existant_kNm=0, V_existant_kN=0,
        ),
        anchorage=AnchorageData(
            type=AnchorType.MECANIQUE,
            nombre=4,
            diametre_mm=16.0,
            profondeur_ancrage_mm=120.0,
            entraxe_horizontal_mm=100.0,
            entraxe_vertical_mm=100.0,
            distance_bord_mm=80.0,
            platine_epaisseur_mm=16.0,
            certified_data_available=False,
            certificate_reference="",
        ),
        notes=DEMO_NOTE,
    )
