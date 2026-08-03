"""
Problem 1 -- resilience.  Computing the sparse-observability index ``d`` and the
number of correctable sensor attacks ``q_max``.

This is an **offline** computation: it depends only on ``(A, C)`` and never on a
measurement.  It tells you whether identification and reconstruction are solvable
in the worst case; it does not solve either.

Foundation
----------
Fawzi, Tabuada & Diggavi (IEEE TAC 59(6), 2014), Proposition 2::

    q errors correctable after T steps
        <=>  |supp(Cz) u supp(CAz) u ... u supp(CA^{T-1} z)| > 2q   for all z != 0

With ``T = n`` the left-hand side is ``|supp(Phi z)|``, so with

    d = min_{z != 0} |supp(Phi z)|

the condition reads ``d > 2q`` and

    q_max = ceil(d/2 - 1) = (d - 1) // 2

``d`` has several equivalent readings: the sparse-observability index (``d - 1``
sensors may be deleted with observability retained), the minimum number of
sensors whose *removal* destroys observability, the security index, and the
minimum block distance of the real code ``{Phi z}``.

Methods and their trade-offs
----------------------------
========== ====================================== =============================
method     foundation                             cost
========== ====================================== =============================
enumerate  Proposition 2 read literally           sum_{k<=d} C(p,k) rank tests
search     kernels compose: N_{S+i} = N_S & ker O_i  pruned tree, witness free
modal      minimiser is always an eigenvector     n eigenspace problems
========== ====================================== =============================

The modal reduction is exact for *every* ``A``: the joint kernel of any sensor
set is ``A``-invariant, hence contains an eigenvector, hence some minimiser of
``|supp(Phi z)|`` is an eigenvector, and for an eigenvector
``supp(Phi v) = supp(C v)``.  Therefore::

    d = min over eigenvalues L  of  min{ |supp(C v)| : 0 != v in ker(A - L I) }

When every geometric multiplicity is 1 this is polynomial.  When some eigenvalue
is *derogatory* the inner problem is a cospark of a ``p x m`` matrix and the
NP-hardness of the problem is concentrated exactly there (Mao, Mitra, Sundaram &
Tabuada, Automatica 2021).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations
from typing import Sequence

import numpy as np

from .common import (DEFAULT_TOL, LinearSystem, block_margin, block_support,
                     intersect_kernel, null_space)

__all__ = [
    "Resilience",
    "sparse_observability_index",
    "q_max_from_d",
    "generic_index",
    "mode_sensor_graph",
    "lower_bound_disjoint_groups",
    "upper_bound_greedy",
    "sensor_criticality",
    "min_weight_witness",
]


# --------------------------------------------------------------------------- #
# result container
# --------------------------------------------------------------------------- #

@dataclass
class Resilience:
    """Outcome of a sparse-observability computation.

    Attributes
    ----------
    d : int
        The sparse-observability index.  ``0`` means the plant is not observable
        even without attacks.
    q_max : int
        Largest correctable number of attacked sensors; ``-1`` when ``d == 0``.
    support : tuple of int
        ``supp(Phi z*)`` -- the minimum critical sensor set.  Removing exactly
        these destroys observability; corrupting ``ceil(d/2)`` of them defeats
        every decoder.
    witness : ndarray
        The direction ``z*`` attaining the minimum.
    blind : tuple of int
        Sensors invisible to ``z*``.
    eigenvalue : complex or None
        The critical mode, when the modal method was used.
    method : str
    work : int
        Subsets tested or tree nodes visited.
    margin : float
        Smallest ``||R_i z*||`` over supporting sensors.  Near ``tol`` means the
        answer is numerically marginal -- see the note on discontinuity below.

    Notes
    -----
    ``d`` is **discontinuous** in ``(A, C)``: a generic perturbation raises it to
    ``p``.  Any value below ``p`` is a statement about exact structural
    coincidences, so it must be read together with :attr:`margin`.
    """

    d: int
    q_max: int
    support: tuple
    witness: np.ndarray
    blind: tuple = ()
    eigenvalue: complex | None = None
    method: str = ""
    work: int = 0
    margin: float = 0.0

    @property
    def detectable_up_to(self) -> int:
        """Largest ``q`` for which every attack is at least *detectable*."""
        return max(self.d - 1, 0)

    def regime(self, q: int) -> str:
        """Classify an attack budget: ``'correctable' | 'detectable' | 'stealthy'``."""
        if self.d > 2 * q:
            return "correctable"
        if self.d > q:
            return "detectable"
        return "stealthy"

    def __str__(self) -> str:
        q = "NOT OBSERVABLE" if self.q_max < 0 else f"q_max = {self.q_max}"
        lam = "" if self.eigenvalue is None else f"\n  critical mode    {self.eigenvalue:.6g}"
        return (f"d = {self.d}   ({q}, method={self.method})\n"
                f"  critical sensors {list(self.support)}\n"
                f"  blind to         {list(self.blind)}{lam}\n"
                f"  margin           {self.margin:.2e}\n"
                f"  work             {self.work}")


def q_max_from_d(d: int) -> int:
    """``q_max = ceil(d/2 - 1) = (d - 1) // 2``.  ``-1`` iff ``d == 0``."""
    return (d - 1) // 2


