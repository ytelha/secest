"""
secest walkthrough -- the four problems on one plant.

    python secest_demo.py

Mirrors ``secure_estimation_demo.m`` so the two can be compared line by line.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np

import secest
from secest import attacks, detection, examples, identification, reconstruction, resilience

np.set_printoptions(precision=4, suppress=True)
BAR = "=" * 72


def main() -> None:
    sys = examples.modal_example()
    print(BAR)
    print(f" PLANT   {sys}")
    print(BAR)

    # ---------------------------------------------------------------- P1 --
    print("\n" + BAR)
    print(" PROBLEM 1  resilience -- offline, depends on (A, C) only")
    print(BAR)
    for method in ("enumerate", "search", "modal"):
        r = resilience.sparse_observability_index(sys, method)
        print(f"  {method:10s} d={r.d}  q_max={r.q_max}  "
              f"critical={list(r.support)}  work={r.work}")
    r = resilience.sparse_observability_index(sys)

    g = resilience.mode_sensor_graph(sys)
    print(f"\n  mode-sensor graph: degrees {g['degrees']}, min degree {g['d_graph']}"
          f"{'' if g['exact'] else '  (upper bound: derogatory A)'}")
    print(f"  vulnerability ladder {g['ladder']} -- what breaks first, second, third")
    lb, _ = resilience.lower_bound_disjoint_groups(sys)
    ub, _ = resilience.upper_bound_greedy(sys)
    print(f"  certified bounds {lb} <= d <= {ub}")

    crit = resilience.sensor_criticality(sys)
    for cls in ("bottleneck", "critical", "redundant"):
        members = [i for i, v in crit["labels"].items() if v == cls]
        print(f"  {cls:11s} {members}")

    audit = detection.redundancy_audit(sys)
    print("  residual-monitorability: "
          f"{ {i: v['class'] for i, v in audit.items()} }")
    print("\n  Nothing above used a measurement.")

    # ------------------------------------------------- A: q = 2 <= q_max --
    print("\n" + BAR)
    print(f" SCENARIO A   q = 2 <= q_max = {r.q_max}   everything works")
    print(BAR)
    x = np.array([1.0, -2.0, 0.5, 3.0])
    E = attacks.random_attack(sys, [1, 5], rng=np.random.default_rng(0))
    Y = sys.measure(x, E)

    det, resid = detection.detect_exact(sys, Y)
    print(f"  P0 detection            {'DETECTED' if det else 'clean'}  (residual {resid:.2e})")
    a = identification.identify_by_subset(sys, Y, resilience=r)
    b = identification.identify_by_syndrome(sys, Y, resilience=r)
    c, _ = identification.identify_by_consistency_graph(sys, Y, resilience=r)
    print(f"  P2 rank-based           {list(a.support)}  ties={a.ties}")
    print(f"  P2 syndrome (nullspace) {list(b.support)}")
    print(f"  P2 consistency clique   {list(c.support)}")
    rec = reconstruction.l0_decode(sys, Y, resilience=r)
    print(f"  P3 l0 decoder           error {np.linalg.norm(rec.x - x):.2e}")
    try:
        rec1 = reconstruction.l1_decode(sys, Y)
        print(f"  P3 l1 decoder (convex)  error {np.linalg.norm(rec1.x - x):.2e}")
    except ImportError:
        print("  P3 l1 decoder           (SciPy not installed)")

    # ------------------------------------------- B: compromised != lying --
    print("\n" + BAR)
    print(" SCENARIO B   P3 is easier than P2")
    print(BAR)
    E2 = np.zeros((sys.p, sys.T))
    E2[1] = [40.0, -15, 7, 22]           # sensor 1 lies
    E2[5] = 0.0                          # sensor 5 compromised, reports honestly
    Y2 = sys.measure(x, E2)
    i2 = identification.identify_by_subset(sys, Y2)
    r2 = reconstruction.reconstruct_on_support(sys, Y2, i2.support)
    print(f"  compromised [1, 5], effective [1] -> identified {list(i2.support)}")
    print(f"  sensor 5 is unknowable to every algorithm; state error {np.linalg.norm(r2.x - x):.2e}")

    # ---------------------------------------------- C: q = ceil(d/2) = 3 --
    print("\n" + BAR)
    print(f" SCENARIO C   q = ceil(d/2) = {-(-r.d // 2)} > q_max   silent failure")
    print(BAR)
    atk = attacks.ambiguous_attack(sys, r)
    Y3 = sys.measure(atk["x_true"], atk["E"])
    Y3alt = sys.measure(atk["x_alt"], atk["E_alt"])
    print(f"  critical support {list(r.support)} split into "
          f"L_a={list(atk['L_a'])} (attacked) and L_b={list(atk['L_b'])} (phantom)")
    print(f"  the two stories give identical data: ||Ya - Yb|| = {np.linalg.norm(Y3-Y3alt):.2e}")
    det3, _ = detection.detect_exact(sys, Y3)
    print(f"  P0 detection            {'DETECTED' if det3 else 'clean'}   (q < d, so still works)")
    i3 = identification.identify_by_subset(sys, Y3, resilience=r)
    rec3 = reconstruction.l0_decode(sys, Y3, resilience=r)
    print(f"  P2 returns {list(i3.support)}, truth was {list(atk['L_a'])}   <-- WRONG")
    print(f"  P2 ties = {i3.ties}  <-- unique. No tie, no warning.")
    print(f"  P3 error {np.linalg.norm(rec3.x - atk['x_true']):.3f} (truth was 0)   <-- WRONG")
    print(f"  trustworthy flag: {rec3.trustworthy}   <-- and even this is misleading: it checks")
    print("     the RECOVERED cardinality (2 <= q_max), not the true one (3). No online quantity")
    print("     reveals that the budget was exceeded. Only the offline d analysis can.")

    # ---------------------------------------------------------- D: q = d --
    print("\n" + BAR)
    print(f" SCENARIO D   q = d = {r.d}   perfectly undetectable")
    print(BAR)
    E4, z, _ = attacks.stealthy_attack(sys, r)
    Y4 = sys.measure(x, E4)
    det4, resid4 = detection.detect_exact(sys, Y4)
    print(f"  residual over all sensors {resid4:.2e} -> "
          f"{'DETECTED' if det4 else 'NOT DETECTED'}")
    print(f"  estimator bias ||x_hat - x|| = {np.linalg.norm(sys.least_squares(Y4) - x):.3f} "
          "along the critical mode")
    print("  no detector of any kind has power here -- the data is legitimate.")

    # ------------------------------------------------ statistical layer ---
    print("\n" + BAR)
    print(" STATISTICAL DETECTION   stateful beats stateless on slow bias")
    print(BAR)
    rng = np.random.default_rng(0)
    steps, sigma, bias, start = 400, 1.0, 1.5, 200
    innov = sigma * rng.standard_normal(steps)
    innov[start:] += bias
    chi2 = detection.Chi2Detector(threshold=(4 * sigma) ** 2)
    chi2.run(innov.reshape(-1, 1))
    cusum = detection.CusumDetector(drift=1.1 * sigma, threshold=5 * sigma)
    cusum.run(np.abs(innov))
    print(f"  bias = {bias} sigma from step {start}; both calibrated to 0 false alarms")
    print(f"  chi2  alarms after attack: {sum(chi2.alarms[start:]):3d}")
    print(f"  CUSUM alarms after attack: {sum(cusum.alarms[start:]):3d}")
    print("  ...and neither would see the Scenario D attack at all.")

    print("\n" + BAR)
    print(" SUMMARY")
    print(BAR)
    print(f"  d = {r.d}, q_max = {r.q_max}, critical mode {r.eigenvalue:.3g}, "
          f"critical sensors {list(r.support)}")
    for q in range(0, sys.p):
        print(f"    q = {q}: {r.regime(q)}")


if __name__ == "__main__":
    main()
