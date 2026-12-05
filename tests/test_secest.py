"""
Test suite for :mod:`secest`.

Run with ``pytest``, or directly:  ``python tests/test_secest.py``.

Every numeric expectation here was cross-checked against an independent
implementation before being written down.
"""

from __future__ import annotations

import os
import sys
from unittest import SkipTest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from itertools import combinations

import numpy as np

import secest
from secest import attacks, detection, examples, identification, reconstruction, resilience

TOL = 1e-8


# --------------------------------------------------------------------------- #
# P1 -- resilience
# --------------------------------------------------------------------------- #

def test_modal_example_index():
    sys = examples.modal_example()
    for method in ("enumerate", "search", "modal"):
        r = resilience.sparse_observability_index(sys, method)
        assert r.d == 5, (method, r.d)
        assert r.q_max == 2
        assert set(r.support) == {0, 2, 3, 4, 6}
    assert r.regime(2) == "correctable"
    assert r.regime(3) == "detectable"
    assert r.regime(5) == "stealthy"


def test_q_formula_matches_paper():
    """(d-1)//2 equals the paper's ceil(d/2 - 1) for every integer d."""
    import math
    for d in range(-2, 200):
        assert resilience.q_max_from_d(d) == math.ceil(d / 2 - 1)


def test_jordan_defective_is_not_an_obstruction():
    sys = examples.jordan_example()
    ds = {m: resilience.sparse_observability_index(sys, m).d
          for m in ("enumerate", "search", "modal")}
    assert set(ds.values()) == {2}, ds
    assert not resilience.is_derogatory(sys.A)


def test_derogatory_needs_the_eigenspace_search():
    sys = examples.derogatory_example()
    ds = {m: resilience.sparse_observability_index(sys, m).d
          for m in ("enumerate", "search", "modal")}
    assert set(ds.values()) == {2}, ds
    assert resilience.is_derogatory(sys.A)
    # the naive per-eigenvector reading is wrong here, and wrong in the
    # dangerous direction (it over-reports d)
    _, V = np.linalg.eig(sys.A)
    naive = min(int(np.sum(np.abs(sys.C @ V[:, j]) > TOL)) for j in range(sys.n))
    assert naive > 2


def test_unobservable_plant():
    r = resilience.sparse_observability_index(examples.unobservable_example())
    assert r.d == 0 and r.q_max == -1


def test_generic_systems_are_maximal():
    sys = examples.generic_example(n=3, p=6)
    r = resilience.sparse_observability_index(sys)
    assert (r.d, r.q_max) == resilience.generic_index(sys.p)