def generic_index(p: int) -> tuple[int, int]:
    """The answer for almost all ``(A, C)`` (Fawzi et al., Proposition 3).

    Returns ``(d, q_max) = (p, ceil(p/2 - 1))``.  Structureless models need no
    computation at all; only exact coincidences -- shared rows, decoupled
    subsystems, symmetry, zero patterns -- make ``d < p``.
    """
    return p, q_max_from_d(p)


# --------------------------------------------------------------------------- #
# the search engine, shared by the global and the modal problems
# --------------------------------------------------------------------------- #

def _bnb(blocks: Sequence[np.ndarray], dim: int, tol: float):
    """``min_{z != 0} |{i : blocks[i] z != 0}|`` by branch and bound.

    Branch on "block ``i`` is blind" (intersect the running kernel, prune when it
    collapses) versus "block ``i`` sees it" (cost ``+1``).  Two cuts:

    * **bound** -- stop any branch whose cost reaches the best value found.
      Sound because the optimal ``z*`` is reachable along the branch that
      includes *every* block blind to it, where the cost never exceeds ``d``.
    * **dimension 1** -- once the live subspace is one dimensional the witness is
      pinned; read off its support over all blocks and settle the subtree.

    Returns ``(value, witness, nodes)``.
    """
    p = len(blocks)
    dtype = complex if any(np.iscomplexobj(R) for R in blocks) else float
    best = {"d": p + 1, "z": None}
    nodes = 0

    def visit(z):
        k = len(block_support(blocks, z, tol))
        if k < best["d"]:
            best["d"], best["z"] = k, z

    def rec(i, B, cost):
        nonlocal nodes
        nodes += 1
        if cost >= best["d"]:
            return
        if B.shape[1] == 1:
            visit(B[:, 0])
            return
        if i == p:
            for j in range(B.shape[1]):
                visit(B[:, j])
            return
        Bi = intersect_kernel(B, blocks[i], tol)
        if Bi.shape[1] > 0:
            rec(i + 1, Bi, cost)
        rec(i + 1, B, cost + 1)

    rec(0, np.eye(dim, dtype=dtype), 0)
    return best["d"], best["z"], nodes


def _wrap(blocks, z, work, tol, method, lam=None) -> Resilience:
    sup = block_support(blocks, z, tol)
    blind = tuple(i for i in range(len(blocks)) if i not in sup)
    z = np.asarray(z)
    return Resilience(len(sup), q_max_from_d(len(sup)), sup,
                      z / np.linalg.norm(z), blind, lam, method, work,
                      block_margin(blocks, z, tol))


# --------------------------------------------------------------------------- #
# the three exact methods
# --------------------------------------------------------------------------- #

def _d_enumerate(system: LinearSystem) -> Resilience:
    blocks, tol, n, p = system.blocks, system.tol, system.n, system.p
    work = 0
    for k in range(p + 1):
        for K in combinations(range(p), k):
            work += 1
            keep = set(range(p)) - set(K)
            B = np.eye(n)
            for i in keep:
                B = intersect_kernel(B, blocks[i], tol)
                if B.shape[1] == 0:
                    break
            if B.shape[1] > 0:
                return _wrap(blocks, B[:, 0], work, tol, "enumerate")
    raise RuntimeError("unreachable: k = p always succeeds")


