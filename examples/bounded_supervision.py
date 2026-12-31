"""C05s technical consumer: an expiry, a bounded pass, an external handoff.

Uses the small C05r material fixture, not a game scenario or a safety model.
No external report is actually received by this example: its renewal is an
explicit host declaration, kept distinct from the passive external marker.
"""
import json

from examples.supervised_work import make_owner, snapshot, sid, commit
from noyau.activity_supervision import WorkGuard, SupervisionPolicy
from noyau.conditions import ConditionEvidence, EvidenceSource
from noyau.contracts import Origin
from noyau.supervised_progress import (
    ExternalBoundary, ProgressLimits, ProgressRequest, prepare_progress, adopt_progress,
)


def execute(owner, policy, request):
    plan = prepare_progress(owner, policy, request)
    if not plan.accepted:
        raise RuntimeError(f"Progress refused at {plan.attempted_at}: {plan.reason}")
    return adopt_progress(owner, plan, policy=policy, request=request), plan


def describe(owner, handle, plan):
    return {**snapshot(owner, handle), "reason": plan.reason, "complete": plan.complete,
            "target_reached": plan.target_reached,
            "supervision_pending": plan.supervision_pending,
            "frontiers": [str(row.at.ticks) for row in plan.frontiers],
            "new_events": plan.event_count}


def run():
    owner, handle = make_owner()  # at tick 1, one product is already acquired
    clock = owner.conditions.clock
    policy = SupervisionPolicy([WorkGuard(handle, ["g"], "cancel", "pause")])
    stopped, stop_plan = execute(owner, policy, ProgressRequest(clock.instant(8)))
    bounded, bounded_plan = execute(owner, policy,
        ProgressRequest(clock.instant(8), limits=ProgressLimits(max_frontiers=0)))
    handed, handoff_plan = execute(owner, policy,
        ProgressRequest(clock.instant(8), ExternalBoundary("declared-input", clock.instant(2))))
    # The marker did not choose or adopt this judgment. The application does.
    source = EvidenceSource("declaration", Origin("input", sid("host"), sid("renewal")),
        sid("renewed-report"), sid("subject"), sid("context"), clock.instant(2), clock.instant(2))
    renewal = ConditionEvidence("g", True, source, clock.instant(2), clock.instant(9))
    renewed = commit(handed, "record", renewal, expected=handed.conditions.entries["g"].ticket)
    # Remove the handoff only after the external phase has actually been handled.
    finished, final_plan = execute(renewed, policy, ProgressRequest(clock.instant(8)))
    return {"expiry": describe(stopped, handle, stop_plan),
            "zero_future_budget": describe(bounded, handle, bounded_plan),
            "external_handoff": describe(handed, handle, handoff_plan),
            "after_explicit_renewal": describe(finished, handle, final_plan)}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True))