def test_methods_agree_on_random_families():
    rng = np.random.default_rng(7)
    for kind in ("distinct", "defective", "derogatory"):
        for _ in range(12):
            n = int(rng.integers(2, 5))
            p = int(rng.integers(3, 8))
            if kind == "distinct":
                A = np.diag(rng.permutation(np.arange(1.0, 1.0 + n)))
            elif kind == "defective":
                A = np.diag(np.arange(1.0, 1.0 + n))
                if n >= 2:
                    A[0, 1] = 1.0
                    A[1, 1] = A[0, 0]
            else:
                lam = np.arange(1.0, 1.0 + n)
                lam[:max(2, n // 2)] = 1.0
                A = np.diag(lam)
            T = rng.normal(size=(n, n))
            while abs(np.linalg.det(T)) < 1e-2:
                T = rng.normal(size=(n, n))
            A = T @ A @ np.linalg.inv(T)
            C = rng.normal(size=(p, n)) * (rng.random((p, n)) > 0.35) @ T
            sys = secest.LinearSystem(A, C)
            ds = {m: resilience.sparse_observability_index(sys, m).d
                  for m in ("enumerate", "search", "modal")}
            assert len(set(ds.values())) == 1, (kind, ds)


def test_graph_view_matches():
    sys = examples.modal_example()
    g = resilience.mode_sensor_graph(sys)
    r = resilience.sparse_observability_index(sys)
    assert g["exact"] and g["d_graph"] == r.d
    assert set(g["critical_sensors"]) == set(r.support)
    assert g["ladder"] == (5, 6, 6, 8)


def test_bounds_bracket_the_answer():
    for sys in (examples.modal_example(), examples.jordan_example(),
                examples.generic_example(3, 6)):
        d = resilience.sparse_observability_index(sys).d
        lb, _ = resilience.lower_bound_disjoint_groups(sys)
        ub, _ = resilience.upper_bound_greedy(sys)
        assert lb <= d <= ub, (lb, d, ub)


def test_criticality_partitions_sensors():
    sys = examples.modal_example()
    rep = resilience.sensor_criticality(sys)
    labels = rep["labels"]
    assert set(labels) == set(range(sys.p))
    assert all(v in ("bottleneck", "critical", "redundant") for v in labels.values())
    # every sensor in the returned witness support must participate somewhere
    for i in rep["witness_support"]:
        assert labels[i] in ("bottleneck", "critical")


def test_weighted_witness_prefers_cheap_sensors():
    sys = examples.modal_example()
    w = np.ones(sys.p)
    flat = resilience.min_weight_witness(sys, w)
    assert flat["cardinality"] == 5
    w2 = np.ones(sys.p)
    w2[[0, 2, 3, 4, 6]] = 10.0            # make the min-cardinality set expensive
    cheap = resilience.min_weight_witness(sys, w2)
    assert cheap["weight"] <= flat["weight"] * 10


# --------------------------------------------------------------------------- #
# P0 / P2 / P3 -- the online problems
# --------------------------------------------------------------------------- #

def test_correctable_attack_end_to_end():
    sys = examples.modal_example()
    r = resilience.sparse_observability_index(sys)
    x = np.array([1., -2., 0.5, 3.])
    E = attacks.random_attack(sys, [1, 5], rng=np.random.default_rng(0))
    Y = sys.measure(x, E)

    detected, _ = detection.detect_exact(sys, Y)
    assert detected

    a = identification.identify_by_subset(sys, Y, resilience=r)
    b = identification.identify_by_syndrome(sys, Y, resilience=r)
    c, _ = identification.identify_by_consistency_graph(sys, Y, resilience=r)
    assert a.support == b.support == c.support == (1, 5)
    assert a.ties == 1 and a.trustworthy

    rec = reconstruction.l0_decode(sys, Y, resilience=r)
    assert np.allclose(rec.x, x, atol=1e-8) and rec.trustworthy


def test_compromised_but_truthful_sensor_is_invisible():
    """P3 is strictly easier than P2."""
    sys = examples.modal_example()
    x = np.array([1., -2., 0.5, 3.])
    E = np.zeros((sys.p, sys.T))
    E[1] = [40., -15, 7, 22]              # sensor 1 lies
    E[5] = 0.0                            # sensor 5 compromised but honest
    Y = sys.measure(x, E)
    ident = identification.identify_by_subset(sys, Y)
    assert ident.support == (1,)          # sensor 5 is unknowable
    rec = reconstruction.reconstruct_on_support(sys, Y, ident.support)
    assert np.allclose(rec.x, x, atol=1e-8)


def test_ambiguous_attack_defeats_every_decoder_silently():
    sys = examples.modal_example()
    r = resilience.sparse_observability_index(sys)
    atk = attacks.ambiguous_attack(sys, r)
    Y = sys.measure(atk["x_true"], atk["E"])
    Y_alt = sys.measure(atk["x_alt"], atk["E_alt"])

    assert np.allclose(Y, Y_alt, atol=1e-12)          # indistinguishable data
    assert atk["q"] == 3 and len(atk["L_b"]) == 2

    detected, _ = detection.detect_exact(sys, Y)
    assert detected                                    # q = 3 < d = 5

    ident = identification.identify_by_subset(sys, Y, resilience=r)
    assert set(ident.support) == set(atk["L_b"])       # WRONG set
    assert ident.ties == 1                             # and unique: no warning
    rec = reconstruction.l0_decode(sys, Y, resilience=r)
    assert np.linalg.norm(rec.x - atk["x_true"]) > 0.5  # confidently wrong


def test_stealthy_attack_is_undetectable():
    sys = examples.modal_example()
    x = np.array([1., -2., 0.5, 3.])
    E, z, r = attacks.stealthy_attack(sys)
    Y = sys.measure(x, E)
    detected, resid = detection.detect_exact(sys, Y)
    assert not detected and resid < 1e-10
    x_hat = sys.least_squares(Y)
    assert np.allclose(x_hat, x + z, atol=1e-8)        # displaced by exactly z


def test_syndrome_projects_out_the_state():
    sys = examples.modal_example()
    P = sys.parity_matrix()
    assert np.allclose(P @ sys.Phi, 0, atol=1e-8)
    x = np.array([0.3, 1.1, -2.0, 0.7])
    E = attacks.random_attack(sys, [2], rng=np.random.default_rng(3))
    Y = sys.measure(x, E)
    assert np.allclose(P @ Y.reshape(-1), P @ E.reshape(-1), atol=1e-8)


def test_l1_decoder_if_scipy_present():
    try:
        import scipy  # noqa: F401
    except ModuleNotFoundError as exc:
        if exc.name != "scipy":
            raise
        raise SkipTest("optional SciPy dependency unavailable") from exc
    sys = examples.modal_example()
    x = np.array([1., -2., 0.5, 3.])
    E = attacks.random_attack(sys, [1], scale=30.0, rng=np.random.default_rng(1))
    Y = sys.measure(x, E)
    rec = reconstruction.l1_decode(sys, Y)
    assert np.allclose(rec.x, x, atol=1e-6)


# --------------------------------------------------------------------------- #
# detection layer
# --------------------------------------------------------------------------- #

def test_redundancy_audit_classes():
    audit = detection.redundancy_audit(examples.modal_example())
    assert all(v["class"] == "monitorable" for v in audit.values())
    # a two-sensor plant where one sensor is critical
    sys = secest.LinearSystem(np.diag([1.5, 0.5]), np.array([[1., 0.], [0., 1.]]))
    audit2 = detection.redundancy_audit(sys)
    assert all(v["class"] != "monitorable" for v in audit2.values())


def test_cusum_beats_chi2_on_a_small_persistent_bias():
    """Stateful vs stateless, the Urbina et al. (CCS 2016) comparison.

    A bias of 1.5 sigma is invisible to a memoryless test at any threshold that
    keeps the false-alarm rate near zero, but a stateful test accumulates it.
    Both detectors are calibrated to (near) zero alarms on the clean prefix, so
    the comparison is fair.
    """
    rng = np.random.default_rng(0)
    steps, sigma, bias, start = 400, 1.0, 1.5, 200
    innov = sigma * rng.standard_normal(steps)
    innov[start:] += bias

    chi2 = detection.Chi2Detector(threshold=(4 * sigma) ** 2)
    chi2.run(innov.reshape(-1, 1))
    # drift must exceed E|r| = sigma*sqrt(2/pi) ~ 0.8 sigma under H0, or the
    # statistic climbs with no attack at all
    cusum = detection.CusumDetector(drift=1.1 * sigma, threshold=5 * sigma)
    cusum.run(np.abs(innov))

    clean = slice(0, start)
    assert sum(chi2.alarms[clean]) == 0 and sum(cusum.alarms[clean]) == 0
    assert sum(cusum.alarms[start:]) > 3 * max(1, sum(chi2.alarms[start:]))


def test_kalman_filter_runs():
    sys = examples.modal_example()
    kf = detection.KalmanFilter(sys.A, sys.C, 1e-4 * np.eye(sys.n), np.eye(sys.p))
    x = np.array([0.1, 0.2, -0.1, 0.05])
    for t in range(5):
        y = sys.C @ np.linalg.matrix_power(sys.A, t) @ x
        r, S = kf.step(y)
        assert r.shape == (sys.p,) and S.shape == (sys.p, sys.p)


# --------------------------------------------------------------------------- #
# invariants
# --------------------------------------------------------------------------- #

def test_d_is_similarity_invariant():
    rng = np.random.default_rng(11)
    sys = examples.modal_example()
    d0 = resilience.sparse_observability_index(sys).d
    Tm = rng.normal(size=(sys.n, sys.n))
    while abs(np.linalg.det(Tm)) < 1e-2:
        Tm = rng.normal(size=(sys.n, sys.n))
    sys2 = secest.LinearSystem(Tm @ sys.A @ np.linalg.inv(Tm), sys.C @ np.linalg.inv(Tm))
    assert resilience.sparse_observability_index(sys2).d == d0


def test_removal_definition_of_d():
    """d = min |S| such that deleting S destroys observability."""
    sys = examples.modal_example()
    d = resilience.sparse_observability_index(sys).d
    for k in range(d):
        for S in combinations(range(sys.p), k):
            assert sys.without(S).is_observable(), (k, S)
    assert not sys.without(resilience.sparse_observability_index(sys).support).is_observable()


def test_sparse_observability_definition():
    """(A, C) stays observable after deleting any d - 1 sensors."""
    sys = examples.modal_example()
    d = resilience.sparse_observability_index(sys).d
    for S in combinations(range(sys.p), d - 1):
        assert sys.without(S).is_observable()


def _run_all():
    fns = [v for k, v in sorted(globals().items())
           if k.startswith("test_") and callable(v)]
    failed = 0
    skipped = 0
    for f in fns:
        try:
            f()
            print(f"  PASS  {f.__name__}")
        except SkipTest as exc:
            skipped += 1
            print(f"  SKIP  {f.__name__}: {exc}")
        except Exception as exc:
            failed += 1
            print(f"  FAIL  {f.__name__}: {type(exc).__name__}: {exc}")
    print(f"\n{len(fns) - failed - skipped} passed, {skipped} skipped, {failed} failed")
    return failed


if __name__ == "__main__":
    raise SystemExit(_run_all())
