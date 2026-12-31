"""Three 2155 room proposals using the native catalogue and declared overlays.

All dimensions, ports, mount limits, routes and the new laboratory bench
geometry are game-design overlays, not recovered measurements.
"""
from inventaire.f02_espaces.cell_topology import CellTopology, Interface, face_key
from inventaire.f03_matiere.constructible import EquipmentSpec, PortSpec
from inventaire.f03_matiere.capability_fields import Field, resolve
from inventaire.f08_information.prerequisites import Requirement
from inventaire.f13_generation.construction_patterns import rectangular_shell, transformed, join
from inventaire.f13_generation.equipment_layout import Layout, Placement

SOURCE = "9edb7fc67ac38aed5c372ccbd10f91a5c9b2c6fe"
GRID = .5
POWER = "electricity"
UNIT = "native_energy_unit"
ROOM_SIZE = (12,10,6)
# Conservative dimensions in half-metre cells. Source occupied volume remains
# a separate value, never converted into a cube by inference.
OVERLAYS = {
    "atelier": ((4,4,2),"work_slots",1),
    "dortoir": ((6,4,4),"beds",None),
    "archive": ((2,2,3),"archive_slots",1),
    "reacteur": ((4,4,4),"generation",None),
}
ROOMS = ("atelier","dortoir","laboratoire")


def _native(data):
    if data["schema"]!="reserve-catalogue-export/v1" or data["universe"]!="lost_humanity_2155" or data["source_commit"]!=SOURCE:
        raise ValueError("explicit pinned 2155 catalogue required")
    return data["native"]


def _port(dimensions,energy):
    if not energy:
        return ()
    return (PortSpec("power",POWER,"output" if energy>0 else "input",
                     (0,0,dimensions[2]-1),(0,0,1),abs(energy),UNIT),)


def catalogue(data):
    n = _native(data)
    density = n["materials"]["acier"]["densite"]*1000
    result = {}
    for key,(dims,capability,declared) in OVERLAYS.items():
        tile = n["tiles"][key]
        if "acier" not in tile["materiaux"] or tile["couche"]!="equipement":
            raise ValueError("incompatible material or catalogue kind")
        piece = n["piece_declarations"]["equipement"][key]
        # Source recette() rounds tonnes to three decimals and uses 500 kg per
        # component for the native mass convention. Preserve the material
        # volume separately; record rounding in the fitting adjustment below.
        # These particular entries in steel have exact kg products.
        material_volume = tile["volume"]
        mass_material = round(material_volume*n["materials"]["acier"]["densite"],3)*1000
        if abs(mass_material-material_volume*density)>1e-8:
            raise ValueError("material rounding needs explicit policy")
        energy = tile.get("energie",0)
        value = tile["couchages"] if key=="dortoir" else energy if key=="reacteur" else declared
        capabilities = resolve({capability:Field("number",UNIT if key=="reacteur" else "slots",0)},
                               {capability:value})
        obj = n["objects"].get("tuile:"+key)
        groups = list(tuple(g) for g in obj["requis"]) if obj else []
        if tile.get("techno"):
            groups.append((tile["techno"],))
        result[key] = EquipmentSpec(
            key=key,name=tile["nom"],source="tiles/"+key,material="acier",
            dimensions=dims,cell_size=GRID,material_volume_m3=material_volume,
            occupied_volume_m3=piece["volume"],density_kg_m3=density,
            fittings_kg=tile["composants"]*500,approach=(0,dims[1],0),
            mount_normal=(0,0,1),fixed=True,max_acceleration=20,
            capabilities=tuple(capabilities.items()),capability_units=((capability,UNIT if key=='reacteur' else 'slots'),),
            ports=_port(dims,energy),
            requirement=Requirement(tuple(groups)))
    # The historical habitat table supplies a name/function, not a physical
    # equipment recipe. The following dimensions, matter, power and capacity
    # are explicit new demonstration conventions.
    bench = n["habitat_machine_rooms"]["banc"]
    if bench["acces"]!="machines":
        raise ValueError("unexpected historical machine-space classification")
    dims = (3,2,2)
    result["banc"] = EquipmentSpec(
        key="banc",name=bench["nom"],source="habitat_machine_rooms/banc+lot04_overlay",
        material="acier",dimensions=dims,cell_size=GRID,
        material_volume_m3=.15,occupied_volume_m3=1.5,density_kg_m3=density,
        fittings_kg=0,approach=(0,2,0),mount_normal=(0,0,1),
        fixed=True,max_acceleration=20,capabilities=(("research_slots",1),),capability_units=(("research_slots","slots"),),
        ports=_port(dims,-3))
    return result


def topology():
    wall = Interface("acier",{"walk","gas","network:"+POWER})
    shell = rectangular_shell(ROOM_SIZE,wall,cell_size=GRID)
    rooms = [transformed(shell,(12*i,0,0)) for i in range(3)]
    result = rooms[0]
    for i,room in enumerate(rooms[1:],1):
        x = i*12
        # Doorway is a real opening for movement and gas. Cable routing is
        # forbidden there by an explicit channel rule, and allowed overhead.
        openings = [((x-1,y,z),(x,y,z)) for y in (6,7) for z in range(4)]
        result = join(result,room,openings=openings)
        faces = dict(result.interfaces)
        for a,b in openings:
            faces[face_key(a,b)] = Interface("acier",{"network:"+POWER})
        faces[face_key((x-1,5,5),(x,5,5))] = Interface("acier",{"walk","gas"})
        result = CellTopology(result.cells,((a,b,s) for (a,b),s in faces.items()),cell_size=GRID)
    return result


def assemble(data,*,known):
    specs = catalogue(data)
    space = topology()
    support = frozenset(k for k in space.boundary() if k[0][2]==-1 and k[1][2]==0)
    access = frozenset((x,y,0) for x in range(36) for y in (6,7))
    layout = Layout(space,(0,6,0),support,(0,0,-1),"local",access,frozenset(known),
                    walk_cells=frozenset(c for c in space.cells if c[2]==0))
    for identity,key,anchor in (
        ("workshop","atelier",(1,1,0)),("generator","reacteur",(7,1,0)),
        ("dormitory","dortoir",(13,1,0)),("bench","banc",(26,1,0)),
        ("archive","archive",(31,1,0)),
    ):
        layout = layout.install(Placement(identity,specs[key],anchor))
    return layout


def connect_all(layout):
    for target in ("workshop","dormitory","bench","archive"):
        layout = layout.connect("line_"+target,("generator","power"),(target,"power"),
                                diameter_m=.04,material="copper")
    return layout


def demonstration_knowledge(specs):
    """Only for the bench: deliberately grants one alternative per declared group."""
    return frozenset(g[0] for spec in specs.values() for g in spec.requirement.groups)
