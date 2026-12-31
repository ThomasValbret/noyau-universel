"""F09.1, controlled inputs only. Run with python -m examples.limited_decision."""
from noyau.contracts import StableId
from noyau.decisions import Action, Candidate, Control, DecisionView, Policy, decide
from noyau.temporal import Clock


def example():
    clock = Clock(StableId("clock", "local"), StableId("epoch", "origin"))
    agent = StableId("agent", "7")
    policy = Policy(StableId("policy", "threshold"), version=1, minimum=4)
    request = Action(StableId("service", "work"), StableId("activity", "A.2"),
                     StableId("operation", "enqueue"), ((StableId("parameter", "units"), 2),))
    view = DecisionView(agent, StableId("fixture", "desk"), 3, clock.instant(2),
                        clock.instant(5), clock.instant(12), True, (Candidate(request, 0, 4),))
    waiting = decide(Control(agent), policy, view, at=clock.instant(3), budget=1)
    choice = decide(waiting.control, policy, view, at=waiting.wake_at, budget=1)
    return waiting, choice


if __name__ == "__main__":
    wait, decision = example()
    print(wait.reason, wait.wake_at.ticks)
    print(decision.status, decision.proposal.action.occurrence.value, decision.at.ticks)
