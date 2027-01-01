"""One-way projection into the existing C10a scene and renderer."""

from noyau.graphics import Scene, box_brick

from .movement import ACTOR, ACTOR_SIZE, OBSTACLE, START, WALL_AT, WALL_SIZE


def make_scene():
    scene = Scene()
    scene.catalogue.define(box_brick(ACTOR, ACTOR_SIZE, "#406ee9"))
    scene.catalogue.define(box_brick(OBSTACLE, WALL_SIZE, "#db8267"))
    scene.place(ACTOR, at=(*START, 0), id=ACTOR, entity_id=ACTOR)
    scene.place(OBSTACLE, at=WALL_AT, id=OBSTACLE, entity_id=OBSTACLE)
    return scene


def project_actor(scene, position):
    scene.update(ACTOR, at=(*(float(value) for value in position.coordinates), 0))
