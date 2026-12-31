"""M1 boundary and independent acceptance vectors. No provider in the package."""

import math
import sys
import unittest

from examples.m1_coriolis import example, propose
from noyau.mechanics import BodyState, UniformAcceleration, integrate


# Hand-derived from F04 §5. No results taken from either candidate.
# Local right-handed axes: omega (rad/s), relative v (m/s), term (m/s²).
ZERO = (0, 0, 0)
CASES = (
    (ZERO, (3, -1, 2), ZERO),
    ((1, -2, 4), ZERO, ZERO),
    ((1, 2, 3), (-2, -4, -6), ZERO),
    ((0, 0, 0.5), (3, 0, 0), (0, -3, 0)),
    ((0, 0, -0.5), (3, 0, 0), (0, 3, 0)),
    ((0, 0, 0.5), (-3, 0, 0), (0, 3, 0)),
    ((1, 2, 3), (4, -1, 2), (-14, -20, 18)),
    ((0.1, 0.2, 0.3), (0.4, -0.1, 0.2), (-0.14, -0.2, 0.18)),
    ((1, 1, 0), (1, 1 + 2**-30, 0), (0, 0, -(2**-29))),
)


def check_samples(sample):
    """Reusable conformance check for an explicitly supplied real provider."""
    for omega, velocity, expected in CASES:
        body = BodyState("mobile", 5, velocity, "local")
        step = propose(body, 1 / 128, frame="local", omega=omega, unit="rad/s", sample=sample)
        for actual, target in zip(step.acceleration, expected, strict=True):
            if not math.isclose(actual, target, rel_tol=1e-12, abs_tol=1e-14):
                raise AssertionError((omega, velocity, step.acceleration, expected))


class CoriolisContractTests(unittest.TestCase):
    def setUp(self):
        self.body = BodyState("mobile", 5, (4, -1, 2), "local")
        self.inputs = dict(frame="local", omega=(1, 2, 3), unit="rad/s")

    def test_table_fixture_and_real_consumer(self):
        step = example()
        self.assertEqual(step.after.velocity, (3, -3 / 128, 0))
        self.assertEqual(step.delta, (3 / 128, -3 / 16384, 0))
        self.assertEqual(step.accelerations, (UniformAcceleration("coriolis", (0, -3, 0), "table"),))
        self.assertEqual(step.net_force, ZERO)
        self.assertEqual(step.net_impulse, ZERO)

    def test_vector_invariants_and_adapter_wiring(self):
        fixtures = {}
        for omega, velocity, expected in CASES:
            self.assertAlmostEqual(math.sumprod(omega, expected), 0, delta=1e-14)
            self.assertAlmostEqual(math.sumprod(velocity, expected), 0, delta=1e-14)
            fixtures[omega, velocity] = expected
        check_samples(lambda omega, velocity: fixtures[omega, velocity])

    def test_read_twice_then_sample_the_new_velocity_only_on_request(self):
        calls = []

        def observe(omega, velocity):
            calls.append((omega, velocity))
            if velocity == (4, -1, 2):
                return (-14, -20, 18)
            raise LookupError("new sample required")

        first = propose(self.body, 1 / 128, sample=observe, **self.inputs)
        self.assertEqual(first, propose(self.body, 1 / 128, sample=observe, **self.inputs))
        self.assertIs(first.before, self.body)
        self.assertEqual(self.body, BodyState("mobile", 5, (4, -1, 2), "local"))
        self.assertEqual(first.after.velocity, (3.890625, -1.15625, 2.140625))
        self.assertEqual(first.after.mass, 5)
        self.assertEqual(calls, [((1, 2, 3), (4, -1, 2))] * 2)
        with self.assertRaises(LookupError):
            propose(first.after, 1 / 128, sample=observe, **self.inputs)
        self.assertEqual(calls[-1], ((1, 2, 3), first.after.velocity))

    def test_reject_before_sampling(self):
        def forbidden(*args):
            self.fail("sampled invalid inputs")

        for key, value, error in (
            ("unit", "rpm", ValueError), ("frame", "lab", ValueError),
            ("omega", (1, 2), TypeError), ("omega", (True, 1, 2), TypeError),
            ("omega", (0, math.nan, 0), ValueError), ("omega", (0, 0, math.inf), ValueError),
            ("omega", (0, 10**400, 0), ValueError),
        ):
            with self.subTest(key=key, value=value), self.assertRaises(error):
                propose(self.body, 1 / 128, sample=forbidden, **(self.inputs | {key: value}))

    def test_disabled_and_unavailable_are_distinct(self):
        self.assertIs(integrate(self.body, 0.01).after, self.body)
        with self.assertRaises(TypeError):
            propose(self.body, 0.01, sample=None, **self.inputs)

        def unavailable(omega, velocity):
            raise LookupError("missing sample")

        with self.assertRaisesRegex(LookupError, "missing sample"):
            propose(self.body, 0.01, sample=unavailable, **self.inputs)

    def test_invalid_load_or_duration_never_returns_a_step(self):
        for vector, seconds, error in (
            ((0, math.inf, 0), 0.01, ValueError), ((True, 1, 2), 0.01, TypeError),
            ((1, 2), 0.01, TypeError), (ZERO, 0, ValueError),
            (ZERO, math.nextafter(1 / 60, math.inf), ValueError),
        ):
            with self.subTest(vector=vector, seconds=seconds), self.assertRaises(error):
                propose(self.body, seconds, sample=lambda w, v: vector, **self.inputs)

    def test_finite_input_can_overflow_the_real_step(self):
        maximum = sys.float_info.max
        body = BodyState("limit", 1, (maximum, maximum, 0), "local")
        with self.assertRaisesRegex(ValueError, "velocity"):
            propose(body, 1 / 128, frame="local", omega=(0, 0, 0.5), unit="rad/s",
                    sample=lambda w, v: (maximum, -maximum, 0))
        self.assertEqual(body.velocity, (maximum, maximum, 0))
