# Sparse observability, the security index, and critical sensor sets — annotated bibliography

Mapping each idea we discussed to its name and source in the literature. Short version: **almost
all of it is published, and the umbrella term you want is "security index."** The quantity I called
*d* is known under at least four names — sparse observability index, security index, minimum
critical tuple, and (in coding language) minimum distance.

---

## 1. The base result and the quantity *d*

**Fawzi, Tabuada & Diggavi (2014)** — *Secure estimation and control for cyber-physical systems
under adversarial attacks*, IEEE TAC 59(6):1454–1467.
The paper you started from. Establishes correctability iff `|supp(Φz)| > 2q` for all `z ≠ 0`,
the `p > 2q` bound, and the ℓ0/ℓ1 decoders.

**Shoukry & Tabuada (2016)** — *Event-triggered state observers for sparse sensor noise/attacks*,
IEEE TAC 61(8).
Introduces the name **sparse observability**: the system is *s*-sparse observable if it stays
observable after deleting any *s* sensors. Correctability ⟺ 2*q*-sparse observability. In our
notation `s_max = d − 1`, so `q_max = ⌊s_max/2⌋ = ⌊(d−1)/2⌋`.

**Chong, Wakaiki & Hespanha (2015)** — *Observability of linear systems under adversarial attacks*,
ACC 2015. <https://web.ece.ucsb.edu/~hespanha/published/19_observability-adversarial-acc-submit-revised.pdf>
The continuous-time equivalent, called **observability under attacks**. Same `N > 2M` condition
plus observability of a derived family of LTI systems.

**Mishra, Shoukry, Karamchandani, Diggavi & Hespanha (2017)** — *Secure state estimation against
sensor attacks in the presence of noise*, IEEE TCNS. <https://arxiv.org/pdf/1510.02462>
The noisy case, where the "margin" question (how close is the system to losing a level) becomes
quantitative rather than combinatorial. See also Shoukry & Tabuada, ISIT 2015,
<https://arxiv.org/pdf/1504.05566>.

---

## 2. *d* as a vulnerability measure — the "security index"

This is the exact framing of the "most vulnerable sensors" question, and it predates the
CPS-observability literature by way of power systems.

**Sandberg, Teixeira & Johansson (2010)** — *On security indices for state estimators in power
networks*, 1st Workshop on Secure Control Systems, Stockholm.
Origin of the term. The **security index** of a component = the minimum number of measurements an
attacker must corrupt to run a stealthy attack involving that component. Per-component, not global.

**Chong & Kuijper (2016)** — *Vulnerability of linear systems against sensor attacks — a system's
security index*, MTNS 2016, pp. 373–376. <https://arxiv.org/abs/1602.06594>
**The closest match to our whole discussion.** Defines the security index of a discrete-time LTI
system under sensor attacks, derives it from error-control coding, and gives the detection and
correction thresholds explicitly. If you read one paper after Fawzi et al., read this.

**Chong, Sandberg & Hespanha (2019)** — *Linear system security — detection and correction of
adversarial sensor attacks in the noise-free case*, Automatica / arXiv 1711.05400.
<https://arxiv.org/pdf/1711.05400>
Full development of the detect-vs-correct gap.

**Pasqualetti, Dörfler & Bullo (2013)** — *Attack detection and identification in cyber-physical
systems*, IEEE TAC 58(11):2715–2729. <https://motion.me.ucsb.edu/pdf/2010y-pdb.pdf>
The canonical source for the **factor-of-two** point: an attack on *k* components is detectable
under one condition and *identifiable* only under a 2*k* condition. Undetectable attacks are
characterized through the system's zero dynamics — a different and complementary lens to the
kernel-intersection one.

**Recent survey (2025)** — *Quantifying security for networked control systems: a review*,
<https://arxiv.org/pdf/2510.18645>. Good entry point to the current state of the security-index
literature.

---

## 3. Minimum critical sensor set = *d* (removal version), and its complexity

**Zhang, Xia & Liu** — *Observability robustness under sensor failures: a computational
perspective*, arXiv 1812.07745, IEEE TAC 2023. <https://arxiv.org/abs/1812.07745>
Directly the question "what is the minimum number of sensors whose removal destroys
observability." Proves NP-hardness for both numerically specified and structured systems, and —
matching what we discussed — gives **polynomial-time algorithms for bounded maximum geometric
multiplicity** and for structured systems with bounded matching deficiency. Explicitly extends to
**non-negative per-sensor costs**, i.e. the weighted / cheapest-attack version.

**Sou, Sandberg & Johansson (2012)** — *Computing critical k-tuples in power networks*, IEEE Trans.
Power Systems 27(3):1511–1520.
Power-systems name for the same object: a **critical k-tuple** is a set of measurements whose loss
makes the network unobservable. Gives the **MILP formulation** of the sparsest critical tuple —
the mixed-integer route we discussed, already standard here.

**Hendrickx, Johansson, Jungers, Sandberg & Vu (2014)** — *Efficient computations of a security
index for false data attacks in power networks*, IEEE TAC. <https://arxiv.org/pdf/1204.6174>
NP-hardness in general, **but** an exact polynomial algorithm in the full-measurement case by
casting it as a **minimum cut with costly nodes**, reducible to standard min-cut on a modified
graph. This is the rigorous version of the "drop to graph structure at scale" suggestion. See also
Sou, Sandberg & Johansson, *Electric power network security analysis via minimum cut relaxation*,
CDC 2011.

