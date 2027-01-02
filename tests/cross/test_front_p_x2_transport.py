import time
import unittest

from examples.x2_local_transport import Carried, PARCEL, Placed, SHELF, TABLE, make_transport


class NativeTransportTest(unittest.TestCase):
    def setUp(self):
        try:
            from _tkinter import ALL_EVENTS, DONT_WAIT
            import tkinter as tk
        except ImportError as error:
            self.skipTest(str(error))
        try:
            self.root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(str(error))
        self.event_flags = ALL_EVENTS | DONT_WAIT
        self.addCleanup(self.root.destroy)

    def start_scene(self, *, obstacle=False):
        from applications.front_p.x2_transport import TransportWindow

        self.reference = make_transport(obstacle=obstacle)
        self.window = TransportWindow(self.root, make_transport(obstacle=obstacle), step_delay_ms=60)
        self.root.update()
        self.assert_equal_views()

    def assert_equal_views(self):
        from applications.front_p.movement import ACTOR, ACTOR_SIZE
        from applications.front_p.projection import PARCEL_BRICK, parcel_pose

        expected = self.reference.read()
        self.assertEqual(self.window.transport.read(), expected)
        view = self.window.projection._view
        self.assertEqual(view.position, expected.spatial.position)
        self.assertEqual(view.at, expected.spatial.at)
        instances = view.scene.instances()
        parcel, = [instance for instance in instances if instance.id == PARCEL_BRICK]
        actor, = [instance for instance in instances if instance.id == ACTOR]
        carried = isinstance(expected.location, Carried)
        coordinates = actor.at[:2] if carried else expected.item_position.coordinates
        self.assertEqual(parcel.at, parcel_pose(coordinates, carried=carried))
        if not carried and expected.item_position == expected.spatial.position:
            self.assertGreater(parcel.at[0], actor.at[0] + ACTOR_SIZE[0])
        _, material_date, reservation = self.window.material["text"].splitlines()
        self.assertEqual(material_date, f"Depuis le tic {expected.material_at.ticks}")
        self.assertEqual(reservation, "Réservation active" if expected.reserved else "Aucune réservation")
        if not expected.reserved:
            self.assertEqual(actor.at[:2], expected.spatial.position.coordinates)
            self.assertFalse(self.window.projection._playback.active)
        return expected

    def order(self, destination):
        before = self.reference.read()
        self.window.item.set(PARCEL)
        self.window.destination.current(self.reference.sites.index(destination))
        self.window.destination.event_generate("<<ComboboxSelected>>")
        self.assertEqual(self.window.transport.read(), before)
        self.reference.start(PARCEL, destination, expected_revision=before.revision)
        self.window.start_button.invoke()
        self.assert_equal_views()

    def wait_for(self, outcome):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            # Inspect each host publication even if several Tk timers are ready.
            self.root.tk.dooneevent(self.event_flags)
            current = self.window.transport.read()
            if current.revision > self.reference.read().revision:
                actual = self.reference.advance()
                expected = self.assert_equal_views()
                if actual == outcome:
                    return expected
            time.sleep(.005)
        self.fail(f"Missing native boundary {outcome}")

    def test_transport_stop_and_second_order_in_the_same_window(self):
        self.start_scene()
        self.order(SHELF)
        deposited = self.wait_for("deposited")
        self.assertEqual(deposited.location, Placed(SHELF))
        self.assertEqual(self.window.result["text"], "Dernier dépôt · Étagère\nTic 10")

        self.order(TABLE)
        self.wait_for("picked_up")
        carrying = self.wait_for("advanced")
        self.assertTrue(self.window.projection._playback.active)
        self.reference.stop(expected_revision=carrying.revision)
        self.window.stop_button.invoke()
        stopped = self.assert_equal_views()
        self.assertEqual(stopped.item_position, carrying.item_position)
        self.assertEqual(stopped.spatial.mode, "stopped")
        self.assertEqual(self.window.result["text"], "Dernier dépôt · Étagère\nTic 10")
        self.root.after(140, self.root.quit)
        self.root.mainloop()
        self.assertEqual(self.assert_equal_views(), stopped)

        self.order(TABLE)
        end = self.wait_for("deposited")
        self.assertEqual(end.item, deposited.item)
        self.assertEqual(end.location, Placed(TABLE))
        self.assertFalse(end.reserved)

    def test_obstacle_refusal_and_alternate_destination(self):
        self.start_scene(obstacle=True)
        self.order(SHELF)
        view = self.wait_for("movement_refused")
        self.assertEqual(view.refusal, "blocked_contact")
        self.assertIn("Passage refusé", self.window.feedback["text"])
        self.assertIsInstance(view.location, Carried)
        self.assertFalse(view.reserved)
        self.order(TABLE)
        self.assertEqual(self.wait_for("deposited").location, Placed(TABLE))
