"""Exact computation of the sparse-observability index d, and hence of the number of
correctable sensor attacks q, for

    Fawzi, Tabuada & Diggavi, "Secure estimation and control for cyber-physical systems
    under adversarial attacks", IEEE TAC 59(6):1454-1467, 2014.   arXiv:1205.5073

Setting
-------
    x(t+1) = A x(t),    y(t) = C x(t) + e(t),    |supp(e(t))| <= q, support fixed in t

    O_i  = [c_i; c_i A; ...; c_i A^{n-1}]                per-sensor observability block
    Phi z = (O_1 z, ..., O_p z),  supp(Phi z) = {i : O_i z != 0}
    d    = min_{z != 0} |supp(Phi z)|

Proposition 2 of the paper: q errors are correctable after T steps iff
|supp(Cz) u supp(CAz) u ... u supp(CA^{T-1} z)| > 2q for every z != 0.  With T = n
(Cayley-Hamilton) that is exactly  d > 2q, so

    q_max = ceil(d/2 - 1) = (d - 1) // 2          [the paper's own formula, ceil(s/2 - 1)]

and the three regimes are
    q <  d/2   correctable      d/2 <= q < d   detectable only      q >= d   stealthy.

Methods implemented
-------------------
    d_enumerate(A, C)   the paper's own algorithm: smallest K whose complement has a
                        nontrivial joint kernel.  Up to 2^p rank tests.
    d_search(A, C)      same tree with kernel-intersection pruning + a bound.
    d_modal(A, C)       EXACT reduction to at most n eigenspace problems:
                            d = min over eigenvalues L of A of
                                min{ |supp(C v)| : 0 != v in ker(A - L I) }
                        Polynomial when every geometric multiplicity is 1.  For a
                        derogatory eigenvalue the inner problem is a cospark of a p x m
                        matrix, solved here exactly by the same branch and bound.
    d_eigen_naive(A, C) Lemma 1 applied literally to the eigenvectors returned by eig().
                        Correct under Lemma 1's hypothesis (n eigenvalues of distinct
                        magnitude); WRONG for derogatory A -- kept to demonstrate the
                        failure, see demo case 5.

Numerics: every O_i is replaced by an orthonormal basis of its row space, built by
Arnoldi-style orthogonalization rather than by forming A^k.  Same kernel, singular values
all in [0,1], so a fixed threshold is meaningful.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations

import numpy as np


@dataclass
class Result:
    d: int                       # sparse-observability index
    q_max: int                   # correctable attacks; -1 means not observable
    support: tuple               # the d sensors that see the witness
    witness: np.ndarray          # z != 0 attaining the minimum
    work: int = 0                # subsets tested / nodes visited
    blind: tuple = field(default=())
    eigenvalue: complex | None = None      # set by d_modal

    def __str__(self) -> str:
        q = "system not observable" if self.q_max < 0 else f"q_max = {self.q_max}"
        lam = "" if self.eigenvalue is None else f"\n  critical eigenvalue    {self.eigenvalue:.6g}"
        return (f"d = {self.d}  ({q})\n"
                f"  witness seen by sensors {list(self.support)}\n"
                f"  blind to               {list(self.blind)}{lam}\n"
                f"  work                   {self.work}")


# ------------------------------------------------------------------ core primitives

def _intersect(B, R, tol):
    """Orthonormal basis of span(B) & ker(R).  B has orthonormal columns.  Complex-safe."""
    if R.shape[0] == 0 or B.shape[1] == 0:
        return B
    M = R @ B
    _, s, Vh = np.linalg.svd(M, full_matrices=True)
    rank = int((s > tol).sum())
    return B @ Vh[rank:].conj().T          # orthonormal columns are preserved


def _support(blocks, z, tol):
    z = z / np.linalg.norm(z)
    return tuple(i for i, R in enumerate(blocks)
                 if R.shape[0] and np.linalg.norm(R @ z) > tol)


def _bnb(blocks, dim, tol):
    """min_{z != 0} |{i : blocks[i] z != 0}| by branch and bound.

    Branch on "block i is blind" (intersect the running kernel, prune when it collapses)
    vs "block i sees it" (cost +1).  Bound on the best value found; closed form once the
    live subspace is one dimensional.  Returns (value, witness, nodes).
    """
    p = len(blocks)
    dtype = complex if any(np.iscomplexobj(R) for R in blocks) else float
    best = {"d": p + 1, "z": None}
    nodes = 0

    def visit(z):
        k = len(_support(blocks, z, tol))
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
        Bi = _intersect(B, blocks[i], tol)
        if Bi.shape[1] > 0:
            rec(i + 1, Bi, cost)
        rec(i + 1, B, cost + 1)

    rec(0, np.eye(dim, dtype=dtype), 0)
    return best["d"], best["z"], nodes


def _sensor_rowspaces(A, C, tol):
    """Orthonormal basis of rowspace(O_i) per sensor, as an (r_i x n) array."""
    A = np.asarray(A, dtype=float)
    C = np.atleast_2d(np.asarray(C, dtype=float))
    n = A.shape[0]
    nrm = np.linalg.norm(A, 2)
    As = A / nrm if nrm > 0 else A          # rescaling A rescales rows only

    spaces = []
    for c in C:
        Q: list[np.ndarray] = []
        v = c.astype(float).copy()
        nv = np.linalg.norm(v)
        if nv > 0:
            v = v / nv
        while len(Q) < n:
            n0 = np.linalg.norm(v)
            if n0 <= tol:
                break
            w = v.copy()
            for _ in range(2):                      # Gram-Schmidt twice, for stability
                for q in Q:
                    w = w - (w @ q) * q
            nw = np.linalg.norm(w)
            if nw <= tol * n0:                      # Krylov space closed
                break
            q = w / nw
            Q.append(q)
            v = q @ As
        spaces.append(np.array(Q) if Q else np.zeros((0, n)))
    return spaces


def _wrap(blocks, z, work, tol, lam=None):
    sup = _support(blocks, z, tol)
    blind = tuple(i for i in range(len(blocks)) if i not in sup)
    return Result(len(sup), (len(sup) - 1) // 2, sup, z / np.linalg.norm(z),
                  work, blind, lam)


# --------------------------------------------------- 1. the paper's own brute force

def d_enumerate(A, C, tol=1e-9):
    """Sweep k = 0,1,2,...; for every k-subset K test whether the sensors outside K have
    a nontrivial joint kernel.  The first k that works is d.  sum_{k<=d} C(p,k) tests."""
    spaces = _sensor_rowspaces(A, C, tol)
    n, p = np.asarray(A).shape[0], len(spaces)
    work = 0
    for k in range(p + 1):
        for K in combinations(range(p), k):
            work += 1
            keep = set(range(p)) - set(K)
            B = np.eye(n)
            for i in keep:
                B = _intersect(B, spaces[i], tol)
                if B.shape[1] == 0:
                    break
            if B.shape[1] > 0:
                return _wrap(spaces, B[:, 0], work, tol)
    raise RuntimeError("unreachable: k = p always succeeds")


# ------------------------------------------------------- 2. pruned version of the same

def d_search(A, C, tol=1e-9):
    spaces = _sensor_rowspaces(A, C, tol)
    n = np.asarray(A).shape[0]
    d, z, nodes = _bnb(spaces, n, tol)
    return _wrap(spaces, z, nodes, tol)


# ---------------------------------------------- 3. exact modal (eigenspace) reduction

def _distinct_eigenvalues(A, eig_tol):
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


def d_modal(A, C, tol=1e-9, eig_tol=1e-6, null_tol=1e-6):
    """d = min over eigenvalues L of min{ |supp(Cv)| : 0 != v in ker(A - L I) }.

    Exact for every A.  The unobservable subspace of any sensor set is A-invariant, hence
    contains an eigenvector, hence some minimiser of |supp(Phi z)| is an eigenvector; and
    for an eigenvector supp(Phi v) = supp(C v) because c_i A^k v = L^k c_i v.

    Cost: one n x n eigensolve, then per eigenvalue either a single support count
    (geometric multiplicity 1) or a cospark of a p x m matrix (multiplicity m > 1).
    """
    A = np.asarray(A, dtype=float)
    C = np.atleast_2d(np.asarray(C, dtype=float))
    n = A.shape[0]
    nrmA = max(np.linalg.norm(A, 2), 1.0)
    best = None
    work = 0

    for lam in _distinct_eigenvalues(A, eig_tol):
        _, s, Vh = np.linalg.svd(A - lam * np.eye(n))
        m = int((s <= null_tol * nrmA).sum())
        if m == 0:                                  # tolerance too tight; take the last
            m = 1
        V = Vh[n - m:].conj().T                     # n x m orthonormal basis of ker(A - L I)
        M = C @ V                                   # p x m
        rows = [M[i:i + 1] / np.linalg.norm(M[i])
                if np.linalg.norm(M[i]) > tol else np.zeros((0, m), dtype=M.dtype)
                for i in range(M.shape[0])]
        if m == 1:
            alpha = np.ones(1, dtype=M.dtype)
            k, nodes = len(_support(rows, alpha, tol)), 1
        else:
            k, alpha, nodes = _bnb(rows, m, tol)
        work += nodes
        if best is None or k < best[0]:
            best = (k, V @ (alpha if m > 1 else np.ones(1, dtype=M.dtype)), lam)

    k, z, lam = best
    spaces = _sensor_rowspaces(A, C, tol)
    zr = z.real if np.linalg.norm(z.real) >= np.linalg.norm(z.imag) else z.imag
    if np.linalg.norm(zr) <= tol:                   # purely imaginary representative
        zr = z.imag
    return _wrap(spaces, zr, work, tol, lam)


# ------------------------------- 4. Lemma 1 taken literally (fails for derogatory A)

def d_eigen_naive(A, C, tol=1e-9):
    """min |supp(Cv)| over the eigenvectors eig() happens to return.

    Valid under Fawzi et al. Lemma 1 (n eigenvalues of distinct magnitude).  For a
    derogatory eigenvalue an arbitrary basis of the eigenspace can miss the minimiser
    entirely -- it reports an UPPER bound on d, never a lower one.
    """
    A = np.asarray(A, dtype=float)
    C = np.atleast_2d(np.asarray(C, dtype=float))
    rows = np.linalg.norm(C, axis=1)
    rows[rows == 0] = 1.0
    _, V = np.linalg.eig(A)
    return min(int(np.sum(np.abs(C @ (V[:, j] / np.linalg.norm(V[:, j]))) / rows > tol))
               for j in range(V.shape[1]))


def q_from_d(d):
    """The paper writes ceil(d/2 - 1); identical to (d-1)//2 for every integer d."""
    return (d - 1) // 2


