"""Read-only projection of the public spatial fields of X2 v1."""

from html import escape

from noyau.contracts import ContractError, StableId, parse_integer
from noyau.graphics import Scene, box_brick
from noyau.graphics_view import RenderCache, Viewport
from noyau.spatial import Point
from noyau.temporal import Instant

from .movement import ACTOR, ACTOR_SIZE
from .view import project_actor


MOVEMENT_LABELS = {
    "idle": "Prêt", "running": "En déplacement", "blocked": "Passage refusé",
    "paused": "En pause", "arrived": "Arrivé", "stopped": "Arrêté",
}


def render_projection(record):
    """Render a published pose rather than sampling or advancing the provider."""
    if (type(record) is not dict or record.get("schema") != "x2.projection"
            or type(record.get("version")) is not int or record["version"] != 1):
        raise ContractError("unsupported_projection", "Expected x2.projection v1")
    position = Point.from_wire(record.get("position"))
    access = Point.from_wire(record.get("access"))
    if (len(position.coordinates) != 2 or len(access.coordinates) != 2
            or position.frame != access.frame or position.unit != access.unit):
        raise ContractError("incompatible_projection", "Expected XY points in the same frame and unit")
    mode = record.get("movement_mode")
    if type(mode) is not str or mode not in MOVEMENT_LABELS:
        raise ContractError("invalid_movement_mode", "Expected a published X2 movement mode")
    actor = record.get("actor")
    if type(actor) is not str or not actor:
        raise ContractError("invalid_actor", "Expected an X2 actor identity")
    access_id = StableId.from_wire(record.get("access_id"))
    at = Instant.from_wire(record.get("at"))
    revision = parse_integer(record.get("revision"), "projection.revision", 0)

    scene = Scene()
    scene.catalogue.define(box_brick(ACTOR, ACTOR_SIZE, "#406ee9"))
    scene.catalogue.define(box_brick("access", (1.25, 1.25, .05), "#69ac87"))
    scene.place(ACTOR, id=ACTOR, entity_id=actor)
    ax, ay = map(float, access.coordinates)
    scene.place("access", id="access", at=(ax-.25, ay-.25, -.06))
    project_actor(scene, position)

    px, py = map(float, position.coordinates)
    span = abs(ax - px) + abs(ay - py) + 2
    scale = min(60, 350 / span)
    mx, my = (ax + px) / 2, (ay + py) / 2
    viewport = Viewport(width=700, height=400, scale=scale,
                        origin=(350 - (mx - my) * scale, 210 - (mx + my) * scale / 2),
                        background="#f4f6fb")
    cache = RenderCache()
    cache.update(scene, viewport)
    title = escape(f"{MOVEMENT_LABELS[mode]} · tic {at.ticks} · révision {revision}")
    identities = escape(f"Acteur {actor} · accès {access_id.namespace}/{access_id.value}")
    labels = (
        f'<text x="24" y="38" font-family="sans-serif" font-size="22" fill="#16243b">{title}</text>\n'
        f'<text x="24" y="61" font-family="sans-serif" font-size="16" fill="#50627e">{identities}</text>\n'
        '<text x="24" y="374" font-family="sans-serif" font-size="16" fill="#50627e">'
        'Bleu · position publiée     Vert · point d’accès</text>\n'
    )
    return cache.to_svg().replace("</svg>", labels + "</svg>")