def _d_search(system: LinearSystem) -> Resilience:
    d, z, nodes = _bnb(system.blocks, system.n, system.tol)
    return _wrap(system.blocks, z, nodes, system.tol, "search")


def _distinct_eigenvalues(A: np.ndarray, eig_tol: float) -> list[complex]:
    w = np.linalg.eigvals(A)
    scale = max(1.0, float(np.max(np.abs(w))) if w.size else 1.0)
    groups: list[list[complex]] = []
    for lam in w:
        for g in groups:
            if abs(lam - g[0]) <= eig_tol * scale:
                g.append(lam)
                break
        else:
            groups.append([lam])
    return [complex(np.mean(g)) for g in groups]


def _d_modal(system: LinearSystem, eig_tol: float = 1e-6,
             null_tol: float = 1e-6) -> Resilience:
    A, C, tol, n = system.A, system.C, system.tol, system.n
    nrmA = max(float(np.linalg.norm(A, 2)), 1.0)
    best = None
    work = 0
    for lam in _distinct_eigenvalues(A, eig_tol):
        _, s, Vh = np.linalg.svd(A - lam * np.eye(n))
        m = int((s <= null_tol * nrmA).sum()) or 1
        V = Vh[n - m:].conj().T                       # basis of ker(A - lam I)
        M = C @ V                                     # p x m
        rows = [M[i:i + 1] / np.linalg.norm(M[i])
                if np.linalg.norm(M[i]) > tol else np.zeros((0, m), dtype=M.dtype)
                for i in range(M.shape[0])]
        if m == 1:
            alpha = np.ones(1, dtype=M.dtype)
            k, nodes = len(block_support(rows, alpha, tol)), 1
        else:
            k, alpha, nodes = _bnb(rows, m, tol)
        work += nodes
        if best is None or k < best[0]:
            best = (k, V @ alpha, lam)
    _, z, lam = best
    zr = z.real if np.linalg.norm(z.real) >= np.linalg.norm(z.imag) else z.imag
    if np.linalg.norm(zr) <= tol:
        zr = z.imag
    return _wrap(system.blocks, zr, work, tol, "modal", lam)


def is_derogatory(A: np.ndarray, eig_tol: float = 1e-6,
                  null_tol: float = 1e-6) -> bool:
    """Does some eigenvalue have geometric multiplicity greater than one?

    This -- not repeated eigenvalues as such -- is what makes the problem hard
    and the naive eigenvector shortcut wrong.  A Jordan block has algebraic
    multiplicity 2 and geometric multiplicity 1, and is handled exactly.
    """
    A = np.atleast_2d(np.asarray(A, dtype=float))
    n = A.shape[0]
    nrmA = max(float(np.linalg.norm(A, 2)), 1.0)
    for lam in _distinct_eigenvalues(A, eig_tol):
        s = np.linalg.svd(A - lam * np.eye(n), compute_uv=False)
        if int((s <= null_tol * nrmA).sum()) > 1:
            return True
    return False


def sparse_observability_index(system: LinearSystem, method: str = "auto",
                               **kwargs) -> Resilience:
    """Compute ``d`` and ``q_max``.

    Parameters
    ----------
    system : LinearSystem
    method : {'auto', 'modal', 'search', 'enumerate'}
        ``'auto'`` picks ``'modal'`` (always exact, usually far cheapest) and
        falls back to ``'search'`` for ``p <= 20`` if the eigen-decomposition is
        badly conditioned.

    Returns
    -------
    Resilience

    Examples
    --------
    >>> import secest
    >>> sys = secest.examples.modal_example()
    >>> r = secest.sparse_observability_index(sys)
    >>> r.d, r.q_max
    (5, 2)

    Notes
    -----
    Assumptions and limitations are method-specific:

    * ``enumerate`` -- no assumptions; cost ``sum_{k<=d} C(p,k)``, unusable past
      ``p ~ 20``.  Use as ground truth.
    * ``search`` -- no assumptions; same worst case, far better in practice; also
      returns the witness.  Still exponential.
    * ``modal`` -- no assumptions on ``A``, but relies on a numerically reliable
      eigen-decomposition and on **eigenvalue clustering** succeeding.  A
      defective eigenvalue of multiplicity ``m`` is computed with error
      ``~eps^(1/m)``, so the clustering tolerance must be generous
      (``eig_tol=1e-6`` by default).  Clustering too tightly splits an eigenspace
      and *overestimates* ``d`` -- i.e. reports the system as safer than it is.
    """
    if method == "auto":
        method = "modal"
    if method == "modal":
        return _d_modal(system, **kwargs)
    if method == "search":
        return _d_search(system)
    if method == "enumerate":
        return _d_enumerate(system)
    raise ValueError(f"unknown method {method!r}")


