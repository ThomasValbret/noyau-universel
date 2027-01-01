"""Explicit commands for the native recipe, issued to the actual X2 host."""

from functools import partial

from examples.x2_route_intake import ACCESS_ID, CLOCK, RULE, STEPS, make_demo
from noyau.contracts import ContractError, checked_int
from noyau.occupancy import Bounds, Occupant


class X2Recipe:
    """Exercise the host at known boundaries, one command per step."""

    def __init__(self, scenario="complet"):
        self._host = make_demo()
        self._index = 0
        path = (
            ("Demander le travail hors du poste", partial(self._start, "not_present")),
            ("Lancer le trajet fourni", self._depart),
            ("Publier la première portion", partial(self._advance, 2)),
        )
        endings = {
            "refus": (("Présenter la suite avec un obstacle", self._block_route),),
            "interruption": (("Interrompre le trajet au point atteint", self._interrupt_route),),
            "arret": (("Arrêter le déplacement au point atteint", self._stop_route),),
            "complet": (
                ("Publier le début de la seconde portion", partial(self._advance, 3)),
                ("Atteindre le point d’accès", partial(self._advance, 4, arrived=True)),
                ("Démarrer le travail F06", partial(self._start, "allowed")),
                ("Atteindre le premier jalon", partial(self._advance, 5, confirmation=True)),
                ("Refuser la première confirmation", self._refuse),
                ("Confirmer le premier apport", self._confirm),
                ("Atteindre le second jalon", partial(self._advance, 8, confirmation=True)),
                ("Confirmer le dernier apport", self._confirm),
                ("Publier la vue ultérieure au tic 9", partial(self._advance, 9)),
            ),
        }
        self._steps = path + endings[scenario]

    @property
    def next_command(self):
        if self._index < len(self._steps):
            return self._steps[self._index][0]
        return None

    def read(self):
        return self._host.project_for_scene(access_id=ACCESS_ID)

    def advance_one(self, *, expected_revision=None):
        """Submit the pending recipe command at the client's observed revision."""
        if self.next_command is None:
            return None
        if expected_revision is not None:
            checked_int(expected_revision, "spatial revision", 0)
            if expected_revision != self._host.spatial_revision:
                # This port and the host run on the same serialized command loop.
                raise ContractError("revision_conflict", "The observed spatial revision is no longer current")
        _, command = self._steps[self._index]
        feedback = command()
        self._index += 1
        return feedback

    def _depart(self):
        self._host.depart(STEPS, RULE, expected_revision=self._host.spatial_revision)
        return "Trajet admis."

    def _block_route(self):
        # The local recipe configures its fixture. P still only receives the publication.
        world = self._host._movement.state.world
        obstacle = Occupant("obstacle-de-recette", (Bounds.from_size((1, 1, 1), at=(4, 2, 0)),))
        self._host.set_world(world.with_occupant(obstacle))
        boundary = self._host.advance(CLOCK.instant(4))
        if boundary.reason != "movement_refused" or boundary.at != CLOCK.instant(2):
            raise RuntimeError("Le banc attendait un refus du passage au dernier tic publié.")
        return "Passage refusé par X2."

    def _interrupt_route(self):
        self._host.cancel()
        return "Trajet interrompu par X2."

    def _stop_route(self):
        self._host.stop_route(expected_revision=self._host.spatial_revision)
        return "Déplacement arrêté par X2."

    def _start(self, expected):
        actual = self._host.start_work(permitted=True, expected_revision=self._host.spatial_revision)
        if actual != expected:
            raise RuntimeError(f"Démarrage X2 inattendu : {actual}")
        if actual == "not_present":
            return "Demande refusée : absence au point d’accès."
        return "Démarrage autorisé au poste."

    def _advance(self, tick, *, arrived=False, confirmation=False):
        boundary = self._host.advance(CLOCK.instant(tick))
        needs_confirmation = boundary.reason == "confirmation_required"
        if boundary.at.ticks != tick or boundary.arrived != arrived or needs_confirmation != confirmation:
            raise RuntimeError(f"Frontière X2 inattendue au tic {boundary.at.ticks} : {boundary.reason}")
        if confirmation:
            return "Jalon F06 atteint, confirmation en attente."
        if arrived:
            return "Arrivée publiée par X2."
        return "Projection X2 publiée à une date ultérieure."

    def _refuse(self):
        try:
            self._host.confirm(accepted=False)
        except ContractError as error:
            if error.code == "intake_refused":
                return "Confirmation refusée par le destinataire."
            raise
        raise RuntimeError("Le destinataire X2 a accepté la confirmation refusée.")

    def _confirm(self):
        self._host.confirm(accepted=True)
        return "Apport confirmé par le destinataire."
