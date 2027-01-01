"""Read-only presentation of the public spatial and result fields of X2 v1."""

from html import escape

from noyau.contracts import ContractError, parse_integer, require_fields
from noyau.graphics import Scene, box_brick
from noyau.graphics_view import RenderCache, Viewport
from noyau.spatial import Point
from noyau.temporal import Instant

from .movement import ACTOR, ACTOR_SIZE
from .view import project_actor


MODE_LABELS = {
    "idle": "Prêt", "travelling": "En déplacement", "blocked": "Passage refusé",
    "paused": "En pause", "arrived": "Arrivé", "stopped": "Arrêté",
    "cancelled": "Annulé", "working": "En activité", "completed": "Activité terminée",
}


def render_projection(record, *, access=None):
    """Render the published pose and any confirmed result."""
    if (type(record) is not dict or record.get("schema") != "x2.projection"
            or type(record.get("version")) is not int or record["version"] != 1):
        raise ContractError("unsupported_projection", "Expected x2.projection v1")
    position = Point.from_wire(record.get("position"))
    if "access" in record:
        scene_access = Point.from_wire(record["access"])
        if access is not None and access != scene_access:
            raise ContractError("conflicting_access", "The supplied access differs from the scene context")
        access = scene_access
    if len(position.coordinates) != 2 or (access is not None and (
        type(access) is not Point or len(access.coordinates) != 2
        or position.frame != access.frame or position.unit != access.unit
    )):
        raise ContractError("incompatible_projection", "Expected XY points in the same frame and unit")
    mode = record.get("mode")
    if type(mode) is not str or mode not in MODE_LABELS:
        raise ContractError("invalid_movement_mode", "Expected a published X2 mode")
    at = Instant.from_wire(record.get("at"))
    outcome = ""
    if record.get("result") is not None:
        result = require_fields(record["result"], {"at", "credited_points"}, "confirmed result")
        confirmed_at = Instant.from_wire(result["at"])
        if confirmed_at.compare(at) > 0:
            raise ContractError("future_result", "The confirmed result is newer than the projection")
        points = parse_integer(result["credited_points"], "credited_points", 0)
        unit = "point" if points <= 1 else "points"
        caption = f"Apport confirmé · tic {confirmed_at.ticks} · {points} {unit}"
        outcome = (
            '<text x="24" y="66" font-family="sans-serif" font-size="16" fill="#16243b">'
            f'{caption}</text>\n'
        )

    scene = Scene()
    scene.catalogue.define(box_brick(ACTOR, ACTOR_SIZE, "#406ee9"))
    scene.place(ACTOR, id=ACTOR)
    project_actor(scene, position)

    px, py = map(float, position.coordinates)
    ax, ay = px, py
    legend = "Bleu · position publiée"
    if access is not None:
        ax, ay = map(float, access.coordinates)
        scene.catalogue.define(box_brick("access", (1.25, 1.25, .05), "#69ac87"))
        scene.place("access", id="access", at=(ax-.25, ay-.25, -.06))
        legend += "     Vert · point d’accès fourni"

    span = abs(ax - px) + abs(ay - py) + 2
    scale = min(60, 350 / span)
    mx, my = (ax + px) / 2, (ay + py) / 2
    viewport = Viewport(width=700, height=400, scale=scale,
                        origin=(350 - (mx - my) * scale, 210 - (mx + my) * scale / 2),
                        background="#f4f6fb")
    cache = RenderCache()
    cache.update(scene, viewport)
    title = escape(f"{MODE_LABELS[mode]} · tic {at.ticks}")
    labels = (
        f'<text x="24" y="38" font-family="sans-serif" font-size="22" fill="#16243b">{title}</text>\n'
        f'{outcome}'
        f'<text x="24" y="374" font-family="sans-serif" font-size="16" fill="#50627e">{legend}</text>\n'
    )
    return cache.to_svg().replace("</svg>", labels + "</svg>")
