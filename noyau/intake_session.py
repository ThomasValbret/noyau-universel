"""X1 v1, serialized host for a single functional reserve and portion stream.

Transfer exclusive use of the reserve and the current resource state to this
session. Only the signal and proposal cross the decision boundary. All other
reads (including the activity and the transit) are private host diagnostics.
"""
from __future__ import annotations

from dataclasses import dataclass

from .activities import Milestone
from .contracts import ContractError, StableId, checked_id, checked_int
from .functional_reserve import Balance, FunctionalReserve, Intake, IntakeConfirmation
from .intake_activity import PORTION, portion_activity
from .resource_actions import ResourceState
from .resource_activities import ResourceActivity
from .temporal import Instant


@dataclass(frozen=True, slots=True, eq=False)
class Transit:
    """Local receipt of a committed F06 export, valid by identity only."""
    activity: StableId
    milestone: Milestone
    items: int
    intake: Intake
    unit: str = PORTION.unit
    conversion: str = "x1.portion-to-points/v1"


@dataclass(frozen=True, slots=True)
class Delivery:
    """V's actual credit and discarded excess, both in functional points."""
    transit: Transit
    credited: int
    excess: int
    status: str


@dataclass(frozen=True, slots=True)
class Step:
    reached_at: Instant
    reason: str
    balance: Balance | None
    transit: Transit | None
    external_due: bool


@dataclass(frozen=True, slots=True)
class _Published:
    work: ResourceActivity
    transit: Transit | None = None


