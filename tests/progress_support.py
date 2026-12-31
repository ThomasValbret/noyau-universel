"""Abstract C05s fixtures, not a reference algorithm or game scenario."""
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.assignment_dispatch import AssignmentQueue
from noyau.condition_dispatch import ConditionedAssignments
from noyau.activity_supervision import WorkGuard, SupervisionPolicy
from noyau.supervised_progress import ProgressRequest, ProgressLimits, ExternalBoundary
from condition_support import adopt, enqueue, evidence
from dispatch_support import group, job


def fixture(*, kind="fixed", pause_policy="hold", amounts=(1, 3), names=("A",),
            shared=False, raw=20, capacity=100, end=None, value=True, record=True, rate=None):
    g, handles = group(raw=raw, capacity=capacity), {}
    for i, name in enumerate(names):
        work = tuple(2 * n for n in amounts) if kind == "work" else amounts
        g, handles[name] = job(g, name, amounts=work,
            means=(0 if shared else i,), policy=pause_policy, reserve=6, cost=2,
            rate=(2 if rate is None else rate) if kind == "work" else None)
    o = ConditionedAssignments(AssignmentQueue(ActivityDispatch(g, DispatchPolicy("fifo", "bypass"))))
    if record:
        o = adopt(o, "record", evidence(o.conditions, value=value, end=end))
    for handle in handles.values():
        o, _ = enqueue(o, handle)
    return adopt(o, "dispatch"), handles


def policy(handle, *, on_false="cancel", on_unknown="pause"):
    return SupervisionPolicy([WorkGuard(handle, ["g"], on_false, on_unknown)])


def request(owner, target=8, *, external=None, **limits):
    c = owner.conditions.clock
    stop = None if external is None else ExternalBoundary("host-event", c.instant(external))
    return ProgressRequest(c.instant(target), stop, ProgressLimits(**limits))


def facts(owner, handle):
    r = owner.group.state.resources
    return (owner.now.ticks, owner.group.read(handle).mode,
            r.stock.bins["raw"].quantity, r.stock.bins["piece"].quantity,
            r.reserved("raw"), bool(owner.group.leases))
