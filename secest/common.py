"""
Core linear algebra and the :class:`LinearSystem` container.

Mathematical setting
--------------------
Plant, over a window of ``T`` samples::

    x(t+1) = A x(t),   y(t) = C x(t) + e(t),   |supp e(t)| <= q

with the attack support fixed over the window and the attack magnitude
arbitrary and unbounded.  Per-sensor observability blocks and the stacked map::

    O_i = [c_i; c_i A; ...; c_i A^{T-1}]        (T, n)
    Phi = [O_1; ...; O_p]                       (p*T, n)
    supp(Phi z) = { i : O_i z != 0 }

By Cayley-Hamilton nothing is gained beyond ``T = n``, which is the default.

Numerical policy
----------------
The raw block ``O_i`` is exponentially ill-conditioned: its rows ``c_i A^k``
align with the dominant eigenvector as ``k`` grows.  Forming it explicitly and
taking ranks gives wrong answers for even moderate ``n`` or spectral radius.
Every routine here instead uses an **orthonormal basis of the row space** of
``O_i``, built by Arnoldi-style orthogonalisation of the Krylov sequence.  Two
facts make this free:

* any matrix with the same row space has the same kernel, and only the kernel
  matters for observability;
* rescaling ``A -> A/||A||_2`` rescales rows of ``O_i``, leaving the row space
  untouched.

After the change of representation every singular value lies in ``[0, 1]``, so a
fixed tolerance is meaningful, and the quantities being thresholded are
principal angles between subspaces rather than singular values of a badly scaled
stack.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

import numpy as np

__all__ = [
    "DEFAULT_TOL",
    "orthonormal_rowspace",
    "sensor_blocks",
    "intersect_kernel",
    "block_support",
    "null_space",
    "LinearSystem",
]

DEFAULT_TOL = 1e-9


# --------------------------------------------------------------------------- #
# low level
# --------------------------------------------------------------------------- #

def null_space(M: np.ndarray, tol: float = DEFAULT_TOL) -> np.ndarray:
    """Orthonormal basis of ``ker M``, complex-safe.

    Parameters
    ----------
    M : (m, k) array_like
    tol : float
        Absolute threshold on singular values.  Meaningful only if ``M`` is
        scaled; all internal callers pass matrices whose singular values lie in
        ``[0, 1]``.

    Returns
    -------
    (k, k - rank) ndarray with orthonormal columns.
    """
    M = np.atleast_2d(M)
    if M.shape[0] == 0:
        return np.eye(M.shape[1], dtype=M.dtype)
    _, s, Vh = np.linalg.svd(M, full_matrices=True)
    rank = int((s > tol).sum())
    return Vh[rank:].conj().T


def orthonormal_rowspace(c: np.ndarray, A: np.ndarray, T: int,
                         tol: float = DEFAULT_TOL) -> np.ndarray:
    """Orthonormal basis of the row space of ``[c; cA; ...; cA^{T-1}]``.

    Built by Arnoldi iteration on the Krylov sequence rather than by forming
    powers of ``A``.

    Returns
    -------
    (r, n) ndarray with orthonormal rows, ``r`` the numerical rank; an empty
    ``(0, n)`` array if the sensor sees nothing.

    Notes
    -----
    Assumes ``A`` has been pre-scaled by the caller so that ``||A||_2 <= 1``.
    """
    n = A.shape[0]
    Q: list[np.ndarray] = []
    v = np.asarray(c, dtype=float).copy()
    nv = np.linalg.norm(v)
    if nv > 0:
        v = v / nv
    while len(Q) < T and len(Q) < n:
        n0 = np.linalg.norm(v)
        if n0 <= tol:
            break
        w = v.copy()
        for _ in range(2):                       # Gram-Schmidt twice, for stability
            for q in Q:
                w = w - (w @ q) * q
        nw = np.linalg.norm(w)
        if nw <= tol * n0:                       # Krylov subspace is A-invariant
            break
        q = w / nw
        Q.append(q)
        v = q @ A
    return np.array(Q) if Q else np.zeros((0, n))


def sensor_blocks(A: np.ndarray, C: np.ndarray, T: int | None = None,
                  tol: float = DEFAULT_TOL) -> list[np.ndarray]:
    """Orthonormal row-space bases of ``O_1, ..., O_p``.

    These are the objects every algorithm in :mod:`secest` actually consumes.
    """
    A = np.asarray(A, dtype=float)
    C = np.atleast_2d(np.asarray(C, dtype=float))
    n = A.shape[0]
    T = n if T is None else T
    nrm = np.linalg.norm(A, 2)
    As = A / nrm if nrm > 0 else A
    return [orthonormal_rowspace(c, As, T, tol) for c in C]


def intersect_kernel(B: np.ndarray, R: np.ndarray,
                     tol: float = DEFAULT_TOL) -> np.ndarray:
    """Orthonormal basis of ``span(B) & ker(R)``.

    ``B`` must have orthonormal columns.  Because the result is ``B @ Z`` with
    ``Z`` orthonormal, orthonormality is preserved down an entire search tree at
    no cost -- this is what makes the null-space search numerically stable.
    """
    if R.shape[0] == 0 or B.shape[1] == 0:
        return B
    return B @ null_space(R @ B, tol)


def block_support(blocks: Sequence[np.ndarray], z: np.ndarray,
                  tol: float = DEFAULT_TOL) -> tuple[int, ...]:
    """``supp(Phi z)`` -- the sensors that see the direction ``z``."""
    z = np.asarray(z)
    z = z / np.linalg.norm(z)
    return tuple(i for i, R in enumerate(blocks)
                 if R.shape[0] and np.linalg.norm(R @ z) > tol)


def block_margin(blocks: Sequence[np.ndarray], z: np.ndarray,
                 tol: float = DEFAULT_TOL) -> float:
    """Smallest ``||R_i z||`` over the sensors that see ``z``.

    A robustness margin: if it is close to ``tol`` then one supporting sensor is
    nearly blind to ``z``, i.e. the system is nearly one error-correction level
    worse than reported.  ``d`` is discontinuous in ``(A, C)``, so this number
    should always be reported alongside it.
    """
    z = np.asarray(z)
    z = z / np.linalg.norm(z)
    vals = [np.linalg.norm(R @ z) for R in blocks
            if R.shape[0] and np.linalg.norm(R @ z) > tol]
    return float(min(vals)) if vals else 0.0


# --------------------------------------------------------------------------- #
# system container
# --------------------------------------------------------------------------- #

@dataclass
class LinearSystem:
    """A plant ``(A, C)`` plus the derived objects every method needs.

    Parameters
    ----------
    A : (n, n) array_like
    C : (p, n) array_like
    T : int, optional
        Window length.  Defaults to ``n``; larger values are accepted but buy
        nothing (Cayley-Hamilton) and cost conditioning.
    tol : float
        Numerical threshold used throughout.

    Notes
    -----
    Assumes linear, time-invariant, discrete-time dynamics; no input, or a known
    input already subtracted from ``y``; sensor attacks only; attack support
    fixed over the window.  See ``secest.LIMITATIONS`` for what breaks outside
    those brackets.

    Examples
    --------
    >>> import numpy as np, secest
    >>> sys = secest.LinearSystem(np.diag([1.2, 0.8]), np.array([[1., 1.], [1., 0.]]))
    >>> sys.n, sys.p
    (2, 2)
    """

    A: np.ndarray
    C: np.ndarray
    T: int | None = None
    tol: float = DEFAULT_TOL

    def __post_init__(self):
        self.A = np.atleast_2d(np.asarray(self.A, dtype=float))
        self.C = np.atleast_2d(np.asarray(self.C, dtype=float))
        if self.A.shape[0] != self.A.shape[1]:
            raise ValueError("A must be square")
        if self.C.shape[1] != self.A.shape[0]:
            raise ValueError("C must have n columns")
        if self.T is None:
            self.T = self.A.shape[0]
        self._blocks: list[np.ndarray] | None = None
        self._phi: np.ndarray | None = None

    # -- shapes ------------------------------------------------------------- #
    @property
    def n(self) -> int:
        """Number of states."""
        return self.A.shape[0]

    @property
    def p(self) -> int:
        """Number of sensors."""
        return self.C.shape[0]

    # -- derived objects ---------------------------------------------------- #
    @property
    def blocks(self) -> list[np.ndarray]:
        """Orthonormal row-space bases of the per-sensor blocks (cached)."""
        if self._blocks is None:
            self._blocks = sensor_blocks(self.A, self.C, self.T, self.tol)
        return self._blocks

    @property
    def Phi(self) -> np.ndarray:
        """The raw stacked map, ``(p*T, n)``.

        Used only where the *values* matter: simulation, residuals, syndromes.
        Never used for rank or kernel decisions -- see :attr:`blocks`.
        """
        if self._phi is None:
            rows = []
            for i in range(self.p):
                r = self.C[i].copy()
                blk = np.zeros((self.T, self.n))
                for k in range(self.T):
                    blk[k] = r
                    r = r @ self.A
                rows.append(blk)
            self._phi = np.vstack(rows)
        return self._phi

    def block(self, i: int) -> np.ndarray:
        """Raw ``O_i``, shape ``(T, n)``."""
        return self.Phi[i * self.T:(i + 1) * self.T]

    def rows_of(self, sensors: Iterable[int]) -> np.ndarray:
        """Stacked ``O_i`` for the given sensors."""
        sensors = list(sensors)
        if not sensors:
            return np.zeros((0, self.n))
        return np.vstack([self.block(i) for i in sensors])

    # -- observability ------------------------------------------------------ #
    def is_observable(self, sensors: Iterable[int] | None = None) -> bool:
        """Is ``(A, C_S)`` observable?  Decided on the orthonormalised blocks."""
        sensors = range(self.p) if sensors is None else sensors
        B = np.eye(self.n)
        for i in sensors:
            B = intersect_kernel(B, self.blocks[i], self.tol)
            if B.shape[1] == 0:
                return True
        return B.shape[1] == 0

    # -- data --------------------------------------------------------------- #
    def measure(self, x: np.ndarray, E: np.ndarray | None = None,
                noise: float = 0.0, rng: np.random.Generator | None = None
                ) -> np.ndarray:
        """Simulate a measurement window.

        Returns ``Y`` of shape ``(p, T)`` with ``Y[i, t] = (O_i x)[t] + E[i, t]``.
        """
        x = np.asarray(x, dtype=float).reshape(-1)
        Y = (self.Phi @ x).reshape(self.p, self.T)
        if E is not None:
            Y = Y + np.asarray(E, dtype=float).reshape(self.p, self.T)
        if noise:
            rng = np.random.default_rng() if rng is None else rng
            Y = Y + noise * rng.standard_normal(Y.shape)
        return Y

    def residual(self, Y: np.ndarray, sensors: Iterable[int] | None = None
                 ) -> float:
        """Relative least-squares residual of a sensor set.

        Zero iff a single state explains all of them exactly.  This one quantity
        underlies detection, identification and reconstruction alike.
        """
        sensors = list(range(self.p) if sensors is None else sensors)
        if not sensors:
            return 0.0
        M = self.rows_of(sensors)
        yv = np.asarray(Y)[sensors].reshape(-1)
        r = yv - M @ (np.linalg.pinv(M) @ yv)
        return float(np.linalg.norm(r) / max(1.0, np.linalg.norm(yv)))

    def least_squares(self, Y: np.ndarray,
                      sensors: Iterable[int] | None = None) -> np.ndarray:
        """State estimate from the given sensors.  Well posed iff they observe."""
        sensors = list(range(self.p) if sensors is None else sensors)
        M = self.rows_of(sensors)
        yv = np.asarray(Y)[sensors].reshape(-1)
        return np.linalg.pinv(M) @ yv

    def parity_matrix(self) -> np.ndarray:
        """Rows spanning the **left** null space of ``Phi``.

        Then ``P @ Phi == 0`` and, for stacked ``y`` and ``e``::

            s = P y = P (Phi x + e) = P e

        The state is projected out: ``s`` is a *syndrome* depending only on the
        attack.  This is the bridge to sparse recovery and to classical
        parity-space fault detection.
        """
        scale = max(1.0, float(np.linalg.norm(self.Phi, 2)))
        return null_space(self.Phi.T / scale, self.tol).T

    # -- convenience -------------------------------------------------------- #
    def without(self, sensors: Iterable[int]) -> "LinearSystem":
        """The same plant with the given sensors removed."""
        drop = set(sensors)
        keep = [i for i in range(self.p) if i not in drop]
        return LinearSystem(self.A, self.C[keep], self.T, self.tol)

    def __repr__(self) -> str:
        return f"LinearSystem(n={self.n}, p={self.p}, T={self.T})"
