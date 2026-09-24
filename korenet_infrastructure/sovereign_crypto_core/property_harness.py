"""Enhancement #37 — deterministic property / fuzz testing harness.

A pure-stdlib, fully deterministic property-based testing primitive. Given a
value *generator* and a *property* (a predicate over generated values), the
harness draws a reproducible sequence of cases from a seeded PRNG, and on the
first failing case it *shrinks* the counterexample toward a minimal failing
value so the reported defect is as small as possible.

Determinism is the whole point: the same ``seed`` always produces the same case
sequence and the same shrunk counterexample, so a failure found in CI can be
replayed byte-for-byte locally. There are no threads, no wall-clock, and no
external entropy.

Fail-closed:
  * a property that *raises* is treated as a failing case (a counterexample),
    never swallowed;
  * a property that returns a non-boolean value is a harness error (the caller
    wrote an ambiguous predicate);
  * invalid generator/seed/bounds configuration raises rather than silently
    running zero cases.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any, Callable, Iterator, List, Optional, Sequence

from .errors import SovereignCoreError


class PropertyHarnessError(SovereignCoreError):
    code = "PROPERTY_HARNESS_ERROR"
    category = "infrastructure"


DrawFn = Callable[[random.Random], Any]
ShrinkFn = Callable[[Any], Iterator[Any]]
Property = Callable[[Any], bool]


@dataclass(frozen=True)
class Gen:
    """A value generator: a deterministic ``draw`` plus a ``shrink`` strategy.

    ``draw(rng)`` produces one value from a seeded PRNG. ``shrink(value)`` yields
    candidate values that are "simpler" than ``value`` (closer to a canonical
    minimal form); the harness keeps any candidate that still fails.
    """

    name: str
    _draw: DrawFn
    _shrink: ShrinkFn = field(default=lambda _v: iter(()))

    def draw(self, rng: random.Random) -> Any:
        return self._draw(rng)

    def shrink(self, value: Any) -> Iterator[Any]:
        return self._shrink(value)


@dataclass(frozen=True)
class PropertyResult:
    passed: bool
    cases_run: int
    seed: int
    counterexample: Any = None
    shrunk_counterexample: Any = None
    shrink_steps: int = 0
    error: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "passed": self.passed,
            "cases_run": self.cases_run,
            "seed": self.seed,
            "counterexample": self.counterexample,
            "shrunk_counterexample": self.shrunk_counterexample,
            "shrink_steps": self.shrink_steps,
            "error": self.error,
        }


# --------------------------------------------------------------------------- #
# Built-in generators
# --------------------------------------------------------------------------- #
def _int_shrink_target(low: int, high: int) -> int:
    """The simplest value in ``[low, high]`` — 0 if in range, else the endpoint
    closest to 0."""
    if low <= 0 <= high:
        return 0
    return low if abs(low) <= abs(high) else high


def integers(low: int, high: int) -> Gen:
    if low > high:
        raise PropertyHarnessError("integers: low must be <= high")
    target = _int_shrink_target(low, high)

    def _draw(rng: random.Random) -> int:
        return rng.randint(low, high)

    def _shrink(value: int) -> Iterator[int]:
        # Yield candidates from the simplest value (``target``) toward ``value``
        # so a greedy "first still-failing candidate" search converges on the
        # minimal failing value (the boundary) rather than overshooting it.
        if value == target:
            return
        step = 1 if target < value else -1
        candidate = target
        while candidate != value:
            yield candidate
            candidate += step

    return Gen(f"integers({low},{high})", _draw, _shrink)


def booleans() -> Gen:
    def _draw(rng: random.Random) -> bool:
        return rng.random() < 0.5

    def _shrink(value: bool) -> Iterator[bool]:
        # False is the simpler value.
        if value:
            yield False

    return Gen("booleans()", _draw, _shrink)


def sampled_from(options: Sequence[Any]) -> Gen:
    opts = tuple(options)
    if not opts:
        raise PropertyHarnessError("sampled_from: options must be non-empty")

    def _draw(rng: random.Random) -> Any:
        return opts[rng.randrange(len(opts))]

    def _shrink(value: Any) -> Iterator[Any]:
        # Shrink toward earlier options (index 0 is "simplest").
        try:
            idx = opts.index(value)
        except ValueError:
            return
        for i in range(idx):
            yield opts[i]

    return Gen(f"sampled_from({len(opts)})", _draw, _shrink)


def lists(element: Gen, *, min_len: int = 0, max_len: int = 16) -> Gen:
    if min_len < 0:
        raise PropertyHarnessError("lists: min_len must be >= 0")
    if max_len < min_len:
        raise PropertyHarnessError("lists: max_len must be >= min_len")

    def _draw(rng: random.Random) -> List[Any]:
        n = rng.randint(min_len, max_len)
        return [element.draw(rng) for _ in range(n)]

    def _shrink(value: List[Any]) -> Iterator[List[Any]]:
        # 1) Try removing single elements (shorter lists are simpler) while
        #    respecting min_len.
        if len(value) > min_len:
            for i in range(len(value)):
                yield value[:i] + value[i + 1 :]
        # 2) Try shrinking each element in place.
        for i, elem in enumerate(value):
            for smaller in element.shrink(elem):
                yield value[:i] + [smaller] + value[i + 1 :]

    return Gen(f"lists({element.name})", _draw, _shrink)


# --------------------------------------------------------------------------- #
# Harness
# --------------------------------------------------------------------------- #
def _evaluate(prop: Property, value: Any) -> tuple[bool, Optional[str]]:
    """Return ``(failed, error)``. A raise is a failure (fail-closed)."""
    try:
        result = prop(value)
    except Exception as exc:  # noqa: BLE001 - deliberate: a raise is a defect
        return True, f"{type(exc).__name__}: {exc}"
    if not isinstance(result, bool):
        raise PropertyHarnessError(
            "property must return a bool, got " + type(result).__name__
        )
    return (not result), None


def _shrink_failing(
    prop: Property, gen: Gen, value: Any, max_shrinks: int
) -> tuple[Any, int]:
    """Greedily shrink ``value`` while it keeps failing. Deterministic: always
    takes the first still-failing candidate in generator order."""
    current = value
    steps = 0
    improved = True
    while improved and steps < max_shrinks:
        improved = False
        for candidate in gen.shrink(current):
            steps += 1
            failed, _ = _evaluate(prop, candidate)
            if failed:
                current = candidate
                improved = True
                break
            if steps >= max_shrinks:
                break
    return current, steps


def check_property(
    prop: Property,
    gen: Gen,
    *,
    seed: int,
    max_cases: int = 200,
    max_shrinks: int = 500,
    shrink: bool = True,
) -> PropertyResult:
    """Run ``prop`` against ``max_cases`` values drawn deterministically from
    ``gen`` using ``seed``. On the first failing case, optionally shrink it."""
    if not isinstance(gen, Gen):
        raise PropertyHarnessError("gen must be a Gen")
    if not isinstance(seed, int) or isinstance(seed, bool):
        raise PropertyHarnessError("seed must be an int")
    if max_cases <= 0:
        raise PropertyHarnessError("max_cases must be positive")
    if max_shrinks < 0:
        raise PropertyHarnessError("max_shrinks must be >= 0")

    rng = random.Random(seed)
    for i in range(max_cases):
        value = gen.draw(rng)
        failed, error = _evaluate(prop, value)
        if failed:
            shrunk, steps = (
                _shrink_failing(prop, gen, value, max_shrinks) if shrink else (value, 0)
            )
            # Re-evaluate the shrunk value to report its error faithfully.
            _, shrunk_error = _evaluate(prop, shrunk)
            return PropertyResult(
                passed=False,
                cases_run=i + 1,
                seed=seed,
                counterexample=value,
                shrunk_counterexample=shrunk,
                shrink_steps=steps,
                error=shrunk_error or error,
            )
    return PropertyResult(passed=True, cases_run=max_cases, seed=seed)


def assert_property(
    prop: Property,
    gen: Gen,
    *,
    seed: int,
    max_cases: int = 200,
    max_shrinks: int = 500,
) -> PropertyResult:
    """Like :func:`check_property` but raises on failure (fail-closed)."""
    result = check_property(
        prop, gen, seed=seed, max_cases=max_cases, max_shrinks=max_shrinks
    )
    if not result.passed:
        raise PropertyHarnessError(
            "property falsified after "
            f"{result.cases_run} case(s); minimal counterexample="
            f"{result.shrunk_counterexample!r} error={result.error}"
        )
    return result
