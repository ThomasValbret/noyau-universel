import dataclasses
import math
import random
import subprocess
import sys
import unittest

from noyau.orbits import MAX_DEPTH, Body, Orbit, OrbitalSystem, State
from noyau.trips import NoTrip, coast, fastest_trip, plan_trip, propellant, trip_state


DAY = 86_400.0
AU = 1.495978707e11
SUN, EARTH, MARS, MOON = 1.32712440018e20, 3.986004418e14, 4.282837e13, 4.9028e12


def solar():
    return OrbitalSystem((
        Body("sun", SUN),
        Body("earth", EARTH, "sun", Orbit(AU)),
        Body("mars", MARS, "sun", Orbit(1.523679 * AU, phase=math.radians(44.3))),
        Body("moon", MOON, "earth", Orbit(3.844e8, phase=2.0)),
        Body("low earth", 0, "earth", Orbit(6.778e6)),
        Body("low mars", 0, "mars", Orbit(3.79e6)),
        Body("low moon", 0, "moon", Orbit(1.84e6)),
    ))


def integrate(state, seconds, mu, steps=4000):
    """Independent oracle: plain fourth-order steps under one attraction."""
    def slope(y):
        pull = -mu / math.hypot(*y[:3]) ** 3
        return y[3:] + [pull * value for value in y[:3]]

    y, h = [*state.position, *state.velocity], seconds / steps
    for _ in range(steps):
        a = slope(y)
        b = slope([u + h / 2 * v for u, v in zip(y, a)])
        c = slope([u + h / 2 * v for u, v in zip(y, b)])
        d = slope([u + h * v for u, v in zip(y, c)])
        y = [u + h / 6 * (k + 2 * l + 2 * m + n) for u, k, l, m, n in zip(y, a, b, c, d)]
    return State(tuple(y[:3]), tuple(y[3:]))


class OrbitTests(unittest.TestCase):
    def near(self, first, second, tolerance):
        self.assertLess(math.dist(first, second), tolerance * max(1e-12, math.hypot(*second)))

    def test_known_periods(self):
        system = solar()
        self.assertAlmostEqual(system.period("earth") / DAY, 365.2569, places=3)
        self.assertAlmostEqual(system.period("mars") / DAY, 686.97, delta=0.05)
        self.assertAlmostEqual(system.period("moon") / DAY, 27.45, places=2)

    def test_ellipse_matches_a_numerical_integration(self):
        orbit = Orbit(1.0, phase=0.4, eccentricity=0.6, inclination=0.7, node=1.1, periapsis=2.0)
        for date in (0.5, 3.0, 9.0):
            expected, found = integrate(orbit.at(1.0, 0.0), date, 1.0), orbit.at(1.0, date)
            self.near(found.position, expected.position, 1e-8)
            self.near(found.velocity, expected.velocity, 1e-8)

    def test_energy_closest_and_farthest_points(self):
        for e in (0.0, 0.3, 0.9, 0.999, 0.9999999):
            orbit = Orbit(2.0, eccentricity=e)
            self.assertAlmostEqual(math.hypot(*orbit.at(3.0, 0).position), 2 * (1 - e), places=12)
            half = orbit.period(3.0) / 2
            self.assertAlmostEqual(math.hypot(*orbit.at(3.0, half).position), 2 * (1 + e), places=12)
            for step in range(1, 40):
                state = orbit.at(3.0, step * half / 20.5)
                radius, speed = math.hypot(*state.position), math.hypot(*state.velocity)
                self.assertAlmostEqual((speed ** 2 / 2 - 3 / radius) * radius, -3 / 4 * radius, places=8)

    def test_inclination_tilts_and_can_reverse(self):
        tilted = Orbit(1.0, phase=math.pi / 2, inclination=math.pi / 2).at(1.0, 0)
        self.near(tilted.position, (0, 0, 1), 1e-12)
        back = Orbit(1.0, inclination=math.pi).at(1.0, 0)
        self.near(back.velocity, (0, -1, 0), 1e-12)

    def test_moon_adds_to_planet_without_mutual_pull(self):
        system, date = solar(), 123.4 * DAY
        planet, moon = system.state("earth", date), system.state("moon", date)
        local = system.state("moon", date, around="earth")
        self.near(moon.position, tuple(a + b for a, b in zip(planet.position, local.position)), 1e-15)
        self.assertAlmostEqual(system.distance("earth", "moon", date) / 3.844e8, 1, places=6)
        lighter = OrbitalSystem([dataclasses.replace(b, mu=1.0) if b.id == "moon" else b
                                 for b in system.bodies.values()])
        self.assertEqual(lighter.state("earth", date), planet)

    def test_dates_are_independent_and_input_order_is_irrelevant(self):
        system = solar()
        first = system.state("low moon", 5e8)
        system.state("low moon", -7e9)
        self.assertEqual(system.state("low moon", 5e8), first)
        self.assertEqual(OrbitalSystem(tuple(system.bodies.values())[::-1]).state("low moon", 5e8), first)

    def test_refusals(self):
        for make in (lambda: Orbit(True), lambda: Orbit("1"), lambda: Body(1), lambda: Body("a", True),
                     lambda: Body("a", 1, "b", 5), lambda: OrbitalSystem("ab"), lambda: OrbitalSystem([1]),
                     lambda: solar().state("earth", "0")):
            self.assertRaises(TypeError, make)
        loop = [Body("root", 1), Body("a", 1, "b", Orbit(1)), Body("b", 1, "a", Orbit(1))]
        deep = [Body("0", 1)] + [Body(str(i), 1, str(i - 1), Orbit(1)) for i in range(1, MAX_DEPTH + 1)]
        OrbitalSystem(deep[:-1])
        for make in (lambda: Orbit(0), lambda: Orbit(math.inf), lambda: Orbit(1, eccentricity=1),
                     lambda: Orbit(1, eccentricity=-0.1), lambda: Body(" a"), lambda: Body("a", -1),
                     lambda: Body("a", 1, "b"), lambda: Body("a", 1, None, Orbit(1)),
                     lambda: OrbitalSystem([]), lambda: OrbitalSystem([Body("a"), Body("b")]),
                     lambda: OrbitalSystem([Body("a"), Body("a")]), lambda: OrbitalSystem(loop),
                     lambda: OrbitalSystem(deep), lambda: OrbitalSystem([Body("a", 1), Body("b", 1, "x", Orbit(1))]),
                     lambda: OrbitalSystem([Body("a"), Body("b", 1, "a", Orbit(1))]),
                     lambda: solar().period("sun"), lambda: solar().state("mars", 0, around="earth"),
                     lambda: Orbit(1e-200).at(1e300, 1), lambda: solar().state("earth", math.nan)):
            self.assertRaises(ValueError, make)
        self.assertRaises(KeyError, solar().state, "venus", 0)

    def test_orbits_load_without_other_bricks(self):
        code = ("import sys, noyau.orbits; "
                "print([m for m in sys.modules if m.startswith('noyau.') and m != 'noyau.orbits'])")
        found = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
        self.assertEqual(found.stdout.strip(), "[]")


