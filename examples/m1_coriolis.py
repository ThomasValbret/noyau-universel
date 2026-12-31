"""M1 contract example. Supply a pure sample, never a game or an implicit field."""

from collections.abc import Callable
from math import isfinite

from noyau.mechanics import BodyState, StepResult, UniformAcceleration, integrate

Vector = tuple[float, float, float]
Sample = Callable[[Vector, Vector], Vector]  # (rad/s, relative m/s) -> m/s²


def propose(body: BodyState, seconds: float, *, frame: str, omega: Vector,
            unit: str, sample: Sample) -> StepResult:
    """Freeze a supplied Coriolis term for one C04a proposal in local axes.

    The host supplies simultaneous inputs and splits at any discontinuity.
    For the disabled profile call integrate directly, without this contribution.
    """
    if type(body) is not BodyState:
        raise TypeError("expected a C04a body")
    if frame != body.frame or unit != "rad/s":
        raise ValueError("convert rotation to the body's frame and rad/s first")
    if type(omega) is not tuple or len(omega) != 3 or any(
        type(x) not in (int, float) for x in omega
    ):
        raise TypeError("expected three angular velocity components")
    try:
        rotation = tuple(map(float, omega))
    except OverflowError:
        raise ValueError("angular velocity outside float range") from None
    if not all(map(isfinite, rotation)):
        raise ValueError("non-finite angular velocity")
    acceleration = sample(rotation, body.velocity)
    load = UniformAcceleration("coriolis", acceleration, frame)
    return integrate(body, seconds, accelerations=(load,))


def example() -> StepResult:
    """One hand-computed fixture on a rotating table, without a field solver."""
    slider = BodyState("slider", 2, (3, 0, 0), "table")

    def fixture(omega, velocity):
        if (omega, velocity) != ((0, 0, 0.5), (3, 0, 0)):
            raise ValueError("sample unavailable for these inputs")
        return (0, -3, 0)

    return propose(slider, 1 / 128, frame="table", omega=(0, 0, 0.5),
                   unit="rad/s", sample=fixture)


if __name__ == "__main__":
    step = example()
    print("v (m/s)", step.after.velocity, "delta (m)", step.delta)
