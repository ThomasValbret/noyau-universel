"""Backend-neutral top projection of the declared layout, exported as SVG.

No asset imports, visibility solver or authoritative state. The view reflects
the exact current footprint and centerlines, not an artistic model.
"""
from html import escape
from .orthographic import OrthographicCamera


def svg(layout,*,pixels_per_m=32):
    size = layout.topology.cell_size
    cells = layout.topology.cells
    if not cells:
        raise ValueError("empty layout")
    xmin,xmax = min(c[0] for c in cells),max(c[0] for c in cells)+1
    ymin,ymax = min(c[1] for c in cells),max(c[1] for c in cells)+1
    camera = OrthographicCamera((xmin*size,ymax*size,0),(1,0,0),(0,1,0),pixels_per_m,(24,24))
    step = size*camera.pixels_per_unit
    width,height = (xmax-xmin)*step+48,(ymax-ymin)*step+64
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:g}" height="{height:g}" viewBox="0 0 {width:g} {height:g}">',
             '<rect width="100%" height="100%" fill="#f3f5f7"/>',
             '<g font-family="sans-serif" font-size="11">']
    def point(c):
        return camera.project(c)[:2]
    def rect(c,color):
        x,y = point((c[0]*size,(c[1]+1)*size,0))
        return f'<rect x="{x:g}" y="{y:g}" width="{step:g}" height="{step:g}" fill="{color}" stroke="#c1cad1" stroke-width=".5"/>'
    for x,y in sorted({c[:2] for c in cells}):
        parts.append(rect((x,y,0),"#dbe8df" if (x,y,0) in layout.reserved else "#ffffff"))
    # Ground slice walls; upper-only passages remain visible via network lines.
    for (a,b),interface in sorted(layout.topology.interfaces.items()):
        if a[2]!=0 or b[2]!=0 or "walk" not in interface.blocked:
            continue
        if a[0]!=b[0]:
            x=max(a[0],b[0])*size; y=a[1]*size
            p,q=point((x,y,0)),point((x,y+size,0))
        else:
            x=a[0]*size; y=max(a[1],b[1])*size
            p,q=point((x,y,0)),point((x+size,y,0))
        parts.append(f'<path d="M{p[0]:g},{p[1]:g} L{q[0]:g},{q[1]:g}" stroke="#526778" stroke-width="2.5"/>')
    for p in layout.placements:
        footprint = sorted({c[:2] for c in p.cells})
        color = "#7da88d" if layout.nominal_capabilities(p.identity) else "#b8bec7"
        for x,y in footprint:
            parts.append(rect((x,y,0),color))
        x,y = point(((min(c[0] for c in footprint)+.5)*size,
                     (max(c[1] for c in footprint)+.5)*size,0))
        parts.append(f'<text x="{x:g}" y="{y:g}" fill="#142731">{escape(p.identity)}</text>')
    for link in layout.links:
        coords = [point(v) for v in layout.segment(link).points]
        path = " ".join(f"{x:g},{y:g}" for x,y in coords)
        parts.append(f'<polyline points="{path}" fill="none" stroke="#ba641c" stroke-width="2" stroke-dasharray="4 2"/>')
        for x,y in (coords[0],coords[-1]):
            parts.append(f'<circle cx="{x:g}" cy="{y:g}" r="3" fill="#ba641c"/>')
    parts.append(f'<text x="24" y="{height-16:g}" fill="#283946">Nominal readiness: green; disconnected: grey; routed links: dashed.</text>')
    return "\n".join(parts+["</g>","</svg>"])+"\n"
