"""Opt-in comparison against PR 43. Run with python -I -S, outside discovery."""

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = "aaba340f533ca92b476cc6053e6bfd61e662efc1"


def prepare(directory):
    """Read only the pinned reference and its imports from the local Git store."""
    files = {
        "chantier/spatial3d.py": "F02-espaces/Construction et objets en 3 dimensions",
        "chantier/reseaux.py": "F05-reseaux",
        "objets/configurations.py": "F03-matiere",
    }
    paths = {name: f"reemploi/vaisseau/{family}/sources/{name}" for name, family in files.items()}
    for name in ("__init__", "numeric", "f02_espaces/__init__", "f02_espaces/vector3",
                 "f02_espaces/rotation3", "f04_dynamique/__init__", "f04_dynamique/moving_frames"):
        path = f"inventaire/{name}.py"
        paths[path] = path
    for target, path in paths.items():
        data = subprocess.check_output(
            ["git", "--no-replace-objects", "cat-file", "blob", f"{REFERENCE}:{path}"], cwd=ROOT
        )
        output = directory / target
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(data)


def compare():
    from chantier.spatial3d import Vol3D, pesanteur
    from inventaire.f04_dynamique.moving_frames import apparent_acceleration
    from tests.test_m1_coriolis import CASES, ZERO, check_samples
    from examples.m1_coriolis import propose
    from noyau.mechanics import BodyState

    def historical(omega, velocity):
        flight = Vol3D(masse_seche=1, omega=omega)
        return pesanteur(flight, flight.centre_masse, v_rel=velocity)

    def reserve(omega, velocity):
        return apparent_acceleration(ZERO, reference_acceleration=ZERO,
                                     angular_velocity=omega, relative_velocity=velocity)

    for sample in historical, reserve:
        check_samples(sample)
        # Numeric stress only. The doubled transverse component cannot fit.
        limit = BodyState("limit", 1, (sys.float_info.max, 0, 0), "local")
        try:
            propose(limit, 1 / 128, frame="local", omega=(0, 0, 1), unit="rad/s", sample=sample)
        except ValueError as error:
            print(sample.__name__, len(CASES), "cases through C04a OK, overflow refused:", error)
        else:
            raise AssertionError("unrepresentable acceleration accepted")


if __name__ == "__main__":
    with TemporaryDirectory() as temporary:
        prepare(Path(temporary))
        sys.path[:0] = [temporary, str(ROOT)]
        compare()
