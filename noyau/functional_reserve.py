"""F07.1 v1 — one functional reserve, integer points per local tick.

The host serializes calls, authorizes disclosure and attests external effects.
Only this instance's current state and occurrence cursor are published together.
"""

from dataclasses import InitVar, dataclass, replace

from .contracts import INT64_MAX, ContractError, StableId, checked_id, checked_int
from .temporal import Clock, Instant


@dataclass(frozen=True, slots=True)
class ReserveProfile:
    reserve_id: StableId
    source_id: StableId
    unit: StableId
    clock: Clock
    capacity: int
    threshold: int

    def __post_init__(self):
        checked_id(self.reserve_id, "reserve_id")
        checked_id(self.source_id, "source_id")
        checked_id(self.unit, "unit")
        if type(self.clock) is not Clock:
            raise TypeError("Expected Clock")
        checked_int(self.capacity, "capacity", 1)
        checked_int(self.threshold, "threshold", 0, self.capacity - 1)


@dataclass(frozen=True, slots=True)
class ReserveState:
    profile: ReserveProfile
    now: Instant
    value: int
    rate: int
    revision: int = 0
    last_occurrence: int = 0

    @property
    def needed(self) -> bool:
        return self.value <= self.profile.threshold


@dataclass(frozen=True, slots=True)
class NeedSignal:
    reserve_id: StableId
    at: Instant
    revision: int
    needed: bool


@dataclass(frozen=True, slots=True)
class Balance:
    after: ReserveState
    spent: int
    deficit: int
    entered_need: bool
    emptied: bool


@dataclass(frozen=True, slots=True)
class Intake:
    reserve_id: StableId
    source_id: StableId
    occurrence: int
    at: Instant
    unit: StableId
    amount: int

    def __post_init__(self):
        checked_id(self.reserve_id, "reserve_id")
        checked_id(self.source_id, "source_id")
        checked_id(self.unit, "unit")
        checked_int(self.occurrence, "occurrence", 1)
        checked_int(self.amount, "amount", 1)
        if type(self.at) is not Instant:
            raise TypeError("Expected Instant")


@dataclass(frozen=True, slots=True)
class IntakeConfirmation:
    intake: Intake
    accepted: bool

    def __post_init__(self):
        if type(self.intake) is not Intake or type(self.accepted) is not bool:
            raise TypeError("Expected Intake and explicit boolean confirmation")


_ISSUED = object()


@dataclass(frozen=True, slots=True, eq=False)
class PreparedIntake:
    """Local proposal only. The issue marker is not a security boundary."""

    before: ReserveState
    intake: Intake
    credited: int
    excess: int
    _issued: InitVar[object | None] = None

    def __post_init__(self, _issued):
        if _issued is not _ISSUED:
            raise ContractError("invalid_plan", "Use prepare_intake")


class FunctionalReserve:
    """Single writer, one ordered intake stream, no persistence or scheduler."""

    def __init__(self, profile: ReserveProfile, *, now: Instant, value: int, rate: int):
        if type(profile) is not ReserveProfile:
            raise TypeError("Expected ReserveProfile")
        if type(now) is not Instant or now.clock_id != profile.clock.id:
            raise ContractError("clock_mismatch", "Expected an instant on the profile clock")
        checked_int(value, "value", 0, profile.capacity)
        checked_int(rate, "rate", 0)
        self._state = ReserveState(profile, now, value, rate)

    def read(self) -> ReserveState:
        """Private host view, never an automatic observation by another party."""
        return self._state

    def signal(self, *, disclose: bool = False) -> NeedSignal | None:
        if type(disclose) is not bool:
            raise TypeError("Expected an explicit disclosure decision")
        if not disclose:
            return None
        state = self._state
        return NeedSignal(state.profile.reserve_id, state.now, state.revision, state.needed)

    def next_due(self) -> Instant | None:
        """First future entry into need or exhaustion in the clock's range."""
        state = self._state
        if not state.rate or not state.value:
            return None
        limit = 0 if state.needed else state.profile.threshold
        delay = (state.value - limit + state.rate - 1) // state.rate
        tick = state.now.ticks + delay
        return state.profile.clock.instant(tick) if tick <= INT64_MAX else None

    def advance(self, target: Instant) -> Balance:
        """Stop at the first boundary, even when the host asks to go further."""
        return self._settle(target, None)

    def change_rate(self, at: Instant, rate: int) -> Balance:
        """Settle through at with the old rate or reject the whole operation."""
        return self._settle(at, checked_int(rate, "rate", 0))

    def _settle(self, target: Instant, new_rate: int | None) -> Balance:
        state = self._state
        if state.now.compare(target) > 0:
            raise ContractError("past_time", "Cannot settle backwards")
        due = self.next_due()
        if due is not None and due.ticks < target.ticks:
            if new_rate is not None:
                raise ContractError("boundary_pending", "Advance to the earlier boundary first")
            target = due

        demand = state.rate * (target.ticks - state.now.ticks)
        spent = min(state.value, demand)
        rate = state.rate if new_rate is None else new_rate
        after = state
        if target != state.now or rate != state.rate:
            after = replace(state, now=target, value=state.value - spent, rate=rate,
                            revision=state.revision + 1)
        balance = Balance(after, spent, demand - spent,
                          entered_need=not state.needed and after.needed,
                          emptied=state.value > 0 and after.value == 0)
        self._state = after
        return balance

    def prepare_intake(self, intake: Intake) -> PreparedIntake:
        if type(intake) is not Intake:
            raise TypeError("Expected Intake")
        state = self._state
        profile = state.profile
        if (intake.reserve_id != profile.reserve_id or intake.source_id != profile.source_id
                or intake.unit != profile.unit):
            raise ContractError("foreign_intake", "Wrong reserve, source or unit")
        if state.now.compare(intake.at) != 0:
            raise ContractError("stale_intake", "Intake must be dated at the current instant")
        if intake.occurrence <= state.last_occurrence:
            raise ContractError("replayed_intake", "Occurrence already closed")
        credit = min(intake.amount, profile.capacity - state.value)
        return PreparedIntake(state, intake, credit, intake.amount - credit, _ISSUED)

    def apply_intake(self, plan: PreparedIntake, *, confirmation: IntakeConfirmation) -> ReserveState:
        """Commit a matching external declaration, including any discarded excess."""
        if type(plan) is not PreparedIntake or type(confirmation) is not IntakeConfirmation:
            raise TypeError("Expected a local plan and an IntakeConfirmation")
        if plan.before is not self._state:
            raise ContractError("stale_plan", "State changed or belongs to another instance")
        if confirmation.intake != plan.intake:
            raise ContractError("confirmation_mismatch", "Confirmed intake differs from proposal")
        if not confirmation.accepted:
            raise ContractError("intake_refused", "External source refused the intake")
        state = self._state
        self._state = replace(state, value=state.value + plan.credited,
                              revision=state.revision + 1, last_occurrence=plan.intake.occurrence)
        return self._state
