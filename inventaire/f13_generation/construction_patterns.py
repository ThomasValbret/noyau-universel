"""Construct candidate patterns without a catalogue, budget or material stock.

A pattern is a CellTopology. Placement changes coordinates only, not identities
or existing objects. Joining patterns never opens an interface implicitly.
"""
from itertools import product
from ..f02_espaces.cell_topology import CellTopology, Interface, cell, offset, face_key


def rectangular_shell(size, interface, *, cell_size=0.5, max_cells=100_000):
    size=cell(size)
    if min(size)<=0 or type(max_cells) is not int or max_cells<=0:
        raise ValueError('invalid size or limit')
    if size[0]*size[1]*size[2]>max_cells:
        raise ValueError('pattern exceeds cell budget')
    if not isinstance(interface,Interface):
        raise TypeError('expected Interface')
    grid=CellTopology(product(*(range(n) for n in size)),cell_size=cell_size)
    return CellTopology(grid.cells,((a,b,interface) for a,b in grid.boundary()),cell_size=cell_size)


def transformed(pattern, translation=(0,0,0), *, quarter_turns=0):
    """Integer quarter turns around local Z, then translation."""
    translation=cell(translation)
    if type(quarter_turns) is not int:
        raise TypeError('quarter_turns must be an integer')
    def convert(a):
        x,y,z=a
        for _ in range(quarter_turns%4):
            x,y=-y,x
        return offset((x,y,z),translation)
    return CellTopology((convert(a) for a in pattern.cells),
                        ((convert(a),convert(b),s) for (a,b),s in pattern.interfaces.items()),
                        cell_size=pattern.cell_size)


def join(first,second,*,openings=()):
    """Combine disjoint patterns; explicit shared-face openings remove barriers.

    Opening removes the whole interface; a partial opening belongs to a more
    detailed representation. Incompatible shared material requires resolution
    by the caller, even if opening is requested.
    """
    if first.cell_size!=second.cell_size or first.cells & second.cells:
        raise ValueError('different grids or overlapping patterns')
    faces=dict(first.interfaces)
    for key,interface in second.interfaces.items():
        if key in faces and faces[key]!=interface:
            raise ValueError('conflicting shared interface')
        faces[key]=interface
    for a,b in openings:
        key=face_key(a,b)
        if key not in first.interfaces or key not in second.interfaces or not (
            (key[0] in first.cells and key[1] in second.cells) or
            (key[1] in first.cells and key[0] in second.cells)):
            raise ValueError('opening must join two declared boundaries')
        faces.pop(key,None)
    return CellTopology(first.cells | second.cells,((a,b,s) for (a,b),s in faces.items()),cell_size=first.cell_size)


def place_footprint(pattern, footprint, *, occupied=(), reserved=()):
    """First deterministic unoccupied translation; no implicit partial placement.

    Only cell membership is checked, not interfaces, support or collision of
    subcell geometry. An admission system must validate those separately."""
    shape=frozenset(map(cell,footprint))
    if not shape or (0,0,0) not in shape:
        raise ValueError('footprint requires its origin')
    available=pattern.cells-frozenset(map(cell,occupied))-frozenset(map(cell,reserved))
    for anchor in sorted(available):
        candidate=frozenset(offset(anchor,c) for c in shape)
        if candidate<=available:
            return anchor,candidate
    return None