# ---------------------------------------------------------------------------- demo

def _demo():
    rng = np.random.default_rng(0)
    line = "=" * 66

    print(line)
    print("1. n=3, p=6, generic C -- every sensor sees every mode")
    A1 = np.diag([1.0, 2.0, 3.0])
    C1 = rng.normal(size=(6, 3))
    print(d_search(A1, C1))
    print(f"  d_modal agrees: {d_modal(A1, C1).d}\n")

    print(line)
    print("2. sensors 0,1,2 blind to the third mode")
    C2 = C1.copy()
    C2[:3, 2] = 0.0
    print(d_search(A1, C2))
    print(f"  d_modal agrees: {d_modal(A1, C2).d}\n")

    print(line)
    print("3. nobody sees the third mode -> not observable at all")
    C3 = C1.copy()
    C3[:, 2] = 0.0
    print(d_search(A1, C3))
    print(f"  d_modal agrees: {d_modal(A1, C3).d}\n")

    print(line)
    print("4. DEFECTIVE but not derogatory: Jordan block, geometric multiplicity 1")
    J = np.array([[2.0, 1.0, 0.0], [0.0, 2.0, 0.0], [0.0, 0.0, 5.0]])
    C4 = np.array([[1.0, 0, 0], [1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0], [1.0, 1, 1]])
    print(d_search(J, C4))
    print(f"  d_modal agrees: {d_modal(J, C4).d}   (the modal route IS valid here)\n")

    print(line)
    print("5. DEROGATORY: eigenvalue 2 with a 2-dimensional eigenspace")
    D = np.diag([2.0, 2.0, 5.0])
    C5 = np.array([[1.0, 1, 0], [1.0, 1, 0], [1.0, 1, 0],
                   [1.0, 0, 0], [0, 0, 1.0], [1.0, 1, 1], [0, 1.0, 1]])
    r5 = d_search(D, C5)
    print(r5)
    print(f"  d_modal        : {d_modal(D, C5).d}   (exact: searches inside the eigenspace)")
    print(f"  d_eigen_naive  : {d_eigen_naive(D, C5)}   <-- WRONG, misses v = e1 - e2\n")

    print(line)
    print("cross-validation on random systems")
    families = {
        "distinct real eigenvalues": "distinct",
        "defective (Jordan blocks)": "defective",
        "derogatory (repeated eigenspaces)": "derogatory",
    }
    for label, kind in families.items():
        bad = naive_bad = 0
        trials = 30
        for _ in range(trials):
            n = int(rng.integers(2, 5))
            p = int(rng.integers(3, 9))
            if kind == "distinct":
                lam = rng.permutation(np.arange(1.0, 1.0 + n)) * rng.uniform(0.5, 2.0)
                A = np.diag(lam)
            elif kind == "defective":
                A = np.diag(rng.permutation(np.arange(1.0, 1.0 + n)))
                if n >= 2:
                    A[0, 1] = 1.0
                    A[1, 1] = A[0, 0]                       # a genuine Jordan block
            else:
                lam = np.arange(1.0, 1.0 + n)
                lam[: max(2, n // 2)] = 1.0                 # repeated eigenvalue, diagonal
                A = np.diag(lam)
            T = rng.normal(size=(n, n))
            while abs(np.linalg.det(T)) < 1e-2:
                T = rng.normal(size=(n, n))
            A = T @ A @ np.linalg.inv(T)
            C = rng.normal(size=(p, n)) * (rng.random((p, n)) > 0.35)
            C = C @ T
            a, b, c = d_enumerate(A, C).d, d_search(A, C).d, d_modal(A, C).d
            if not (a == b == c):
                bad += 1
            if d_eigen_naive(A, C) != a:
                naive_bad += 1
        print(f"  {label:34s}  exact methods agree {trials - bad}/{trials}"
              f"   |  d_eigen_naive wrong {naive_bad}/{trials}")

    print(line)
    print("cost comparison, p = 16 sensors, n = 6 states")
    A6 = np.diag(np.arange(1.0, 7.0))
    C6 = rng.normal(size=(16, 6))
    C6[:5, 5] = 0.0
    e, s, m = d_enumerate(A6, C6), d_search(A6, C6), d_modal(A6, C6)
    print(f"  enumerate : d={e.d}  subsets tested {e.work}")
    print(f"  search    : d={s.d}  nodes visited  {s.work}")
    print(f"  modal     : d={m.d}  inner nodes    {m.work}  (+ one eigensolve)")
    print(f"  q_max = {q_from_d(s.d)}  (paper's ceil(d/2 - 1) = {int(np.ceil(s.d/2 - 1))})")


if __name__ == "__main__":
    _demo()