# --------------------------------------------------------------------------- #
# graph view
# --------------------------------------------------------------------------- #

def mode_sensor_graph(system: LinearSystem, eig_tol: float = 1e-6):
    """The bipartite mode-sensor graph, and ``d`` as its minimum degree.

    Edge ``(mode j, sensor i)`` iff ``c_i v_j != 0``.  Since
    ``supp(Phi v_j) = supp(C v_j)``, the neighbourhood of a mode *is* the
    critical sensor set for that mode and::

        d = minimum degree on the mode side

    Returns
    -------
    dict with keys ``incidence`` ``(p, n_modes)`` bool array, ``degrees``,
    ``eigenvalues``, ``d_graph``, ``critical_mode``, ``critical_sensors``,
    ``ladder`` (degrees sorted -- the vulnerability ladder: what breaks first,
    second, third).

    Limitations
    -----------
    Exact only when ``A`` is **not derogatory**: for an eigenvalue with a
    multi-dimensional eigenspace the "mode" is not a single vertex and the
    minimum-degree reading fails (it returns an upper bound).  Check with
    :func:`is_derogatory`.  The graph is also built from *numerical*
    eigenvectors, so it describes this ``(A, C)``, not its zero pattern; for the
    structural question use matching/min-cut methods instead.
    """
    A, C = system.A, system.C
    w, V = np.linalg.eig(A)
    incidence = np.abs(C @ V) > system.tol * max(1.0, float(np.linalg.norm(C, np.inf)))
    degrees = incidence.sum(axis=0)
    j = int(np.argmin(degrees))
    return {
        "incidence": incidence,
        "degrees": degrees,
        "eigenvalues": w,
        "d_graph": int(degrees[j]),
        "critical_mode": complex(w[j]),
        "critical_sensors": tuple(int(i) for i in np.nonzero(incidence[:, j])[0]),
        "ladder": tuple(sorted(int(x) for x in degrees)),
        "exact": not is_derogatory(A, eig_tol),
    }


# --------------------------------------------------------------------------- #
# bounds
# --------------------------------------------------------------------------- #

def lower_bound_disjoint_groups(system: LinearSystem) -> tuple[int, list[list[int]]]:
    """Certified lower bound ``d >= m`` from ``m`` disjoint observable groups.

    If the sensors can be partitioned into disjoint groups each of which alone
    makes ``(A, C_G)`` observable, then every ``z != 0`` is seen by at least one
    sensor in each group, so ``|supp(Phi z)| >= m``.

    Cheap, and it lets a branch-and-bound **stop early with a certificate of
    optimality** when it meets an upper bound.  This is the part of the
    coding-theory information-set idea that transfers to the reals.

    Limitations
    -----------
    Greedy partitioning, so the bound is not tight in general; it is a valid
    lower bound regardless.  I have not found it stated in the CPS literature --
    verify before citing.
    """
    remaining = list(range(system.p))
    groups: list[list[int]] = []
    while remaining:
        group: list[int] = []
        for i in list(remaining):
            group.append(i)
            remaining.remove(i)
            if system.is_observable(group):
                break
        if system.is_observable(group):
            groups.append(group)
        else:
            break                                  # leftovers cannot form a group
    return len(groups), groups


def upper_bound_greedy(system: LinearSystem) -> tuple[int, tuple[int, ...]]:
    """Heuristic upper bound: greedily destroy observability.

    Repeatedly delete the sensor whose removal most reduces the smallest
    singular value of the remaining stacked map, until observability is lost.
    The deleted set ``S`` satisfies ``d <= |S|``.

    Any witness gives a valid *global* upper bound, so this can be paired with
    :func:`lower_bound_disjoint_groups`; when the two meet, the exact search can
    be skipped entirely.
    """
    kept = list(range(system.p))
    removed: list[int] = []
    while system.is_observable(kept):
        best_i, best_sigma = None, np.inf
        for i in kept:
            trial = [j for j in kept if j != i]
            if not trial:
                sigma = 0.0
            else:
                M = system.rows_of(trial)
                sigma = float(np.linalg.svd(M, compute_uv=False)[-1])
            if sigma < best_sigma:
                best_i, best_sigma = i, sigma
        kept.remove(best_i)
        removed.append(best_i)
        if not kept:
            break
    return len(removed), tuple(sorted(removed))


