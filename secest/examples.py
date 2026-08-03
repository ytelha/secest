"""
Canned systems with known answers, for testing and for teaching.

Each one isolates a specific phenomenon.  ``modal_example`` is the system used in
the MATLAB walkthrough and in the package's own tests.
"""

from __future__ import annotations

import numpy as np

from .common import LinearSystem

__all__ = ["modal_example", "jordan_example", "derogatory_example",
           "generic_example", "unobservable_example"]


def modal_example() -> LinearSystem:
    """4 states, 8 sensors, ``d = 5``, ``q_max = 2``.

    Written in modal coordinates with eigenvalues of distinct magnitude, so
    Fawzi et al. Lemma 1 applies verbatim and ``d`` is simply the smallest number
    of nonzeros in any **column** of ``C``.  Critical mode ``lambda = -0.5``,
    critical sensors ``{0, 2, 3, 4, 6}`` (zero-based).
    """
    A = np.diag([1.2, 0.8, -0.5, 2.0])
    C = np.array([[1., 1, 1, 0],
                  [1., 1, 0, 1],
                  [1., 0, 1, 1],
                  [1., 1, 1, 1],
                  [1., 1, 1, 1],
                  [1., 1, 0, 1],
                  [1., 0, 1, 0],
                  [1., 1, 0, 1]])
    return LinearSystem(A, C)


def jordan_example() -> LinearSystem:
    """Defective but **not** derogatory: ``d = 2``.

    Eigenvalue 2 has algebraic multiplicity 2 and geometric multiplicity 1.
    Repeated eigenvalues alone are not an obstruction -- the modal method is
    exact here.  Critical sensors ``{3, 4}``.
    """
    A = np.array([[2., 1, 0], [0, 2., 0], [0, 0, 5.]])
    C = np.array([[1., 0, 0], [1., 0, 0], [0, 1., 0], [0, 0, 1.], [1., 1, 1]])
    return LinearSystem(A, C)


def derogatory_example() -> LinearSystem:
    """Derogatory: eigenvalue 2 with a two-dimensional eigenspace, ``d = 2``.

    Any basis an eigensolver returns for ``span(e0, e1)`` gives support 5, but
    ``v = e0 - e1`` is seen by only two sensors.  This is the case where naive
    per-eigenvector evaluation fails -- and it fails in the dangerous direction,
    reporting the system as *safer* than it is.  Critical sensors ``{3, 6}``.
    """
    A = np.diag([2., 2., 5.])
    C = np.array([[1., 1, 0], [1., 1, 0], [1., 1, 0],
                  [1., 0, 0], [0, 0, 1.], [1., 1, 1], [0, 1., 1]])
    return LinearSystem(A, C)


def generic_example(n: int = 3, p: int = 6, seed: int = 0) -> LinearSystem:
    """A structureless random system: ``d = p`` by Proposition 3.

    For almost all ``(A, C)`` the index is maximal.  If your model has no
    structure, you already know the answer without computing anything.
    """
    rng = np.random.default_rng(seed)
    A = np.diag(np.arange(1.0, 1.0 + n))
    C = rng.normal(size=(p, n))
    return LinearSystem(A, C)


def unobservable_example() -> LinearSystem:
    """No sensor sees the last mode: ``d = 0``, ``q_max = -1``.

    Always test this case first -- ``d = 0`` means the plant is not observable
    even without an attack, and every downstream number is meaningless.
    """
    A = np.diag([1., 2., 3.])
    C = np.array([[1., 1, 0], [1., 0, 0], [0, 1., 0], [1., 1, 0]])
    return LinearSystem(A, C)
