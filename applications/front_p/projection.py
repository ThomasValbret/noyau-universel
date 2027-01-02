"""Read-only presentation of the public spatial and result fields of X2 v1."""

from dataclasses import dataclass
from html import escape
from textwrap import wrap

from noyau.contracts import ContractError, StableId, parse_integer, require_fields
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
PARCEL_BRICK = "transport-parcel"


def parcel_pose(coordinates, *, carried):
    x, y = map(float, coordinates)
    if carried:
        return x + .2, y + .2, ACTOR_SIZE[2]
    # Draw beside the site's access point so a present actor cannot hide a deposit.
    return x + .9, y, 0


@dataclass(frozen=True)
class ProjectionView:
    scene: Scene
    viewport: Viewport
    title: str
    legend: str
    outcome: tuple[str, ...]
    position: Point
    at: Instant
    mode: str
    carried_parcel: bool = False


def prepare_projection(record, *, access=None, transport=None):
    """Build the same read-only scene and labels for each renderer."""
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
    outcome = ()
    result = record.get("result")
    if result is not None:
        fields = {"at", "credited_points"}
        if type(result) is dict and "occurrence" in result:
            fields.add("occurrence")
        result = require_fields(result, fields, "confirmed result")
        confirmed_at = Instant.from_wire(result["at"])
        if confirmed_at.compare(at) > 0:
            raise ContractError("future_result", "The confirmed result is newer than the projection")
        points = parse_integer(result["credited_points"], "credited_points", 0)
        unit = "point" if points <= 1 else "points"
        outcome = (f"Apport confirmé · tic {confirmed_at.ticks} · {points} {unit}",)
        if "occurrence" in fields:
            occurrence = StableId.from_wire(result["occurrence"])
            pieces = wrap(f"{occurrence.namespace}/{occurrence.value}", width=64, break_on_hyphens=False)
            outcome += (f"Occurrence {pieces[0]}", *pieces[1:])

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

    xs, ys = [px, ax], [py, ay]
    label = MODE_LABELS[mode]
    carried_parcel = False
    if transport is not None:
        from examples.x2_local_transport import Carried

        legend = legend.replace("point d’accès fourni", "destination")
        carried_parcel = isinstance(transport.location, Carried)
        coordinates = transport.item_position.coordinates
        if mode == "working":
            label = "Ordre réservé"
        elif mode == "completed":
            label = "Transport terminé"
        scene.catalogue.define(box_brick(PARCEL_BRICK, (.55, .55, .45), "#e8a641"))
        scene.place(PARCEL_BRICK, parcel_pose(coordinates, carried=carried_parcel), id=PARCEL_BRICK)
        x, y = map(float, coordinates)
        xs.append(x)
        ys.append(y)
        legend += "     Orange · colis"
        if transport.obstacle is not None:
            x, y = map(float, transport.obstacle.coordinates)
            scene.catalogue.define(box_brick("wall", (1, 1, 1), "#bf5656"))
            scene.place("wall", (x, y, 0), id="wall")
            xs.append(x)
            ys.append(y)
            legend += "     Rouge · obstacle"
    span = max(xs) - min(xs) + max(ys) - min(ys) + 2
    scale = min(60, 350 / span)
    mx, my = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    result_height = 24 * (len(outcome) + 1) if outcome else 0
    viewport = Viewport(width=700, height=400 + result_height, scale=scale,
                        origin=(350 - (mx - my) * scale, 210 - (mx + my) * scale / 2),
                        background="#f4f6fb")
    return ProjectionView(scene, viewport, f"{label} · tic {at.ticks}", legend,
                          outcome, position, at, mode, carried_parcel)


def render_projection(record, *, access=None):
    """Export the published pose and any confirmed result as SVG."""
    view = prepare_projection(record, access=access)
    cache = RenderCache()
    cache.update(view.scene, view.viewport)
    title = escape(view.title)
    labels = (
        f'<text x="24" y="38" font-family="sans-serif" font-size="22" fill="#16243b">{title}</text>\n'
        f'<text x="24" y="374" font-family="sans-serif" font-size="16" fill="#50627e">{view.legend}</text>\n'
    )
    if view.outcome:
        result_height = view.viewport.height - 400
        labels += (
            '<g id="confirmed-f06-result">\n'
            f'<rect x="24" y="400" width="652" height="{result_height - 12}" rx="8" fill="#e2ece9"/>\n'
        )
        for index, line in enumerate(view.outcome):
            family = "monospace" if index else "sans-serif"
            weight = ' font-weight="bold"' if index == 0 else ""
            labels += (
                f'<text x="40" y="{422 + 24 * index}" font-family="{family}"'
                f' font-size="15" fill="#16243b"{weight}>{escape(line)}</text>\n'
            )
        labels += "</g>\n"
    return cache.to_svg().replace("</svg>", labels + "</svg>")
