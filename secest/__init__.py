"""
``secest`` -- Secure Estimation toolbox for linear cyber-physical systems.

Worst-case analysis and estimation for linear systems whose sensors may be
corrupted by an adversary, in the framework of

    H. Fawzi, P. Tabuada, S. Diggavi, *Secure estimation and control for
    cyber-physical systems under adversarial attacks*, IEEE TAC 59(6), 2014.

Four distinct problems, deliberately kept apart
-----------------------------------------------

=========  ==========================  ==========  ==================  =========================
problem    question                    when        needs               module
=========  ==========================  ==========  ==================  =========================
P1         how many attacks survivable? **offline** --                 :mod:`secest.resilience`
P0         is any attack present?      online      ``q < d``           :mod:`secest.detection`
P3         what is the state?          online      ``q < d/2``         :mod:`secest.reconstruction`
P2         which sensors are lying?    online      ``q < d/2``         :mod:`secest.identification`
=========  ==========================  ==========  ==================  =========================

P1 depends only on ``(A, C)`` and never on a measurement.  It is a
*precondition*: it certifies whether P0/P2/P3 are solvable in the worst case, and
it never answers them.  P3 is strictly easier than P2 -- a compromised sensor
that reports the truth is information-theoretically invisible, so identification
can only ever recover the *effective* support.

Quick start
-----------
>>> import secest
>>> sys = secest.examples.modal_example()
>>> r = secest.sparse_observability_index(sys)
>>> r.d, r.q_max, r.support
(5, 2, (0, 2, 3, 4, 6))
>>> import numpy as np
>>> x = np.array([1., -2., 0.5, 3.])
>>> E = secest.attacks.random_attack(sys, [1, 5], rng=np.random.default_rng(0))
>>> Y = sys.measure(x, E)
>>> secest.identify_by_subset(sys, Y).support
(1, 5)
>>> np.allclose(secest.l0_decode(sys, Y).x, x)
True

Scope
-----
See :data:`LIMITATIONS`.  In brief: linear, time-invariant, discrete-time,
sensor attacks only, attack support fixed over the window, noise-free except in
:mod:`secest.detection`, single centralised estimator, integrity only.
"""

from __future__ import annotations

__version__ = "0.1.0"
__author__ = "built with Claude"

from . import attacks, common, detection, examples, identification, reconstruction, resilience
from .common import (DEFAULT_TOL, LinearSystem, block_support, intersect_kernel,
                     null_space, orthonormal_rowspace, sensor_blocks)
from .detection import (Chi2Detector, CusumDetector, EwmaDetector, KalmanFilter,
                        detect_exact, redundancy_audit)
from .identification import (Identification, identify_by_consistency_graph,
                             identify_by_subset, identify_by_syndrome)
from .reconstruction import (Reconstruction, l0_decode, l1_decode,
                             reconstruct_on_support)
from .resilience import (Resilience, generic_index, is_derogatory,
                         lower_bound_disjoint_groups, min_weight_witness,
                         mode_sensor_graph, q_max_from_d, sensor_criticality,
                         sparse_observability_index, upper_bound_greedy)

LIMITATIONS = """\
What this toolbox assumes, and therefore what it cannot tell you:

* **Linear, time-invariant, discrete-time.**  d is defined through a linear
  kernel and has no direct nonlinear analogue.  For nonlinear plants see Chong
  et al., "A secure state estimation algorithm for nonlinear systems under
  sensor attacks" (arXiv:2008.12697).
* **Sensor attacks only.**  Actuator attacks need the Rosenbrock pencil and
  invariant zeros; see Fawzi et al. Propositions 7-8 and the actuator security
  index of Milosevic et al. (IEEE TAC 2020).
* **Fixed attack support** over the estimation window.  A support that moves
  faster than the window invalidates every threshold here.
* **Noise-free** everywhere except secest.detection.  d is a property of exact
  geometry; it is discontinuous in (A, C), so always read it with the margin.
* **Single centralised estimator.**  Nothing distributed; for networked sensors
  see Mitra & Sundaram's Byzantine-resilient observers.
* **Integrity, not confidentiality or availability.**  No privacy model.
* **Feasibility of attack, not consequence.**  d says how hard an attack is, not
  how bad it would be.  Risk = impact x likelihood needs an impact model; see
  Chong, Sandberg & Teixeira, ECC 2019.
* **Exponential worst case.**  Computing d is NP-hard in general (spark); the
  modal reduction is polynomial only when A is not derogatory.
"""

__all__ = [
    "__version__",
    "LIMITATIONS",
    # modules
    "common", "resilience", "identification", "reconstruction", "detection",
    "attacks", "examples",
    # core
    "LinearSystem", "DEFAULT_TOL", "sensor_blocks", "orthonormal_rowspace",
    "intersect_kernel", "block_support", "null_space",
    # P1
    "Resilience", "sparse_observability_index", "q_max_from_d", "generic_index",
    "mode_sensor_graph", "lower_bound_disjoint_groups", "upper_bound_greedy",
    "sensor_criticality", "min_weight_witness", "is_derogatory",
    # P2
    "Identification", "identify_by_subset", "identify_by_syndrome",
    "identify_by_consistency_graph",
    # P3
    "Reconstruction", "reconstruct_on_support", "l0_decode", "l1_decode",
    # P0
    "detect_exact", "Chi2Detector", "CusumDetector", "EwmaDetector",
    "KalmanFilter", "redundancy_audit",
]


def analyse(system, verbose: bool = True) -> dict:
    """One-call offline report: index, graph view, bounds, criticality, audit.

    This is the function to run before designing anything else.

    >>> import secest
    >>> rep = secest.analyse(secest.examples.modal_example(), verbose=False)
    >>> rep['resilience'].d
    5
    """
    r = sparse_observability_index(system)
    graph = mode_sensor_graph(system)
    lb, groups = lower_bound_disjoint_groups(system)
    ub, removed = upper_bound_greedy(system)
    audit = redundancy_audit(system)
    report = {
        "resilience": r,
        "graph": graph,
        "lower_bound": lb,
        "lower_bound_groups": groups,
        "upper_bound": ub,
        "upper_bound_set": removed,
        "redundancy_audit": audit,
        "derogatory": is_derogatory(system.A),
        "generic": generic_index(system.p),
    }
    if verbose:
        print(r)
        print(f"  bounds           {lb} <= d <= {ub}"
              f"{'   (certified optimal)' if lb == r.d else ''}")
        print(f"  graph min degree {graph['d_graph']}"
              f"{'' if graph['exact'] else '  (upper bound only: A is derogatory)'}")
        print(f"  vulnerability ladder {graph['ladder']}")
        print(f"  generic answer would be d = {report['generic'][0]}")
        bad = [i for i, v in audit.items() if v["class"] != "monitorable"]
        print(f"  sensors not fully monitorable by residual tests: {bad}")
    return report
