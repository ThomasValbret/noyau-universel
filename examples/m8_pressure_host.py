"""M8/v1 example host policy for a late pressure report."""

from dataclasses import dataclass

from examples.m8_pressure import _positive, assess, gate
from noyau.condition_dispatch import ConditionedAssignments
from noyau.conditions import ConditionEvidence
from noyau.contracts import ContractError, StableId, checked_id


@dataclass(frozen=True, slots=True)
class ChamberSetting:
    """Current binding supplied by the host for one optical measurement."""

    subject: StableId
    context: StableId
    producer: StableId
    reference: StableId
    volume_m3: float

    def __post_init__(self):
        for name in ("subject", "context", "producer", "reference"):
            checked_id(getattr(self, name), name)
        object.__setattr__(self, "volume_m3", _positive(self.volume_m3, "volume_m3"))


@dataclass(frozen=True, slots=True)
class PressureReport:
    evidence: ConditionEvidence
    volume_m3: float

    def __post_init__(self):
        if type(self.evidence) is not ConditionEvidence:
            raise TypeError("expected an exact condition evidence")
        object.__setattr__(self, "volume_m3", _positive(self.volume_m3, "volume_m3"))


def assess_report(stock, gas_bin, *, volume_m3, **inputs) -> PressureReport:
    """Preserve the volume of the original calculation with its evidence."""
    volume = _positive(volume_m3, "volume_m3")
    evidence = assess(stock, gas_bin, volume_m3=volume, **inputs)
    return PressureReport(evidence, volume)


def prepare_report(queue: ConditionedAssignments, setting: ChamberSetting, report: PressureReport):
    """Validate an attributed report before asking C05m to prepare publication."""
    if (type(queue) is not ConditionedAssignments or type(setting) is not ChamberSetting
            or type(report) is not PressureReport):
        raise TypeError("expected an exact queue, chamber setting and pressure report")
    evidence = report.evidence
    source = evidence.source
    name = gate(setting.subject)
    if (evidence.name != name or source.subject != setting.subject or source.context != setting.context
            or source.origin.source != setting.producer or source.origin.kind != "input"
            or source.basis != "rule"):
        raise ContractError("pressure_provenance", "Pressure report does not match the host binding")
    if report.volume_m3 != setting.volume_m3:
        raise ContractError("pressure_volume", "Pressure report uses a different chamber volume")
    if source.reference != setting.reference:
        raise ContractError("pressure_configuration", "Pressure report uses a different rule configuration")
    source.observed_at.compare(queue.now)
    current = queue.conditions.read(name).entry
    if current is not None and source.observed_at.compare(current.evidence.source.observed_at) < 0:
        raise ContractError("pressure_superseded", "A later observation is already recorded")
    return queue.prepare_record(evidence, expected=current.ticket if current is not None else None)