class TripTests(unittest.TestCase):
    near = OrbitTests.near

    def test_earth_mars_matches_the_textbook_transfer(self):
        trip = plan_trip(solar(), "earth", "mars", 0, 258.86 * DAY, 1.0)
        r1, r2 = AU, 1.523679 * AU
        leave = math.sqrt(SUN / r1) * (math.sqrt(2 * r2 / (r1 + r2)) - 1)
        reach = math.sqrt(SUN / r2) * (1 - math.sqrt(2 * r1 / (r1 + r2)))
        self.assertAlmostEqual(trip.departure_speed, leave, delta=2)
        self.assertAlmostEqual(trip.arrival_speed, reach, delta=2)
        self.assertEqual(trip.around, "sun")

    def test_wells_are_paid_once_each_from_low_orbits(self):
        far = plan_trip(solar(), "earth", "mars", 0, 258.86 * DAY, 1.0)
        near = plan_trip(solar(), "low earth", "low mars", 0, 258.86 * DAY, 1.0)
        for well, radius, away, paid in ((EARTH, 6.778e6, far.departure_speed, near.departure_speed),
                                         (MARS, 3.79e6, far.arrival_speed, near.arrival_speed)):
            self.assertAlmostEqual(paid, math.sqrt(away ** 2 + 2 * well / radius) - math.sqrt(well / radius))
        self.assertTrue(3500 < near.departure_speed < 3700)

    def test_low_earth_to_low_moon_is_the_known_cost(self):
        trips = [plan_trip(solar(), "low earth", "low moon", 0, hours * 3600, 5.0)
                 for hours in range(60, 160)]
        best = min(trips, key=lambda trip: trip.total_speed)
        self.assertEqual(best.around, "earth")
        self.assertTrue(3050 < best.departure_speed < 3200, best)
        self.assertTrue(780 < best.arrival_speed < 900, best)

    def test_random_arcs_reach_their_target_by_independent_integration(self):
        rng = random.Random(4)
        for _ in range(40):
            system = OrbitalSystem((
                Body("star", 1.0),
                Body("a", 0, "star", Orbit(1, rng.uniform(0, 6), rng.uniform(0, .5), rng.uniform(0, 3), rng.uniform(0, 6))),
                Body("b", 0, "star", Orbit(rng.uniform(.5, 4), rng.uniform(0, 6), rng.uniform(0, .5), rng.uniform(0, 3))),
            ))
            trip = plan_trip(system, "a", "b", rng.uniform(-9, 9), rng.uniform(.5, 12), 1e9)
            goal = system.state("b", trip.arrival)
            begin = State(trip.start.position,
                          tuple(u + v for u, v in zip(trip.start.velocity, trip.departure_push)))
            if min(math.hypot(*coast(begin, trip.duration * k / 200, 1.0).position) for k in range(201)) > .15:
                found = integrate(begin, trip.duration, 1.0, 6000)
                self.near(found.position, goal.position, 1e-5)
            end = trip_state(system, trip, trip.arrival)
            self.near(end.position, goal.position, 1e-7)
            final = tuple(u + v for u, v in zip(end.velocity, trip.arrival_push))
            self.assertLess(math.dist(final, goal.velocity), 1e-6 * (1 + math.hypot(*end.velocity)))

    def test_duration_crosses_the_parabola_without_a_jump(self):
        system = OrbitalSystem((Body("s", 1.0), Body("a", 0, "s", Orbit(1)), Body("b", 0, "s", Orbit(2, 1.5))))
        costs = [plan_trip(system, "a", "b", 0, 1 + k / 500, 1e9).total_speed for k in range(1000)]
        self.assertLess(max(abs(a - b) for a, b in zip(costs, costs[1:])), 0.02)

    def test_coast_covers_ellipse_parabola_hyperbola_and_past(self):
        for speed in (0.5, 1.0, math.sqrt(2), 1.4142, 2.5):
            begin = State((1.0, 0.0, 0.0), (0.1, speed, 0.2))
            for seconds in (0.0, 1.5, 6.0):
                found = coast(begin, seconds, 1.0)
                self.near(found.position, integrate(begin, seconds, 1.0, 20000).position, 1e-7)
                self.near(coast(found, -seconds, 1.0).position, begin.position, 1e-8)

    def test_straight_trip_obeys_inertia(self):
        # 1 m/s² for 100 s, coast, then the opposite push: v = at, d = v(T - t).
        still = OrbitalSystem((Body("s", 1e-9), Body("a", 0, "s", Orbit(1e6)),
                               Body("b", 0, "s", Orbit(1e6 + 90_000))))
        trip = plan_trip(still, "a", "b", 0, 1000, 1.0, model="straight")
        self.assertAlmostEqual(trip.departure_speed, 100, places=3)
        self.assertAlmostEqual(trip.arrival_speed, 100, places=3)
        self.assertAlmostEqual(trip.push_seconds, 200, places=3)
        middle = trip_state(still, trip, 500)
        self.assertAlmostEqual(middle.position[0], 1e6 + 45_000, places=2)
        self.assertAlmostEqual(math.hypot(*middle.velocity), 100, places=3)

    def test_straight_trip_meets_a_moving_planet(self):
        system = solar()
        trip = plan_trip(system, "earth", "mars", 0, 60 * DAY, 0.1, model="straight")
        end, goal = trip_state(system, trip, trip.arrival), system.state("mars", trip.arrival)
        self.assertLess(math.dist(end.position, goal.position), 1000)
        self.assertLess(math.dist(end.velocity, goal.velocity), 1e-3)

    def test_continuous_push_is_close_to_the_best_possible_flight(self):
        # Oracle: minimum-time flights solved apart by optimal control (2026-12-27),
        # circular orbits, engine always on, best date: (days, acceleration in m/s²).
        for days, best in ((257.94, 0.0005), (189.16, 0.001), (89.46, 0.005), (63.95, 0.01)):
            needs = []
            for step in range(30):
                system = OrbitalSystem((Body("s", SUN), Body("a", 0, "s", Orbit(AU)),
                                        Body("b", 0, "s", Orbit(1.523679 * AU, step / 20))))
                try:
                    trip = plan_trip(system, "a", "b", 0, days * DAY, 1.0, model="continuous")
                except NoTrip:  # allowed only for badly placed targets
                    continue
                needs.append(max(trip.departure_speed, trip.arrival_speed) / (days * DAY / 2))
            self.assertGreater(len(needs), 25)
            self.assertGreaterEqual(min(needs), best * 0.999)
            self.assertLess(min(needs), best * 1.05)

    def test_continuous_trip_arrives_by_independent_integration(self):
        system = OrbitalSystem((Body("s", 1.0), Body("a", 0, "s", Orbit(1, .3, .1, .2, 1)),
                                Body("b", 0, "s", Orbit(1.6, 1.9, .1, .1, 2))))
        trip = plan_trip(system, "a", "b", 0.5, 3.0, 9.0, model="continuous")
        y, h = [*trip.start.position, *trip.start.velocity], 3.0 / 20_000
        for step in range(20_000):  # leapfrog, unlike the brick
            push = trip.departure_push if step < 10_000 else trip.arrival_push
            y[:3] = [p + h / 2 * v for p, v in zip(y, y[3:])]
            pull = math.hypot(*y[:3]) ** -3
            y[3:] = [v + h * (a / 1.5 - pull * p) for p, v, a in zip(y, y[3:], push)]
            y[:3] = [p + h / 2 * v for p, v in zip(y, y[3:])]
            if step == 6_999:
                self.near(trip_state(system, trip, 0.5 + 1.05).position, y[:3], 1e-4)
        goal = system.state("b", trip.arrival)
        self.near(y[:3], goal.position, 1e-4)
        self.near(y[3:], goal.velocity, 1e-4)
        self.near(trip_state(system, trip, trip.arrival).position, goal.position, 1e-8)
        self.assertEqual(trip.push_seconds, trip.duration)

    def test_continuous_matches_straight_when_the_star_hardly_matters(self):
        straight, steady = (fastest_trip(solar(), "earth", "mars", 0, 1.0, 1e9, shortest=2 * DAY,
                                         longest=20 * DAY, trials=20, model=model)
                            for model in ("straight", "continuous"))
        self.assertAlmostEqual(steady.duration / straight.duration, 1, delta=0.03)

    def test_continuous_weak_engine_needs_more_time(self):
        quick, slow = (fastest_trip(solar(), "earth", "mars", 0, push, 1e9, shortest=50 * DAY,
                                    longest=500 * DAY, trials=30, model="continuous")
                       for push in (0.005, 0.002))
        self.assertLess(quick.duration, slow.duration)
        self.assertFalse(plan_trip(solar(), "earth", "mars", 0, 60 * DAY, 0.001,
                                   model="continuous").feasible)

    def test_weak_engine_is_reported_not_hidden(self):
        for model in ("arc", "straight"):
            weak = plan_trip(solar(), "earth", "mars", 0, 30 * DAY, 0.001, model=model)
            self.assertFalse(weak.feasible)
            self.assertGreater(weak.push_seconds, weak.duration)
            self.assertTrue(plan_trip(solar(), "earth", "mars", 0, 30 * DAY, 1.0, model=model).feasible)

    def test_constant_push_all_the_way(self):
        found = fastest_trip(solar(), "earth", "mars", 0, 9.81, 1e9,
                             shortest=DAY / 10, longest=30 * DAY, model="straight")
        gap = solar().distance("earth", "mars", 0)
        self.assertAlmostEqual(found.duration / (2 * math.sqrt(gap / 9.81)), 1, delta=0.05)

    def test_fastest_respects_budget_and_can_find_nothing(self):
        def seek(budget, longest):
            return fastest_trip(solar(), "low earth", "low mars", 0, 1.0, budget,
                                shortest=20 * DAY, longest=longest * DAY)
        fast, slow = seek(20_000, 400), seek(8_000, 400)
        self.assertLess(fast.duration, slow.duration)
        self.assertLessEqual(slow.total_speed, 8_000)
        self.assertIsNone(seek(8_000, 40))

    def test_propellant_follows_the_rocket_equation(self):
        self.assertAlmostEqual(propellant(10, 3000 * math.log(2), 3000), 10)
        self.assertEqual(propellant(10, 0, 3000), 0)
        self.assertRaises(ValueError, propellant, 1, 1e9, 1)
        self.assertRaises(ValueError, propellant, 1, -1, 1)
        self.assertRaises(TypeError, propellant, True, 1, 1)

    def test_refusals(self):
        system = solar()
        for args in (("earth", "moon", 0, DAY, 1), ("earth", "earth", 0, DAY, 1), ("sun", "mars", 0, DAY, 1),
                     ("earth", "mars", 0, 0, 1), ("earth", "mars", 0, DAY, 0)):
            self.assertRaises(ValueError, plan_trip, system, *args)
        self.assertRaises(ValueError, plan_trip, system, "earth", "mars", 0, DAY, 1, model="n-body")
        self.assertRaises(TypeError, plan_trip, system, "earth", "mars", 0, True, 1)
        self.assertRaises(TypeError, plan_trip, None, "earth", "mars", 0, 1, 1)
        trip = plan_trip(system, "earth", "mars", 1e9 / 3, 1e7 / 7, 1)
        trip_state(system, trip, trip.arrival)
        self.assertRaises(ValueError, trip_state, system, trip, trip.arrival + 1)
        self.assertRaises(ValueError, coast, State((0, 0, 0), (1, 0, 0)), 1, 1)


if __name__ == "__main__":
    unittest.main()
