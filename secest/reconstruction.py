"""
Problem 3 -- reconstruction.  What is the state?

Feasible for every attack iff ``q < d/2`` (Fawzi et al., Proposition 2), and the
``l0`` decoder attains that bound (their Proposition 5), so ``d`` is an
information-theoretic limit rather than an artefact of any estimator.

Reconstruction does not require identification.  Knowing the attacked set is
sufficient but not necessary: sensors that were compromised yet reported the
truth do not disturb the estimate.  This is the precise sense in which Problem 3
sits below Problem 2.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

import numpy as np

from .common import LinearSystem

__all__ = ["Reconstruction", "reconstruct_on_support", "l0_decode", "l1_decode"]


@dataclass
class Reconstruction:
    """Outcome of a state-reconstruction run."""

    x: np.ndarray
    support: tuple = ()
    residual: float = 0.0
    method: str = ""
    work: int = 0
    trustworthy: bool | None = None

    def __str__(self) -> str:
        return (f"x_hat = {np.array2string(self.x, precision=4)}  "
                f"[{self.method}, attacked={list(self.support)}, "
                f"residual={self.residual:.2e}]")


def reconstruct_on_support(system: LinearSystem, Y: np.ndarray,
                           attacked=()) -> Reconstruction:
    """Least squares on the sensors believed healthy.

    Foundation
    ----------
    With the support fixed this is an ordinary linear problem::

        x_hat = pinv(Phi_healthy) @ y_healthy

    Well posed because ``|attacked| < d`` guarantees ``(A, C_healthy)`` is
    observable -- that is exactly what ``d`` means.

    Assumptions and limitations
    ---------------------------
    Assumes the support is correct.  Everything hard about Problem 3 is in
    choosing it, not in this step; cost is ``O(p n^2 T)``.  If the supplied
    support is wrong the estimate is silently wrong.
    """
    attacked = tuple(attacked)
    healthy = [i for i in range(system.p) if i not in set(attacked)]
    x = system.least_squares(Y, healthy)
    return Reconstruction(x, attacked, system.residual(Y, healthy), "least-squares")


def l0_decode(system: LinearSystem, Y: np.ndarray, q: int | None = None,
              tol: float | None = None, resilience=None) -> Reconstruction:
    """The optimal (combinatorial) decoder.

    Foundation
    ----------
    ``D_0(Y) = argmin_x |rowsupp(Y - Phi x)|`` -- the smallest number of sensors
    that must be blamed to explain the data.  Fawzi et al., Proposition 5: it
    corrects ``q`` errors whenever *any* decoder does.

    Assumptions and limitations
    ---------------------------
    * Exact recovery guaranteed only for ``q < d/2``; beyond that it can return a
      **unique and wrong** answer, with no tie to signal the failure.  Pass
      ``resilience=`` to have the result flagged when the recovered support
      exceeds ``q_max``.
    * Combinatorial: ``sum_{k<=q} C(p,k)`` least-squares solves.  For anything
      large, use an SMT or MILP formulation of the same objective.
    * Noise-free consistency test.  Under noise this becomes a thresholded
      residual and the guarantee becomes an error bound.
    """
    tol = system.tol if tol is None else tol
    cap = system.p if q is None else q
    work = 0
    for k in range(cap + 1):
        for K in combinations(range(system.p), k):
            work += 1
            healthy = [i for i in range(system.p) if i not in K]
            if system.residual(Y, healthy) <= tol:
                x = system.least_squares(Y, healthy)
                ok = None if resilience is None else (k <= resilience.q_max)
                return Reconstruction(x, K, system.residual(Y, healthy),
                                      "l0", work, ok)
    x = system.least_squares(Y)
    return Reconstruction(x, (), system.residual(Y), "l0", work, False)


def l1_decode(system: LinearSystem, Y: np.ndarray, resilience=None) -> Reconstruction:
    """Convex relaxation: ``min_x ||Y - Phi x||_1`` (the ``r = 1`` decoder).

    Foundation
    ----------
    Fawzi et al. replace the ``l0`` objective by the mixed norm
    ``||M||_{l1/lr} = sum_i ||M_i||_r``.  Their Proposition 6 characterises when
    it succeeds: for all ``|K| = q`` and all ``G = Phi z``, ``z != 0``::

        sum_{i in K} ||G_i||_r  <  sum_{i not in K} ||G_i||_r

    a null-space property.  The largest ``q`` satisfying it, call it ``q_1``,
    obeys ``q_1 <= q_max`` and the gap can be strict -- so there are two numbers
    to report: what the plant allows, and what your estimator achieves.

    Implementation
    --------------
    ``r = 1`` reduces to least-absolute-deviations regression, solved here as a
    linear program via :mod:`scipy.optimize`.  ``r = 2`` (block/group sparsity,
    the version usually stated) is a second-order cone program and needs an SOCP
    solver such as ``cvxpy``; it is deliberately not faked here.

    Assumptions and limitations
    ---------------------------
    * Requires SciPy.  Raises ``ImportError`` otherwise.
    * Guarantee is Proposition 6's condition, **not** ``q < d/2``.  Passing the
      ``d`` test does not imply this decoder works.
    * Degrades continuously under noise, which is its main practical advantage
      over support selection -- no discrete decision is made.
    """
    try:
        from scipy.optimize import linprog
    except Exception as exc:                        # pragma: no cover
        raise ImportError("l1_decode requires SciPy") from exc

    Phi = system.Phi
    y = np.asarray(Y).reshape(-1)
    m, n = Phi.shape
    # min 1'u  s.t.  -u <= y - Phi x <= u
    c = np.concatenate([np.zeros(n), np.ones(m)])
    A_ub = np.block([[Phi, -np.eye(m)], [-Phi, -np.eye(m)]])
    b_ub = np.concatenate([y, -y])
    bounds = [(None, None)] * n + [(0, None)] * m
    res = linprog(c, A_ub=A_ub, b_ub=b_ub, bounds=bounds, method="highs")
    if not res.success:                             # pragma: no cover
        raise RuntimeError(f"LP failed: {res.message}")
    x = res.x[:n]
    resid = (y - Phi @ x).reshape(system.p, system.T)
    scale = max(1.0, float(np.abs(resid).max()))
    support = tuple(i for i in range(system.p)
                    if np.linalg.norm(resid[i]) > 1e-6 * scale)
    ok = None if resilience is None else (len(support) <= resilience.q_max)
    return Reconstruction(x, support, float(np.abs(resid).sum()), "l1", 1, ok)
