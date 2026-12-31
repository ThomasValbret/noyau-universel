"""Explicit 2155 catalogue access without importing the historical game in the host.

Original catalogue code runs in a separate interpreter against a verified,
temporary import tree. This is isolation of imports, not a security sandbox:
only use the trusted, pinned project sources. No simulation or graphics run.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from inventaire.f08_information.profile_access import (
    ROOT, literal_tables, stage_runtime, verified_sources,
)

MANIFEST = Path(__file__).with_name("manifest_lot03.json")

# Native computed catalogues, not a reimplementation of their game parameters.
_NATIVE = r'''
import dataclasses
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from objets.catalogue import OBJETS
from objets.physique import FICHES, physique
from chantier.contenu import MATERIAUX, TUILES
from chantier.modeles3d import MODELES, VARIANTES
from chantier import modeles
from fiches.fiche import lire
from societe.plans import NATURES, OBJECTIFS
from societe.pieces import PIECES, MACHINES, EQUIPEMENTS

def wire(value):
    if dataclasses.is_dataclass(value):
        return wire(dataclasses.asdict(value))
    if isinstance(value, dict):
        if not all(isinstance(k, str) for k in value):
            raise ValueError("non-string data key")
        return {k: wire(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [wire(x) for x in value]
    if isinstance(value, (set, frozenset)):
        return [wire(x) for x in sorted(value)]
    if isinstance(value, float) and not math.isfinite(value):
        if math.isnan(value):
            raise ValueError("NaN in source catalogue")
        return {"$nonfinite": "positive_infinity" if value > 0 else "negative_infinity"}
    return value

objects = {}
for key, obj in OBJETS.items():
    record = dataclasses.asdict(obj)
    record["native_calculated"] = {
        "palier": obj.palier, "prix": obj.prix,
        "composants": obj.composants, "heures": obj.heures,
    }
    objects[key] = record
physical = {key: (physique(key) or value) for key, value in FICHES.items()}
data = {
    "objects": objects, "physical_objects": physical,
    "materials": MATERIAUX, "tiles": TUILES,
    "piece_declarations": lire((Path(sys.argv[1]) / "chantier/pieces.txt").read_text(encoding="utf-8")),
    "vehicle_models_3d": MODELES, "vehicle_variants_3d": VARIANTES,
    "vehicle_models_legacy": modeles.MODELES,
    "vehicle_variants_legacy": modeles.VARIANTES,
    "habitat_types": NATURES, "habitat_goals": OBJECTIFS,
    "habitat_rooms": PIECES, "habitat_equipment": EQUIPEMENTS,
    "habitat_machine_rooms": MACHINES,
}
print(json.dumps(wire(data), ensure_ascii=True, allow_nan=False, sort_keys=True))
'''

# Initial declarations only. Later mutations and historical simulation rules
# are deliberately not evaluated; the original modules remain in the profile.
STATIC = {
    "anatomy": ("chantier/sante.py", ("ANATOMIE", "PARENT_ANATOMIE")),
    "nutrition": ("chantier/repas.py", ("NUTRIMENTS",)),
    "psychology": ("chantier/psyche.py", ("TROUBLES", "EFFETS")),
    "personality": ("chantier/personnes.py", ("ATTRIBUTS", "TRAITS", "IDEES")),
    "social_reactions": ("chantier/relations.py", ("NATURES", "ACTES", "CIBLE")),
    "surface_palettes": ("vaisseau/desktop_textures3d.py", ("MATERIAUX", "SOLS")),
    "sprite_palettes": ("vaisseau/desktop_sprites3d.py", ("TEINTS", "TIGNASSES", "COMBINAISONS")),
}


def export(*, root=ROOT):
    manifest = json.loads((Path(root) / MANIFEST.relative_to(ROOT)).read_text(encoding="utf-8"))
    if manifest["universe"] != "lost_humanity_2155":
        raise ValueError("wrong universe")
    sources = verified_sources(manifest, root=root)
    with tempfile.TemporaryDirectory(prefix="reserve-2155-") as directory:
        stage_runtime(manifest, directory, root=root)
        run = subprocess.run(
            [sys.executable, "-I", "-S", "-c", _NATIVE, directory],
            cwd=directory, check=True, capture_output=True, text=True,
            encoding="utf-8", timeout=90,
        )
        native = json.loads(run.stdout)
    static = {
        section: literal_tables(sources[path], names)
        for section, (path, names) in STATIC.items()
    }
    return {
        "schema": "reserve-catalogue-export/v1",
        "universe": manifest["universe"],
        "world_genres": manifest["world_genres"],
        "source_commit": manifest["source_commit"],
        "native": native,
        "initial_literal_tables": static,
        "units": {
            "materials.densite": "tonnes/m3 (multiply by 1000 for kg/m3)",
            "physical_objects.masse": "kg",
            "physical_objects.litres": "litres",
            "tiles.volume": "m3 of material, not occupied space",
            "piece_declarations.volume": "m3 occupied (historical declaration)",
            "other_fields": "native game conventions; no general conversion assumed",
        },
        "limits": [
            "models describe programmes, not accepted spatial placements",
            "piece declarations are not final instance recipes or stock transactions",
            "initial literal tables are not complete runtime models",
            "medical and social values are game parameters, not empirical data",
            "nonfinite values, if any, are tagged; no silent zero substitution",
        ],
    }


if __name__ == "__main__":
    print(json.dumps(export(), ensure_ascii=True, allow_nan=False, sort_keys=True))