class IntakeSession:
    """One explicit step per call. No automatic decision, retry or resumption."""

    def __init__(self, reserve: FunctionalReserve, resources: ResourceState, *,
                 source: str, durations: tuple[int, int], points: int,
                 agent: StableId | None = None):
        if type(reserve) is not FunctionalReserve:
            raise TypeError("Expected the required FunctionalReserve")
        if reserve.read().profile.source_id != StableId("x1.bin", source):
            raise ContractError("foreign_source", "Reserve stream must name the source bin")
        self._reserve = reserve
        self._source = source
        self._durations = durations
        self._points = checked_int(points, "points per portion", 1)
        self._published = _Published(self._ready(resources))
        self._number = 1
        self._occurrence = StableId("x1.activity", str(self._number))
        self._last_request = None
        self._attempts = 0
        self._prepared = None
        self._decision = self._signal = None
        self._control = None
        if agent is not None:
            from .decisions import Control
            self._control = Control(checked_id(agent, "agent"))

    def _ready(self, resources):
        state = self._reserve.read()
        return portion_activity(state.profile.clock, state.now, resources,
                                source=self._source, durations=self._durations)

    @property
    def work(self):
        return self._published.work

    @property
    def pending(self):
        return self._published.transit

    @property
    def occurrence(self):
        return self._occurrence

    def read(self):
        return self._reserve.read()

    def signal(self, *, disclose=False):
        return self._reserve.signal(disclose=disclose)

    def _settled(self):
        if self.pending is not None:
            raise ContractError("pending_intake", "Confirm the current export first")

    def change_rate(self, rate):
        """Apply an actual host input at the reached date, after delivery."""
        self._settled()
        return self._reserve.change_rate(self.read().now, rate)

    def renew(self):
        """Bind a fresh occurrence to the actual remaining resources."""
        self._settled()
        if self.work.activity.mode not in ("completed", "cancelled"):
            raise ContractError("unfinished_activity", "Finish or cancel before renewal")
        self._published = _Published(self._ready(self.work.state))
        self._number += 1
        self._occurrence = StableId("x1.activity", str(self._number))
        self._signal = None

    def choose(self, *, disclose: bool, budget: int):
        """Install F09.1 control even on wait/incomplete, never forward implicitly."""
        self._settled()
        if self._control is None:
            raise ContractError("script_mode", "No agent configured")
        if self.work.activity.mode != "ready":
            raise ContractError("not_ready", "No open occurrence")
        from .decisions import Action, Candidate, DecisionView, Policy, decide

        now = self.read().now
        signal = self.signal(disclose=disclose)
        # No private reserve ID, revision or value in a withheld observation.
        preference = None if signal is None else int(signal.needed)
        action = Action(StableId("x1", "service"), self.occurrence, StableId("x1", "start"))
        # One projection adopted per date. V's unbounded revision stays
        # inside the retained signal, never narrowed to F09's int64.
        view = DecisionView(self._control.agent, StableId("x1", "provider"), now.ticks,
                            now, now, Instant(now.clock_id, now.ticks + 1), True,
                            (Candidate(action, 0, preference),))
        decision = decide(self._control, Policy(StableId("x1", "need"), 1, 1),
                          view, at=now, budget=budget)
        if decision.status != "refused":
            self._control, self._decision, self._signal = decision.control, decision, signal
        return decision

    def submit(self, proposal, *, permitted: bool, disclose: bool):
        """Only this exact pending local proposal can address this occurrence."""
        self._settled()
        if (proposal is None or self._signal is None or self._decision is None
                or proposal is not self._decision.proposal):
            raise ContractError("foreign_proposal", "Expected the current proposal")
        if (proposal.at != self.read().now or proposal.action.occurrence != self.occurrence
                or self._signal != self.signal(disclose=disclose)):
            raise ContractError("stale_view", "Re-evaluate from a fresh authorized signal")
        return self._start(permitted)

    def script(self, *, permitted: bool):
        """Immediate host command, no decision provider or observation required."""
        self._settled()
        if self._control is not None:
            raise ContractError("agent_mode", "Agent failure cannot select script mode")
        return self._start(permitted)

    def _start(self, permitted):
        if type(permitted) is not bool:
            raise TypeError("Expected an explicit permission")
        if self._last_request == self.read().now:
            raise ContractError("request_budget", "One submission per date")
        if self.work.activity.mode != "ready":
            raise ContractError("not_ready", "No open occurrence")
        self._last_request = self.read().now
        if not permitted:
            return "permission_denied"
        # Ensure both occurrence numbers are representable before reservation.
        checked_int(self.read().last_occurrence + 2, "intake stream", 1)
        plan = self.work.prepare_start()
        if plan.accepted:
            self._published = _Published(self.work.commit(plan))
        return plan.reason

    def cancel(self, occurrence: StableId):
        self._settled()
        if occurrence is not self.occurrence:
            raise ContractError("foreign_activity", "Cannot cancel an old occurrence")
        self._published = _Published(self.work.commit(self.work.prepare_cancel()))

    def advance(self, target: Instant, *, external: Instant | None = None,
                max_events: int = 1) -> Step:
        """Advance at most one useful frontier. External is a rendezvous only."""
        self._settled()
        now = self.read().now
        if now.compare(target) > 0 or (external is not None and now.compare(external) > 0):
            raise ContractError("past_time", "Past targets or rendezvous are invalid")
        checked_int(max_events, "max_events", 0, 1)
        dates = (target, external, self.work.activity.next_event_at, self._reserve.next_due())
        at = min((date for date in dates if date is not None), key=lambda date: date.ticks)
        plan = self.work.prepare_advance(at, max_events=max_events)
        if not plan.accepted:
            return Step(now, plan.reason, None, None, False)

        # Nothing in the native candidate is published yet. Both exact
        # partners stop at 'at' because it includes their first due date.
        candidate = self.work.commit(plan)
        transit = None
        if plan.events:
            event, = plan.events
            effect, = plan.effects
            exchange, = effect.resource_plan.transformation.exchanges
            state = self.read()
            profile = state.profile
            intake = Intake(profile.reserve_id, profile.source_id, state.last_occurrence + 1,
                            event.at, profile.unit, exchange.quantity * self._points)
            transit = Transit(self.occurrence, event, exchange.quantity, intake)
        publication = _Published(candidate, transit)
        balance = self._reserve.advance(at)
        reached = balance.after.now
        if reached != at:
            # An earlier stop invalidates the future export. Nothing is due
            # in F06 before 'at', so settle only the shorter interval.
            short = self.work.prepare_advance(reached, max_events=0)
            publication = _Published(self.work.commit(short))
        self._published = publication
        self._attempts = 0
        if self.pending is not None:
            reason = "delivery"
        elif reached == external:
            reason = "external"
        elif balance.entered_need or balance.emptied or reached != target:
            reason = "reserve"
        else:
            reason = "target"
        return Step(reached, reason, balance, self.pending, reached == external)

    def confirm(self, transit: Transit, *, accepted: bool) -> Delivery:
        """One attempt per call. A refusal/fault never undoes or repeats F06."""
        if transit is None or transit is not self.pending:
            raise ContractError("foreign_transit", "Expected the exact outstanding export")
        confirmation = IntakeConfirmation(transit.intake, accepted)
        # An acknowledgement can be lost after V published the credit.
        # Only this session writes this stream and no later export can pass.
        if self.read().last_occurrence == transit.intake.occurrence:
            plan = self._prepared
            status = "already_applied"
        else:
            if self._attempts >= 2:
                raise ContractError("confirmation_budget", "Outstanding transfer remains blocked")
            self._attempts += 1
            plan = self._reserve.prepare_intake(transit.intake)
            self._prepared = plan
            self._reserve.apply_intake(plan, confirmation=confirmation)
            status = "applied"
        receipt = Delivery(transit, plan.credited, plan.excess, status)
        self._published = _Published(self.work)
        self._prepared = None
        return receipt