---

## 4. Where the hardness actually lives (the modal/eigenvalue point)

**Mao, Mitra, Sundaram & Tabuada (2021)** — *On the computational complexity of the secure
state-reconstruction problem*, Automatica. <https://arxiv.org/abs/2101.01827>
The precise version of the argument I sketched. Introduces **eigenvalue observability**; shows the
state is reconstructible **in polynomial time** when every eigenvalue is observed by at least
2*s*+1 sensors, and that computing sparse observability is NP-hard specifically for **derogatory**
A (some eigenvalue with geometric multiplicity > 1).

Note the correction this forces on what I said earlier: the obstruction is *geometric*
multiplicity, not repeated eigenvalues as such. My Jordan-block demo (algebraic multiplicity 2,
geometric multiplicity 1) is **not** derogatory, so the modal approach still handles it. Only
genuinely repeated eigen*directions* create the min-support-over-a-subspace subproblem.

**Tillmann & Pfetsch (2014)** — *The computational complexity of the RIP, the nullspace property,
and related concepts in compressed sensing*, IEEE Trans. Inf. Theory 60(2):1248–1259.
The underlying hardness: computing spark. `d = min_{z≠0} ‖Φz‖₀` is the spark of a matrix whose
kernel is range(Φ), so this transfers directly.

---

## 5. Search strategy — SMT instead of hand-rolled branch and bound

**Shoukry, Nuzzo, Puggelli, Sangiovanni-Vincentelli, Seshia & Tabuada (2017)** — *Secure state
estimation for cyber-physical systems under sensor attacks: a satisfiability modulo theory
approach*, IEEE TAC. <https://people.eecs.berkeley.edu/~sseshia/pubdir/tac16-sec.pdf>
Imhotep-SMT. Worth knowing that the null-space pruning we built is essentially hand-rolled
**conflict-driven clause learning**: when a sensor set is infeasible, the SMT solver extracts an
UNSAT core (a minimal conflicting subset) and blocks every superset at once — a strictly stronger
version of "prune the subtree when the kernel collapses." If you intend to scale, use an SMT or
MILP solver rather than growing the tree search.

**Shoukry et al. (2015)** — SMT for differentially flat systems under sensor attacks,
<https://arxiv.org/abs/1509.03262>. Extension beyond LTI.

---

## 6. Structural / graph-theoretic version

**Gracy, Milošević & Sandberg (2021)** — *Security index based on perfectly undetectable attacks:
graph-theoretic conditions*, Automatica 134:109925.
Lower and upper bounds on the index valid for *all* nonzero edge weights, expressed via **uniquely
restricted matchings** on bipartite graphs. The rigorous form of the "structural view is generic"
caveat.

**Milošević, Teixeira, Johansson & Sandberg (2020)** — *Actuator security indices based on perfect
undetectability: computation, robustness, and sensor placement*, IEEE TAC 65(9):3816–3831.
Covers three of our points at once: computation (and NP-hardness), **robustness** of the index to
parameter perturbation, and **sensor placement as a defense** to raise it.

**Actuator security index for structured systems** — <https://arxiv.org/abs/2003.05752>.

---

## 7. Defense: sensor placement and hardening

**Optimal resilient sensor placement problem for secure state estimation**, Automatica 160 (2023).
<https://www.sciencedirect.com/science/article/abs/pii/S0005109823006210>
Placement to guarantee a target sparse-observability level. Shown **coNP-hard** in general, with
polynomial-time results when the agent network satisfies structural conditions. Confirms that the
"add a sensor that sees every minimum witness" rule is the easy local step of a hard global problem.

**Milošević et al. (2020)**, above — sensor placement section, from the security-index side.

**Zhang, Xia & Liu**, above — the weighted-cost extension is the natural home for "hardening
budget" formulations.

---

## What I did *not* find stated in this literature

Two of the things I suggested appear to be folklore transfers rather than published results in the
CPS security-index line — treat them as your own contributions to check, not as citations:

1. **The disjoint-observable-groups lower bound.** If the sensors can be partitioned into *m*
   disjoint groups each individually observable, then `d ≥ m`. This is the transferable half of the
   information-set idea behind Brouwer–Zimmermann minimum-distance computation in coding theory
   (Brouwer–Zimmermann itself does *not* transfer to the reals — it enumerates codewords over a
   finite field). It gives a certificate of optimality that lets branch and bound terminate early.
   I could not find it stated for sparse observability.

2. **The three-way sensor classification** (in *some* minimum witness / in *every* minimum witness /
   in none), computed by two one-line variations on the same search. The "in some" half is the
   classical power-systems notion of a **critical measurement**, so that part is old. The "in every
   minimum witness" notion — the sensors whose hardening provably raises the index — is close to,
   but not identical with, the robustness analysis in Milošević et al. (2020). Worth a literature
   check before claiming novelty.

---

## Suggested reading order

1. Chong & Kuijper 2016 (4 pages, ties your question to coding theory directly)
2. Mao, Mitra, Sundaram & Tabuada 2021 (what is and is not tractable, and why)
3. Zhang, Xia & Liu (the removal/critical-set question in full, with algorithms and costs)
4. Hendrickx et al. 2014 (the min-cut escape hatch)
5. Shoukry et al. 2017 (how to actually compute at scale)
