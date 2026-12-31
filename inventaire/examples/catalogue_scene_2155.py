"""Explicit profile selection and use of generic reserve operators."""
from inventaire.examples.composed_spaces import scene
from inventaire.f08_information.prerequisites import Requirement
from inventaire.f08_information.profils.lost_humanity_2155.export_catalogue import export


def example(data):
    if data["universe"] != "lost_humanity_2155":
        raise ValueError("wrong content profile")
    n = data["native"]
    density = n["materials"]["acier"]["densite"] * 1000
    capacity = n["tiles"]["dortoir"]["couchages"]
    obj = n["objects"]["tuile:reacteur"]
    rule = Requirement(tuple(tuple(g) for g in obj["requis"]))
    return {
        "source_commit": data["source_commit"],
        "equipment": n["tiles"]["dortoir"]["nom"],
        "model": n["vehicle_models_3d"]["aviso"]["nom"],
        "habitat": n["habitat_goals"]["etudier"]["nom"],
        "reactor_available_without_knowledge": rule.satisfied(set()),
        "reactor_available_with_declared_prerequisites": rule.satisfied(
            {group[0] for group in obj["requis"]}),
        "scene": scene("acier", "electricity", "dortoir", density=density, capacity=capacity),
    }


if __name__ == "__main__":
    print(example(export()))
