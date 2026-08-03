"""
Attack construction -- for testing defences, not for deploying them.

Every attack here is built from the resilience analysis, which is the point: the
worst case is not random, it is derived from the critical mode ``z*``.
"""

from __future__ import annotations

import numpy as np

from .common import LinearSystem
from .resilience import sparse_observability_index

__all__ = ["random_attack", "stealthy_attack", "ambiguous_attack", "ramp_attack"]


def random_attack(system: LinearSystem, support, scale: float = 50.0,
                  rng: np.random.Generator | None = None) -> np.ndarray:
    """Arbitrary large corruption on the given sensors.

    The magnitude is unbounded by assumption, so a "large random" attack is a
    fair sample of the naive-adversary case.  It is the *easy* case: it violates
    the dynamics wildly and is caught by any residual test.
    """
    rng = np.random.default_rng() if rng is None else rng
    E = np.zeros((system.p, system.T))
    for i in support:
        E[i] = scale * rng.standard_normal(system.T)
    return E


def stealthy_attack(system: LinearSystem, resilience=None, gain: float = 1.0):
    """The perfectly undetectable attack: ``e = gain * Phi z*``.

    Corrupts every sensor in the critical support ``supp(Phi z*)``, so it costs
    ``q = d`` sensors -- the security index.  The measurements become
    ``Phi (x + gain z*)``: consistent with a legitimate trajectory, zero residual,
    invisible to every detector.  The estimator is displaced by ``gain * z*``.

    Returns
    -------
    (E, z, resilience) -- the attack, the critical direction, and the resilience
    result used to build it.
    """
    r = sparse_observability_index(system) if resilience is None else resilience
    z = gain * np.asarray(r.witness, dtype=float)
    E = (system.Phi @ z).reshape(system.p, system.T)
    mask = np.zeros(system.p, dtype=bool)
    mask[list(r.support)] = True
    E[~mask] = 0.0                                  # blind sensors need no help
    return E, z, r


def ambiguous_attack(system: LinearSystem, resilience=None):
    """The cheapest attack that defeats *every* decoder: ``q = ceil(d/2)``.

    Foundation
    ----------
    Straight from the proof of Fawzi et al., Proposition 2.  Split the critical
    support ``supp(Phi z*)`` into disjoint ``L_a`` and ``L_b`` with
    ``|L_a| = ceil(d/2)`` and corrupt ``L_a`` with the values that state
    ``x + z*`` would produce.  The resulting data is *identical* to what the
    state ``x + z*`` with only ``L_b`` corrupted would produce, so the two
    hypotheses cannot be separated.

    Because ``|L_b| = floor(d/2) < |L_a|`` when ``d`` is odd, the ``l0`` decoder
    prefers the *wrong* story and returns it as the **unique** minimiser -- the
    failure is silent, not ambiguous.

    Returns
    -------
    dict with ``E`` (the attack), ``x_true``, ``L_a``, ``L_b``, ``z``,
    ``E_alt``/``x_alt`` (the indistinguishable alternative), and ``resilience``.
    """
    r = sparse_observability_index(system) if resilience is None else resilience
    d = r.d
    if d < 2:
        raise ValueError("need d >= 2 to split the critical support")
    qc = -(-d // 2)                                 # ceil(d/2)
    sup = list(r.support)
    La, Lb = tuple(sup[:qc]), tuple(sup[qc:])
    z = np.asarray(r.witness, dtype=float)
    G = (system.Phi @ z).reshape(system.p, system.T)

    x_true = np.zeros(system.n)
    E = np.zeros((system.p, system.T))
    E[list(La)] = G[list(La)]                       # truth: x = 0, La corrupted

    E_alt = np.zeros((system.p, system.T))
    E_alt[list(Lb)] = -G[list(Lb)]                  # alternative: x = z, Lb corrupted

    return {"E": E, "x_true": x_true, "L_a": La, "L_b": Lb, "z": z,
            "E_alt": E_alt, "x_alt": z, "q": len(La), "resilience": r}


def ramp_attack(system: LinearSystem, sensor: int, rate: float = 0.05,
                steps: int | None = None) -> np.ndarray:
    """A slow bias ramp on one sensor -- the case stateless tests miss.

    Each sample stays inside the noise envelope while the accumulated bias grows.
    This is the epsilon-stealthy family: detectable in principle (``q = 1 < d``),
    but not by a memoryless chi-square test at any usable threshold.  Use
    :class:`secest.detection.CusumDetector` against it.
    """
    steps = system.T if steps is None else steps
    E = np.zeros((system.p, steps))
    E[sensor] = rate * np.arange(1, steps + 1)
    return E
