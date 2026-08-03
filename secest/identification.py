"""
Problem 2 -- identification.  *Which* sensors are lying?

Online, per measurement window, and the answer changes with the data -- unlike
``d``, which is fixed by the model.

Statement
---------
Given ``Y`` of shape ``(p, T)``, find the smallest ``K`` such that the sensors
*outside* ``K`` are jointly consistent with a single state::

    K_hat = argmin |K|   s.t.   exists x with  y_i = O_i x  for all i not in K

What is recoverable, and what is not
------------------------------------
Only the **effective support** -- the sensors whose readings actually deviated.
A compromised sensor that reports the truth produces data identical to an honest
one, so no algorithm can flag it.  Always ``K_hat <= K_true`` as sets.  Any claim
to have identified "the compromised sensors" is really a claim about the *lying*
ones.

Threshold
---------
The minimiser is the true effective support iff ``q < d/2``.

**Uniqueness is not correctness.**  Beyond ``q_max`` the minimiser can still be
unique -- and wrong.  ``ties == 1`` is not a validity check; the only
justification for trusting a result is ``q < d/2``, established offline with
:mod:`secest.resilience`.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

import numpy as np

from .common import LinearSystem

__all__ = [
    "Identification",
    "identify_by_subset",
    "identify_by_syndrome",
    "identify_by_consistency_graph",
]


@dataclass
class Identification:
    """Outcome of a support-identification run.

    Attributes
    ----------
    support : tuple of int
        The estimated *effective* attack support.
    ties : int
        Number of distinct minimisers of the same cardinality.  ``> 1`` means the
        attacked set is genuinely not identifiable from this window.  ``== 1``
        does **not** mean the answer is right (see module docstring).
    residual : float
        Relative residual of the complementary (healthy) set.
    method : str
    work : int
    trustworthy : bool or None
        ``True`` only if a resilience result was supplied and ``|support|`` is
        within ``q_max``.  ``None`` when not checked.

        **This is a weak check and it cannot save you.**  It tests the
        *recovered* cardinality, not the true one.  When the budget is exceeded
        the decoder typically returns a *smaller* support than the real attack
        (that is exactly why it was fooled), so the flag reads ``True`` on a
        wrong answer.  Nothing in the online data reveals an over-budget attack;
        only the offline ``d`` analysis can.
    """

    support: tuple
    ties: int = 1
    residual: float = 0.0
    method: str = ""
    work: int = 0
    trustworthy: bool | None = None

    def __str__(self) -> str:
        t = {None: "unchecked", True: "within q_max", False: "OVER BUDGET"}[self.trustworthy]
        return (f"attacked (effective) = {list(self.support)}  "
                f"[{self.method}, ties={self.ties}, residual={self.residual:.2e}, {t}]")


def _check(system, support, resilience):
    if resilience is None:
        return None
    return len(support) <= resilience.q_max


# --------------------------------------------------------------------------- #
# rank-based
# --------------------------------------------------------------------------- #

def identify_by_subset(system: LinearSystem, Y: np.ndarray, max_q: int | None = None,
                       tol: float | None = None, resilience=None) -> Identification:
    """Rank-based support search.

    Sweep candidate supports by increasing size; accept ``K`` when the complement
    is consistent, i.e. when ``rank([Phi_Kc | y_Kc]) == rank(Phi_Kc)``, tested
    here as a vanishing least-squares residual.

    Foundation
    ----------
    Direct reading of the definition.  Same combinatorics as the resilience
    enumeration, but the unknown has changed: there the unknown was a *state
    direction* and the data played no role; here it is the *attack*, tested
    against actual measurements.

    Assumptions
    -----------
    Noise-free consistency (an exact residual test).  Under noise, replace the
    test by a thresholded residual and report the margin -- a small margin means
    the discrete decision was nearly arbitrary.

    Limitations
    -----------
    Cost ``sum_{k<=q} C(p,k)`` least-squares solves.  Practical to ``p ~ 20``.
    Returns the *first* minimiser in lexicographic order together with the number
    of ties.
    """
    tol = system.tol if tol is None else tol
    p = system.p
    cap = p if max_q is None else min(p, max_q)
    work = 0
    for k in range(cap + 1):
        hits = []
        for K in combinations(range(p), k):
            work += 1
            keep = [i for i in range(p) if i not in K]
            if system.residual(Y, keep) <= tol:
                hits.append(K)
        if hits:
            K = hits[0]
            keep = [i for i in range(p) if i not in K]
            return Identification(K, len(hits), system.residual(Y, keep),
                                  "subset", work, _check(system, K, resilience))
    return Identification(tuple(range(p)), 1, 0.0, "subset", work, False)


# --------------------------------------------------------------------------- #
# null-space based: syndrome decoding
# --------------------------------------------------------------------------- #

def identify_by_syndrome(system: LinearSystem, Y: np.ndarray, max_q: int | None = None,
                         tol: float | None = None, resilience=None) -> Identification:
    """Null-space (parity-space) identification -- *syndrome decoding*.

    Foundation
    ----------
    Let ``P`` span the left null space of ``Phi``, so ``P Phi = 0``.  Then for
    stacked ``y`` and ``e``::

        s = P y = P (Phi x + e) = P e

    The **state is projected out**: the syndrome depends only on the attack, and
    identification becomes *find the sparsest block-sparse* ``e`` *with*
    ``P e = s``.  That is literally syndrome decoding of a real-valued code, and
    it is why the whole subject borrows compressed-sensing machinery.

    Why it matters
    --------------
    * removes ``x`` from the problem, shrinking the unknown;
    * it is the form on which convex relaxation works -- minimising
      ``||e||_{l1/lr}`` subject to ``P e = s`` is exactly the Fawzi et al.
      ``l1/lr`` decoder, whose exact-recovery condition is their Proposition 6;
    * it is the form MILP and SMT solvers want: linear constraints plus a
      cardinality objective;
    * it is the classical parity-space fault-detection formulation, so it bridges
      the CPS-security and FDI literatures.

    Assumptions and limitations
    ---------------------------
    Mathematically equivalent to :func:`identify_by_subset` -- consistency of the
    complement is the same condition as the syndrome lying in the range of the
    corresponding columns of ``P``.  The enumeration here is the same
    combinatorics; the value is the *formulation*, not this particular solver.
    Requires ``rank(Phi) = n`` machinery to be well conditioned; the parity matrix
    is computed by SVD on a scaled ``Phi``.
    """
    tol = system.tol if tol is None else tol
    P = system.parity_matrix()
    s = P @ np.asarray(Y).reshape(-1)
    p, T = system.p, system.T
    cap = p if max_q is None else min(p, max_q)
    work = 0
    ns = max(1.0, float(np.linalg.norm(s)))
    for k in range(cap + 1):
        hits = []
        for K in combinations(range(p), k):
            work += 1
            cols = [i * T + t for i in K for t in range(T)]
            if not cols:
                if np.linalg.norm(s) <= tol * ns:
                    hits.append(K)
                continue
            Pk = P[:, cols]
            r = s - Pk @ (np.linalg.pinv(Pk) @ s)
            if np.linalg.norm(r) <= tol * ns:
                hits.append(K)
        if hits:
            K = hits[0]
            keep = [i for i in range(p) if i not in K]
            return Identification(K, len(hits), system.residual(Y, keep),
                                  "syndrome", work, _check(system, K, resilience))
    return Identification(tuple(range(p)), 1, 0.0, "syndrome", work, False)


# --------------------------------------------------------------------------- #
# graph based: the consistency graph
# --------------------------------------------------------------------------- #

def identify_by_consistency_graph(system: LinearSystem, Y: np.ndarray,
                                  tol: float | None = None, resilience=None):
    """Graph-based identification via the **consistency graph**.

    Foundation
    ----------
    Build a graph on the sensors with an edge ``(i, j)`` iff some single state
    explains sensors ``i`` and ``j`` simultaneously.  Honest sensors are pairwise
    consistent, so **the honest set is a clique**; identify the attacked sensors
    as the complement of the maximum clique.

    Assumptions and limitations
    ---------------------------
    * **Pairwise consistency is necessary but not sufficient.**  Three sensors can
      be pairwise compatible with no single state explaining all three.  The
      clique is therefore a *relaxation*, and every candidate is re-verified
      jointly here before being accepted.
    * **Maximum clique is NP-hard**, so this is not a complexity win in general.
      It is enumerated exhaustively over ``2^p`` subsets, which is fine for the
      ``p`` values where any of this is exact anyway.
    * The structure is informative even when the answer is not: an isolated or
      low-degree vertex is an immediate suspect, and the graph degrades
      gracefully under noise if the pairwise residual is thresholded rather than
      tested exactly.

    Returns
    -------
    (Identification, adjacency ndarray)
    """
    tol = system.tol if tol is None else tol
    p = system.p
    adj = np.zeros((p, p), dtype=bool)
    for i in range(p):
        for j in range(i + 1, p):
            ok = system.residual(Y, [i, j]) <= tol
            adj[i, j] = adj[j, i] = ok
    best: tuple[int, ...] = ()
    work = 0
    for mask in range(1 << p):
        S = tuple(i for i in range(p) if mask >> i & 1)
        if len(S) <= len(best):
            continue
        work += 1
        if not all(adj[a, b] for a, b in combinations(S, 2)):
            continue
        if system.residual(Y, S) <= tol:           # joint verification
            best = S
    attacked = tuple(i for i in range(p) if i not in best)
    ident = Identification(attacked, 1, system.residual(Y, best), "clique", work,
                           _check(system, attacked, resilience))
    return ident, adj
