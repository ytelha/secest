"""
Problem 0 -- detection.  Is *any* attack present?

Two layers, and they must not be confused.

**Deterministic layer.**  An attack is undetectable iff the corrupted data is
explained by some state with no attack at all, i.e. iff ``y = Phi x'`` for some
``x'``, i.e. iff ``Phi(x - x')`` is ``q``-sparse and nonzero.  That is possible
iff ``q >= d``.  Hence::

    detection possible for every attack   <=>   q < d
    correction possible for every attack  <=>   q < d/2

Half the sensor budget buys detection, the other half buys correction.

**Statistical layer.**  What is actually deployed: a residual test on a Kalman
filter.  Its power ceiling is set by the deterministic layer -- for ``q >= d``
the corrupted sequence is *identical* to a legitimate one, so no detector of any
kind has nonzero power.  A detector cannot be evaluated without knowing ``d``.

What residual testing cannot do
-------------------------------
1. attacks consistent with the dynamics (``e = Phi z``) -- invisible by
   construction;
2. zero-dynamics attacks (with inputs) -- no output signature;
3. epsilon-stealthy gradual attacks -- bounded per-step injection, unbounded
   accumulated bias when ``A`` has an unstable eigenvalue;
4. **the critical-measurement blind spot** -- a measurement whose removal makes
   the system unobservable has identically zero residual in static estimation,
   so residual testing is structurally weakest exactly on the sensors that
   matter most.  See :func:`redundancy_audit`;
5. model mismatch -- the chi-square calibration assumes a converged filter,
   correct ``Q``, ``R`` and Gaussianity.

References: Mo & Sinopoli (2010); Teixeira et al. (Automatica 2015); Urbina et
al. (CCS 2016) for stateful vs stateless; Bai, Gupta & Pasqualetti (IEEE TAC
2017) for detector-independent bounds.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .common import LinearSystem

__all__ = [
    "detect_exact",
    "Chi2Detector",
    "CusumDetector",
    "EwmaDetector",
    "KalmanFilter",
    "redundancy_audit",
]


# --------------------------------------------------------------------------- #
# deterministic
# --------------------------------------------------------------------------- #

def detect_exact(system: LinearSystem, Y: np.ndarray, tol: float | None = None):
    """Deterministic detection: is any state consistent with **all** sensors?

    Returns ``(detected, residual)``.  Noise-free; the residual is relative.

    Guarantee: catches every attack with ``q < d``.  For ``q >= d`` it is
    provably blind, and so is everything else.
    """
    tol = system.tol if tol is None else tol
    r = system.residual(Y)
    return bool(r > tol), r


# --------------------------------------------------------------------------- #
# statistical detectors
# --------------------------------------------------------------------------- #

@dataclass
class Chi2Detector:
    """Stateless chi-square test on the normalised innovation.

    ``g(k) = r(k)' inv(S) r(k)``, distributed ``chi2(p)`` under the no-attack
    hypothesis; alarm when ``g(k) > threshold``.

    Classical innovation-based fault detection (Mehra & Peschon 1971; Willsky
    1976); in power systems the same test appears on the weighted residual.

    Assumptions
    -----------
    Converged filter, correct ``Q`` and ``R``, Gaussian noise, independent
    samples.  All three are usually violated in practice, which forces the
    threshold up -- and every raised threshold is extra room for a stealthy
    attacker.

    Limitations
    -----------
    Memoryless: an attacker who keeps each sample inside the noise envelope is
    never detected, however long the attack runs.  Use :class:`CusumDetector` for
    gradual attacks.
    """

    threshold: float
    alarms: list = field(default_factory=list)
    statistic: list = field(default_factory=list)

    def update(self, r: np.ndarray, S: np.ndarray | None = None) -> bool:
        r = np.asarray(r, dtype=float).reshape(-1)
        g = float(r @ (np.linalg.solve(S, r) if S is not None else r))
        self.statistic.append(g)
        alarm = g > self.threshold
        self.alarms.append(alarm)
        return alarm

    def run(self, R: np.ndarray, S: np.ndarray | None = None) -> np.ndarray:
        """Run over a sequence of innovations, shape ``(steps, p)``."""
        return np.array([self.update(r, S) for r in np.atleast_2d(R)])


@dataclass
class CusumDetector:
    """Stateful CUSUM on a scalar residual measure.

    ``S(k) = max(0, S(k-1) + z(k) - drift)``, alarm when ``S(k) > threshold``,
    reset on alarm.

    Urbina et al. (CCS 2016) show stateful tests strictly outperform stateless
    chi-square against slow-drift attacks, and -- more importantly -- that the
    right figure of merit is **impact of undetected attacks versus false-alarm
    rate**, not detection probability.

    Assumptions
    -----------
    ``drift`` should exceed the mean of ``z`` under the no-attack hypothesis, or
    the statistic grows without an attack and the detector false-alarms forever.

    Limitations
    -----------
    Bounds the *rate* at which an attacker can inject bias, not the existence of
    stealthy attacks.  For a certified statement, pair it with a reachable-set
    computation of the worst undetected bias.
    """

    drift: float
    threshold: float
    S: float = 0.0
    alarms: list = field(default_factory=list)
    statistic: list = field(default_factory=list)

    def update(self, z: float) -> bool:
        self.S = max(0.0, self.S + float(z) - self.drift)
        self.statistic.append(self.S)
        alarm = self.S > self.threshold
        if alarm:
            self.S = 0.0
        self.alarms.append(alarm)
        return alarm

    def run(self, Z) -> np.ndarray:
        return np.array([self.update(z) for z in np.asarray(Z).reshape(-1)])


@dataclass
class EwmaDetector:
    """Exponentially weighted moving average of a scalar residual measure."""

    lam: float
    threshold: float
    S: float = 0.0
    alarms: list = field(default_factory=list)
    statistic: list = field(default_factory=list)

    def update(self, z: float) -> bool:
        self.S = (1.0 - self.lam) * self.S + self.lam * float(z)
        self.statistic.append(self.S)
        alarm = self.S > self.threshold
        self.alarms.append(alarm)
        return alarm

    def run(self, Z) -> np.ndarray:
        return np.array([self.update(z) for z in np.asarray(Z).reshape(-1)])


class KalmanFilter:
    """Minimal linear Kalman filter, present only to generate innovations.

    Not a general-purpose filter: no control input, no time-varying matrices, no
    smoothing.  It exists so the detectors above can be exercised on a plant
    from :mod:`secest.common`.
    """

    def __init__(self, A, C, Q, R, x0=None, P0=None):
        self.A = np.atleast_2d(np.asarray(A, dtype=float))
        self.C = np.atleast_2d(np.asarray(C, dtype=float))
        self.Q = np.atleast_2d(np.asarray(Q, dtype=float))
        self.R = np.atleast_2d(np.asarray(R, dtype=float))
        n = self.A.shape[0]
        self.x = np.zeros(n) if x0 is None else np.asarray(x0, dtype=float)
        self.P = np.eye(n) if P0 is None else np.atleast_2d(np.asarray(P0, float))

    def step(self, y):
        """One predict-update cycle.  Returns ``(innovation, S)``."""
        xp = self.A @ self.x
        Pp = self.A @ self.P @ self.A.T + self.Q
        r = np.asarray(y, dtype=float).reshape(-1) - self.C @ xp
        S = self.C @ Pp @ self.C.T + self.R
        K = Pp @ self.C.T @ np.linalg.inv(S)
        self.x = xp + K @ r
        self.P = Pp - K @ self.C @ Pp
        return r, S


# --------------------------------------------------------------------------- #
# per-sensor detectability
# --------------------------------------------------------------------------- #

def redundancy_audit(system: LinearSystem) -> dict:
    """Classify every sensor by the residual redundancy available to check it.

    Foundation
    ----------
    Detection power for sensor ``i`` comes from parity vectors -- left null
    vectors ``v`` of the stacked ``Phi`` (``sum_j v_j' O_j = 0``) that are nonzero
    on block ``i``.  Two independent sources:

    **spatial**
        other sensors see the directions ``i`` sees; available in full iff
        ``(A, C_{-i})`` is observable, i.e. iff ``i`` is not critical;
    **temporal**
        the sensor's own series is over-determined by the dynamics, i.e.
        ``rank(O_i) < T``, giving a self-consistency check inside one sensor.
        It catches only attacks that *violate* the dynamics -- an attacker
        injecting ``e_i(t) = c_i A^t z`` passes it by construction.

    Returns
    -------
    dict mapping sensor index to ``{'spatial', 'temporal', 'class'}`` where the
    class is one of

    ``'monitorable'``
        spatial redundancy available; ordinary residual testing works;
    ``'partial'``
        critical but temporally over-determined; only dynamics-violating attacks
        are visible;
    ``'invisible'``
        critical with ``rank(O_i) = T``; **no residual test can check this
        sensor**.  It must be authenticated, not monitored.

    Limitations
    -----------
    Deterministic and noise-free -- it tells you whether a check *exists*, not
    how powerful it is under noise.  I have not found this per-sensor
    classification stated in this form in the CPS literature; verify before
    citing.
    """
    out = {}
    for i in range(system.p):
        spatial = system.without([i]).is_observable()
        temporal = system.blocks[i].shape[0] < system.T
        if spatial:
            cls = "monitorable"
        elif temporal:
            cls = "partial"
        else:
            cls = "invisible"
        out[i] = {"spatial": bool(spatial), "temporal": bool(temporal), "class": cls}
    return out