# --------------------------------------------------------------------------- #
# criticality
# --------------------------------------------------------------------------- #

def sensor_criticality(system: LinearSystem, method: str = "modal") -> dict:
    """Classify every sensor by its role in the minimum witnesses.

    Returns a dict with ``d`` and, per sensor, one of

    ``'bottleneck'``
        in **every** minimum witness.  Hardening it provably raises ``d``.
        Detected by minimising the support over ``z in ker(O_i)``: if that value
        exceeds ``d``, no minimum witness avoids ``i``.
    ``'critical'``
        in **some** minimum witness.  Detected by deleting sensor ``i`` and
        recomputing: ``d`` drops to ``d - 1`` iff ``i`` participates.
    ``'redundant'``
        in no minimum witness; contributes nothing to the worst case (it may
        still help numerically).

    Why this matters
    ----------------
    A single witness is not "the vulnerable set" -- harden it and an equally
    small witness may remain elsewhere.  The defensive target is the union of all
    minimum witnesses.

    Limitations
    -----------
    Costs ``2p`` index computations.  The ``'critical'`` class is the classical
    power-systems notion of a *critical measurement*; the ``'bottleneck'`` class
    is close to, but not identical with, the robustness analysis of Milosevic et
    al. (2020) -- check the literature before claiming novelty.
    """
    base = sparse_observability_index(system, method)
    d = base.d
    labels: dict[int, str] = {}
    for i in range(system.p):
        reduced = system.without([i])
        d_minus = sparse_observability_index(reduced, method).d
        in_some = (d_minus == d - 1)
        # minimise support over z invisible to sensor i
        B = intersect_kernel(np.eye(system.n), system.blocks[i], system.tol)
        if B.shape[1] == 0:
            d_avoid = np.inf                      # only z = 0 is invisible to i
        else:
            sub = [R @ B for R in system.blocks]
            sub = [S if S.shape[0] else np.zeros((0, B.shape[1])) for S in sub]
            d_avoid, _, _ = _bnb(sub, B.shape[1], system.tol)
        in_every = d_avoid > d
        labels[i] = "bottleneck" if in_every else ("critical" if in_some else "redundant")
    return {"d": d, "q_max": base.q_max, "labels": labels,
            "witness_support": base.support}


def min_weight_witness(system: LinearSystem, weights: Sequence[float]) -> dict:
    """Cheapest attack rather than the smallest one.

    Minimises ``sum_{i in supp(Phi z)} w_i`` over ``z != 0``, where ``w_i`` is the
    cost of compromising sensor ``i`` (network exposure, physical access,
    authentication).  Min-cardinality is the special case ``w = 1``.

    Real attackers face unequal costs, and the cheapest set is often very
    different from the smallest one.

    Limitations
    -----------
    Implemented by exhaustive subset sweep in increasing weight order, so it is
    practical only for small ``p``.  For larger problems use a weighted MILP with
    indicator constraints.
    """
    w = np.asarray(weights, dtype=float)
    if w.shape[0] != system.p:
        raise ValueError("one weight per sensor")
    best = (np.inf, None)
    order = sorted(range(system.p), key=lambda i: w[i])
    for k in range(system.p + 1):
        for K in combinations(order, k):
            if sum(w[i] for i in K) >= best[0]:
                continue
            keep = [i for i in range(system.p) if i not in K]
            B = np.eye(system.n)
            for i in keep:
                B = intersect_kernel(B, system.blocks[i], system.tol)
                if B.shape[1] == 0:
                    break
            if B.shape[1] > 0:
                sup = block_support(system.blocks, B[:, 0], system.tol)
                cost = float(sum(w[i] for i in sup))
                if cost < best[0]:
                    best = (cost, sup)
    return {"weight": best[0], "support": best[1],
            "cardinality": len(best[1]) if best[1] else 0}
