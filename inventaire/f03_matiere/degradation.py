"""Reduced, configurable wear model derived from condition-loss arithmetic."""
from dataclasses import dataclass
from ..numeric import scalar


@dataclass(frozen=True)
class WearLaw:
    use_lifetime: float | None = None
    storage_lifetime: float | None = None
    exposure_rate: float = 0.0  # fractional condition loss per unit time and hazard

    def __post_init__(self):
        for name in ("use_lifetime","storage_lifetime","exposure_rate"):
            value = getattr(self,name)
            if value is None and name != "exposure_rate":
                continue
            value = scalar(value)
            if value < 0 or (name != "exposure_rate" and value == 0):
                raise ValueError("invalid wear parameter")
            object.__setattr__(self,name,value)

    def condition(self, initial, duration, *, use_fraction, preserved, hazards=()):
        """Condition in [0,1]; time unit is shared by durations and lifetimes.

        Hazards are explicit applicable identifiers, counted once each. No
        default material classification or empirical constants.
        """
        initial,duration,use_fraction = map(scalar,(initial,duration,use_fraction))
        if not 0 <= initial <= 1 or duration < 0 or not 0 <= use_fraction <= 1:
            raise ValueError("invalid condition, duration or use fraction")
        if type(preserved) is not bool:
            raise TypeError("preserved must be boolean")
        rate = (use_fraction/self.use_lifetime if self.use_lifetime else 0)
        if not preserved and self.storage_lifetime:
            rate += 1/self.storage_lifetime
        rate += len(set(hazards))*self.exposure_rate
        return max(0.,initial-scalar(duration*rate))
