"""Bibliotheque de profiles metalliques et import CSV/Excel.

IMPORTANT : les profiles precharges sont marques `verified=False` et
`source="Valeurs de catalogue usuelles..."`. Le logiciel ne les presentera
jamais comme des valeurs certifiees : importer la fiche du fabricant pour
les verrouiller (`verified=True`).
"""

from __future__ import annotations

import csv
from pathlib import Path

from med.core.models import Section

_CATALOG_SOURCE = "Valeurs de catalogue usuelles - NON certifiees, a confirmer"

# h, b, tw, tf, A, Iy, Iz, Wel_y, Wel_z, Wpl_y, Wpl_z, It, Iw, masse
_IPE_ROWS: dict[str, tuple[float, ...]] = {
    "IPE 200": (200, 100, 5.6, 8.5, 2840, 19.4e6, 1.42e6, 194e3, 28.4e3, 220e3, 43.5e3, 55e3, 0, 22.3),
    "IPE 240": (240, 120, 6.2, 9.8, 3910, 39.2e6, 2.84e6, 327e3, 47.3e3, 366e3, 72.3e3, 97e3, 0, 30.7),
    "IPE 270": (270, 135, 6.6, 10.2, 4590, 57.0e6, 4.19e6, 422e3, 62.0e3, 469e3, 95.0e3, 140e3, 0, 36.1),
    "IPE 300": (300, 150, 7.1, 10.7, 5380, 83.6e6, 8.03e6, 557e3, 107e3, 627e3, 163e3, 170e3, 0, 42.2),
    "IPE 330": (330, 160, 7.5, 11.5, 6260, 117.7e6, 10.5e6, 713e3, 131e3, 799e3, 200e3, 260e3, 0, 49.1),
    "IPE 360": (360, 170, 8.0, 12.7, 7270, 162.6e6, 14.3e6, 903e3, 168e3, 1010e3, 254e3, 380e3, 0, 57.1),
    "IPE 400": (400, 180, 8.6, 13.5, 8450, 231.3e6, 18.6e6, 1157e3, 207e3, 1293e3, 315e3, 590e3, 0, 66.3),
}
_HEA_ROWS: dict[str, tuple[float, ...]] = {
    "HEA 200": (190, 200, 6.5, 10.0, 6420, 41.3e6, 13.4e6, 435e3, 134e3, 498e3, 204e3, 113e3, 0, 50.4),
    "HEA 240": (230, 240, 7.5, 12.0, 10600, 112.5e6, 27.6e6, 979e3, 230e3, 1112e3, 350e3, 265e3, 0, 83.2),
    "HEA 300": (290, 300, 8.5, 14.0, 11250, 189.0e6, 63.1e6, 1303e3, 421e3, 1492e3, 633e3, 470e3, 0, 88.3),
}
_HEB_ROWS: dict[str, tuple[float, ...]] = {
    "HEB 200": (200, 200, 9.0, 15.0, 7800, 56.7e6, 20.3e6, 567e3, 203e3, 643e3, 307e3, 179e3, 0, 61.3),
    "HEB 240": (240, 240, 10.0, 17.0, 10600, 112.6e6, 39.9e6, 938e3, 332e3, 1063e3, 498e3, 350e3, 0, 83.2),
    "HEB 300": (300, 300, 11.0, 19.0, 14900, 251.5e6, 85.8e6, 1676e3, 572e3, 1883e3, 856e3, 790e3, 0, 117.0),
}


def _make(name: str, family: str, row: tuple[float, ...]) -> Section:
    return Section(
        name=name,
        family=family,
        h_mm=row[0],
        b_mm=row[1],
        tw_mm=row[2],
        tf_mm=row[3],
        A_mm2=row[4],
        Iy_mm4=row[5],
        Iz_mm4=row[6],
        Wel_y_mm3=row[7],
        Wel_z_mm3=row[8],
        Wpl_y_mm3=row[9],
        Wpl_z_mm3=row[10],
        It_mm4=row[11],
        Iw_mm6=row[12],
        mass_kg_m=row[13],
        verified=False,
        source=_CATALOG_SOURCE,
    )


SECTIONS: dict[str, Section] = {}
for _family, _rows in (("IPE", _IPE_ROWS), ("HEA", _HEA_ROWS), ("HEB", _HEB_ROWS)):
    for _name, _row in _rows.items():
        SECTIONS[_name] = _make(_name, _family, _row)

CSV_COLUMNS = [
    "name", "family", "h_mm", "b_mm", "tw_mm", "tf_mm", "A_mm2",
    "Iy_mm4", "Iz_mm4", "Wel_y_mm3", "Wel_z_mm3", "Wpl_y_mm3",
    "Wpl_z_mm3", "It_mm4", "Iw_mm6", "mass_kg_m", "verified", "source",
]


def import_sections_csv(path: str | Path, verified: bool = False) -> dict[str, Section]:
    """Importe un catalogue externe CSV (en-tetes = CSV_COLUMNS).

    `verified=False` par defaut : l'utilisateur doit explicitement confirmer
    que le fichier provient d'une source certifiee.
    """
    imported: dict[str, Section] = {}
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, delimiter=";")
        if reader.fieldnames is None:
            raise ValueError("Fichier CSV sans en-tete")
        missing = [c for c in CSV_COLUMNS if c not in reader.fieldnames and c not in ("verified", "source")]
        if missing:
            raise ValueError(f"Colonnes manquantes : {', '.join(missing)}")
        for row in reader:
            data = {key: row[key] for key in CSV_COLUMNS if key in row and row[key] != ""}
            for key in CSV_COLUMNS:
                if key in ("name", "family", "source"):
                    continue
                if key == "verified":
                    data[key] = str(data.get(key, "")).lower() in ("1", "true", "oui", "yes")
                elif key in data:
                    data[key] = float(data[key])
            data["verified"] = bool(data.get("verified", False)) and verified
            data.setdefault("source", str(path))
            section = Section(**data)
            imported[section.name] = section
    return imported


def export_sections_csv(path: str | Path, sections: dict[str, Section]) -> None:
    """Exporte un catalogue au format reimportable."""
    with Path(path).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS, delimiter=";")
        writer.writeheader()
        for section in sections.values():
            data = section.model_dump()
            data["verified"] = "1" if data["verified"] else "0"
            writer.writerow(data)


def list_sections() -> list[str]:
    return sorted(SECTIONS)
