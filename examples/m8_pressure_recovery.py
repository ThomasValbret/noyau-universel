"""M8/v1 example recovery when the active setting reference is missing."""

from dataclasses import replace

from examples.m8_pressure import _positive, gate
from noyau.condition_dispatch_state import RestoredConditionedAssignments, restore_conditioned
from noyau.contracts import ContractError, Origin, StableId


def restore_without_active_reference(checkpoint: dict, *, chamber: StableId, volume_m3: float,
                                     origin: Origin) -> RestoredConditionedAssignments:
    """Reopen a queue after withdrawing this chamber's unverified judgment."""
    name = gate(chamber)
    _positive(volume_m3, "volume_m3")
    restored = restore_conditioned(checkpoint)
    reading = restored.owner.conditions.read(name)
    if reading.status in ("missing", "invalidated"):
        return restored

    plan = restored.owner.prepare_invalidate(
        restored.condition_tickets[name], "pressure-setting-unavailable", origin
    )
    if not plan.accepted:
        raise ContractError(plan.reason, "Could not withdraw the unverified pressure judgment")
    return replace(restored, owner=restored.owner.commit(plan))
