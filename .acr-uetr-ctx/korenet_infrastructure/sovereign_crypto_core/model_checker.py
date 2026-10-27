"""Enhancement #36 — bounded, deterministic state-machine model checker.

Formal verification for the sovereign core is done by *bounded model checking*:
given a transition system (a set of initial states and a successor function) and
a set of named invariants, exhaustively explore the reachable state space in
deterministic breadth-first order and prove that every reachable state satisfies
every invariant — or return a concrete counterexample *trace* from an initial
state to the first violating state.

"Bounded" and "fail-closed" together are the safety contract: we only ever claim
an invariant *holds* when we have exhaustively explored the reachable states
within the configured bound. If the bound is exhausted before exploration
completes, we refuse to certify (``holds=False``, ``exhaustive=False``) rather
than optimistically assuming the unexplored states are fine.

Fail-closed:
  * an invariant predicate that *raises* is treated as a violation (never
    swallowed);
  * a non-hashable state raises (we cannot dedupe an infinite walk safely);
  * exhausting ``max_states``/``max_depth`` yields a non-exhaustive,
    non-certifying result;
  * empty initial states or empty invariants raise.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Any, Callable, Iterable, List, Optional, Sequence, Tuple

from .errors import SovereignCoreError


class ModelCheckerError(SovereignCoreError):
    code = "MODEL_CHECKER_ERROR"
    category = "infrastructure"


TransitionFn = Callable[[Any], Iterable[Any]]
Predicate = Callable[[Any], bool]
KeyFn = Callable[[Any], str]


@dataclass(frozen=True)
class Invariant:
    name: str
    predicate: Predicate

    def __post_init__(self) -> None:
        if not self.name:
            raise ModelCheckerError("invariant name is required")
        if not callable(self.predicate):
            raise ModelCheckerError("invariant predicate must be callable")


@dataclass(frozen=True)
class ModelCheckResult:
    holds: bool
    exhaustive: bool
    states_explored: int
    max_depth_reached: int
    violated_invariant: Optional[str] = None
    counterexample_trace: Tuple[Any, ...] = ()

    def to_dict(self) -> dict:
        return {
            "holds": self.holds,
            "exhaustive": self.exhaustive,
            "states_explored": self.states_explored,
            "max_depth_reached": self.max_depth_reached,
            "violated_invariant": self.violated_invariant,
            "counterexample_trace": list(self.counterexample_trace),
        }


@dataclass(frozen=True)
class TransitionSystem:
    initial_states: Tuple[Any, ...]
    transition: TransitionFn
    invariants: Tuple[Invariant, ...]
    state_key: KeyFn = repr

    def __post_init__(self) -> None:
        if not self.initial_states:
            raise ModelCheckerError("at least one initial state is required")
        if not self.invariants:
            raise ModelCheckerError("at least one invariant is required")
        if not callable(self.transition):
            raise ModelCheckerError("transition must be callable")


def _require_hashable(state: Any) -> None:
    try:
        hash(state)
    except TypeError as exc:
        raise ModelCheckerError("states must be hashable for cycle detection") from exc


def _check_state(invariants: Sequence[Invariant], state: Any) -> Optional[str]:
    """Return the name of the first violated invariant, or ``None``. A raising
    predicate is a violation (fail-closed)."""
    for inv in invariants:
        try:
            ok = inv.predicate(state)
        except Exception:  # noqa: BLE001 - a raising invariant is a violation
            return f"{inv.name} (raised)"
        if not ok:
            return inv.name
    return None


def check_invariants(
    system: TransitionSystem,
    *,
    max_states: int = 100_000,
    max_depth: int = 10_000,
) -> ModelCheckResult:
    """Exhaustively BFS the reachable state space (within bounds) and verify
    every invariant on every reachable state."""
    if max_states <= 0:
        raise ModelCheckerError("max_states must be positive")
    if max_depth <= 0:
        raise ModelCheckerError("max_depth must be positive")

    # Deterministic ordering of the frontier by state_key.
    initial_sorted = sorted(system.initial_states, key=system.state_key)
    visited: set = set()
    queue: deque = deque()
    parents: dict = {}

    for st in initial_sorted:
        _require_hashable(st)
        if st in visited:
            continue
        visited.add(st)
        parents[st] = None
        queue.append((st, 0))

    def _trace_to(state: Any) -> Tuple[Any, ...]:
        chain: List[Any] = []
        cur: Any = state
        while cur is not None or (chain and parents.get(chain[-1]) is None):
            chain.append(cur)
            nxt = parents.get(cur)
            if nxt is None:
                break
            cur = nxt
        chain.reverse()
        return tuple(chain)

    states_explored = 0
    max_depth_reached = 0

    # Check the initial states first, in deterministic order.
    for st in initial_sorted:
        violated = _check_state(system.invariants, st)
        if violated is not None:
            return ModelCheckResult(
                holds=False,
                exhaustive=True,
                states_explored=states_explored,
                max_depth_reached=0,
                violated_invariant=violated,
                counterexample_trace=(st,),
            )

    while queue:
        state, depth = queue.popleft()
        states_explored += 1
        max_depth_reached = max(max_depth_reached, depth)

        if states_explored > max_states:
            return ModelCheckResult(
                holds=False,
                exhaustive=False,
                states_explored=states_explored - 1,
                max_depth_reached=max_depth_reached,
            )

        if depth >= max_depth:
            # We refuse to explore deeper; cannot certify exhaustively.
            return ModelCheckResult(
                holds=False,
                exhaustive=False,
                states_explored=states_explored,
                max_depth_reached=max_depth_reached,
            )

        try:
            successors = list(system.transition(state))
        except Exception as exc:  # noqa: BLE001
            raise ModelCheckerError(
                f"transition function raised on state {state!r}: {exc}"
            ) from exc

        for succ in sorted(successors, key=system.state_key):
            _require_hashable(succ)
            if succ in visited:
                continue
            violated = _check_state(system.invariants, succ)
            visited.add(succ)
            parents[succ] = state
            if violated is not None:
                return ModelCheckResult(
                    holds=False,
                    exhaustive=True,
                    states_explored=states_explored,
                    max_depth_reached=max(max_depth_reached, depth + 1),
                    violated_invariant=violated,
                    counterexample_trace=_trace_to(succ),
                )
            queue.append((succ, depth + 1))

    return ModelCheckResult(
        holds=True,
        exhaustive=True,
        states_explored=states_explored,
        max_depth_reached=max_depth_reached,
    )


def assert_invariants(
    system: TransitionSystem,
    *,
    max_states: int = 100_000,
    max_depth: int = 10_000,
) -> ModelCheckResult:
    """Like :func:`check_invariants` but raises unless the invariants are
    *proven* to hold exhaustively within the bound (fail-closed)."""
    result = check_invariants(system, max_states=max_states, max_depth=max_depth)
    if not result.holds:
        if not result.exhaustive:
            raise ModelCheckerError(
                "model checking exhausted its bound without certifying "
                f"(states_explored={result.states_explored}, "
                f"max_depth_reached={result.max_depth_reached})"
            )
        raise ModelCheckerError(
            f"invariant violated: {result.violated_invariant}; "
            f"trace={result.counterexample_trace!r}"
        )
    return result
