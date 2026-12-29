"""Abstract fixtures only; neither empirical parameters nor a game scenario."""
from noyau.conditions import ConditionBook, ConditionEvidence, EvidenceSource
from noyau.condition_dispatch import ConditionedAssignments
from noyau.contracts import Origin, StableId
from assignment_support import queue


def sid(value):
    return StableId("evidence-test", value)


def origin(value="input"):
    return Origin("input", sid("source"), sid(value))


def evidence(book, name="g", value=True, *, observed=0, available=0, start=None, end=None,
             reference="record", basis="declaration"):
    clock = book.clock
    source = EvidenceSource(basis, origin(), sid(reference), sid("subject"), sid("context"),
                            clock.instant(observed), clock.instant(available))
    return ConditionEvidence(name, value, source, clock.instant(observed if start is None else start),
                             None if end is None else clock.instant(end))


def owner(**kwargs):
    q, handles = queue(**kwargs)
    return ConditionedAssignments(q), handles


def adopt(obj, method, *args, **kwargs):
    plan = getattr(obj, "prepare_" + method)(*args, **kwargs)
    assert plan.accepted, plan.reason
    return obj.commit(plan)


def enqueue(obj, handle, alternatives=None, **request):
    plan = obj.prepare_enqueue(handle, alternatives, **request)
    assert plan.accepted, plan.reason
    return obj.commit(plan), plan.ticket


def update(obj, method, *args, **kwargs):
    step = getattr(obj.queue.dispatch, "prepare_" + method)(*args, **kwargs)
    return adopt(obj, "update", obj.queue.prepare_update(step))


def control(obj, method, *args, **kwargs):
    return update(obj, "group", getattr(obj.group, "prepare_" + method)(*args, **kwargs))


def advance(obj, tick):
    return adopt(obj, "advance", obj.conditions.clock.instant(tick))
