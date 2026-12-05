# secest — Secure Estimation for dynamical systems

Worst-case analysis and state estimation for linear systems whose sensors may be corrupted by an
adversary. Implements the framework of Fawzi, Tabuada & Diggavi, *Secure estimation and control for
cyber-physical systems under adversarial attacks*, IEEE TAC 59(6), 2014, plus the sparse-observability,
security-index and residual-detection literature that grew around it.

In the noise-free four-state simulation, the decoder **recovered all four state values with two of eight sensor channels corrupted**. The test compares the recovered vector with the known initial state and checks that three identification methods locate the same two channels. [Recovery test](tests/test_secest.py) · [Sensor model](secest/examples.py)

The core uses NumPy. The optional ℓ1 decoder uses SciPy.

```python
import secest
secest.analyse(secest.examples.modal_example())
```

```
d = 5   (q_max = 2, method=modal)
  critical sensors [0, 2, 3, 4, 6]
  blind to         [1, 5, 7]
  critical mode    -0.5+0j
  margin           1.00e+00
  bounds           4 <= d <= 8
  graph min degree 5
  vulnerability ladder (5, 6, 6, 8)
  generic answer would be d = 8
  sensors not fully monitorable by residual tests: []
```

---

## The idea in one screen

Assume the attacker has already won the crypto: they own some sensor links and can write any value,
at any magnitude, every sample. The system may still be perfectly safe — or already lost — and which
one depends on the **plant**, not the protocol. A physical system supplies its own redundancy:
sensors all observe one state evolving under one known law, and that law constrains the attacker
both spatially (sensors must agree) and temporally (readings must satisfy `x⁺ = Ax`).

The line between a catchable attacker and an invisible one is a single integer.

```
O_i = [c_i; c_i A; …; c_i A^{n-1}]        supp(Φz) = { i : O_i z ≠ 0 }

        d = min_{z ≠ 0} |supp(Φz)|        q_max = ⌈d/2 − 1⌉ = (d−1)//2
```

**`d`** = the fewest sensors that can witness any nonzero state direction. Equivalently: the fewest
whose removal destroys observability; the sparse-observability index plus one; the security index;
the minimum distance of the real code `{Φz}`. It depends on `(A, C)` only — computed once, offline.

**`q`** = the attacker's budget.

```
q < d/2      correct    — recover x exactly whatever is injected
d/2 ≤ q < d  detect     — you know you are attacked, you cannot fix it
q ≥ d        blind      — perfectly undetectable
```

The three-sensor intuition: 1 sensor and you just believe it; 2 and you detect disagreement without
knowing who lied; 3 and the majority wins. That is `d = 1, 2, 3` at `q = 1`. Two consequences that
get missed: **falsifying is twice as cheap as jamming** (`⌈d/2⌉` versus `d` sensors), and **past
`q_max` the failure is silent** — the optimal decoder returns a unique, confident, wrong answer.

Full treatment: [`docs/guide.md`](docs/guide.md) (also as Word: [`docs/guide.docx`](docs/guide.docx), 41 pages).

---

## Four problems, kept apart

| | question | when | needs | module |
|---|---|---|---|---|
| **P1** resilience | how many attacks can this suite survive? | **offline**, from `(A,C)` | — | `secest.resilience` |
| **P0** detection | is *any* attack present? | online | `q < d` | `secest.detection` |
| **P3** reconstruction | what is the state? | online | `q < d/2` | `secest.reconstruction` |
| **P2** identification | which sensors are lying? | online | `q < d/2` | `secest.identification` |

P1 is a precondition, not an answer. P3 is strictly easier than P2 — a compromised sensor that
reports the truth is information-theoretically invisible, so identification recovers only the
*effective* support.

---

## Install

```bash
git clone <this repo> && cd secest
pip install -e .            # or just add the repo root to PYTHONPATH
python examples/demo.py
python -m pytest            # or: python tests/test_secest.py
```

Requires Python ≥ 3.10 and NumPy. SciPy only for `l1_decode`.

---

## Method map

### P1 — computing `d`

| function | foundation | assumes | cost |
|---|---|---|---|
| `sparse_observability_index(sys,'enumerate')` | Prop. 2 read literally | nothing | `Σ_{k≤d} C(p,k)` rank tests |
| `…,'search'` | kernels compose: `N_{S∪i} = N_S ∩ ker O_i` | nothing | pruned tree; returns the witness |
| `…,'modal'` *(default)* | the minimiser is always an eigenvector | reliable eigendecomposition + correct clustering | ≤ `n` eigenspace problems |
| `mode_sensor_graph` | `supp(Φv)=supp(Cv)` ⟹ `d` = min degree | **`A` not derogatory** (checked, flagged) | one eigensolve |
| `lower_bound_disjoint_groups` | `m` disjoint observable groups ⟹ `d ≥ m` | nothing | `m` observability tests |
| `upper_bound_greedy` | any witness bounds `d` above | nothing | `O(p²)` SVDs |
| `sensor_criticality` | in some / every minimum witness | nothing | `2p` index computations |
| `min_weight_witness` | cheapest, not smallest, attack | nothing | exhaustive; use MILP at scale |

The modal reduction is **exact for every `A`**: the joint kernel of any sensor set is `A`-invariant,
hence contains an eigenvector, and `supp(Φv) = supp(Cv)` for an eigenvector. So

```
d = min over eigenvalues λ  of  min{ |supp(Cv)| : 0 ≠ v ∈ ker(A − λI) }
```

Polynomial when every geometric multiplicity is 1. Hardness lives entirely in **derogatory**
eigenvalues. Repeated eigenvalues alone are *not* an obstruction — `examples.jordan_example()` is
defective and handled exactly, while `examples.derogatory_example()` is where naive per-eigenvector
evaluation fails (and fails unsafely, over-reporting `d`).

### P2 — identification

`identify_by_subset` (rank) · `identify_by_syndrome` (`PΦ=0` ⟹ `s=Py=Pe`, state projected out —
syndrome decoding, the form convex/MILP/SMT solvers want) · `identify_by_consistency_graph` (honest
sensors form a clique; pairwise consistency is necessary but not sufficient, so cliques are
re-verified jointly).

### P3 — reconstruction

`reconstruct_on_support` · `l0_decode` (optimal, Prop. 5, combinatorial) · `l1_decode` (convex,
Prop. 6 threshold `q₁ ≤ q_max`; `r=2` needs an SOCP solver and is deliberately not faked).

### P0 — detection

`detect_exact` · `Chi2Detector` (stateless) · `CusumDetector` / `EwmaDetector` (stateful — strictly
better on slow bias) · `KalmanFilter` · `redundancy_audit`, which classifies each sensor as
**monitorable**, **partial** (critical but temporally over-determined), or **invisible** — critical
with `rank(O_i) = T`, where *no residual test can check it*. Authenticate those; don't monitor them.

---

## Layout

```
secest/
├── README.md              this file
├── pyproject.toml
├── secest/                the package
│   ├── common.py          LinearSystem, orthonormal row spaces, kernel intersection, parity matrix
│   ├── resilience.py      P1: d, q_max, graph view, bounds, criticality, weighted witness
│   ├── identification.py  P2: subset / syndrome / consistency-graph
│   ├── reconstruction.py  P3: least squares, ℓ0, ℓ1
│   ├── detection.py       P0: exact test, χ², CUSUM, EWMA, Kalman, redundancy audit
│   ├── attacks.py         random, stealthy, ambiguous, ramp
│   └── examples.py        modal, jordan, derogatory, generic, unobservable
├── tests/test_secest.py   23 tests
├── examples/
│   ├── demo.py            the four problems on one plant
│   ├── demo.m             the same in MATLAB (base MATLAB, no toolboxes)
│   └── reference_solver.py  standalone d solver, kept as an independent cross-check
└── docs/
    ├── guide.md           the complete guide (21 sections)
    ├── guide.docx         the same, as Word (41 pages, linked TOC)
    ├── literature.md      annotated bibliography
    └── residual-detection.md  Kalman-residual architectures assessed
```

---

## Numerics

Never form `[c_i; c_iA; …]` explicitly — it is exponentially ill-conditioned and the computed `d`
comes out wrong. `secest` rescales `A → A/‖A‖₂` (row scaling, same row space) and replaces each `O_i`
by an orthonormal basis of its row space built by Arnoldi. All singular values then lie in `[0,1]`
and the thresholded quantities are principal angles between subspaces.

`d` is **discontinuous** in `(A,C)`: generic perturbation raises it to `p`. Always read
`Resilience.margin` alongside it. And note the dangerous failure direction — tight eigenvalue
clustering, naive eigenvector evaluation, and structural genericity all err toward reporting the
system *safer* than it is.

---

## Scope

`secest.LIMITATIONS` states it in the package: linear, time-invariant, discrete-time; sensor attacks
only; attack support fixed over the window; noise-free outside `detection`; single centralised
estimator; integrity only; feasibility of attack, not consequence. Nonlinear plants, actuator
attacks, distributed estimation, privacy and risk models are outside — see `docs/guide.md` §18 for
the map and entry points.

Two constructions here are flagged in the code and the guide as **not found in the literature** —
verify before citing: the disjoint-observable-groups lower bound, and the per-sensor
spatial/temporal redundancy classification in `redundancy_audit`.

---

## References

Fawzi, Tabuada & Diggavi (IEEE TAC 2014) · Shoukry & Tabuada (IEEE TAC 2016) · Mao, Mitra, Sundaram
& Tabuada (Automatica 2021) · Chong & Kuijper (MTNS 2016) · Chong, Wakaiki & Hespanha (ACC 2015) ·
Chong, Sandberg & Teixeira (ECC 2019) · Pasqualetti, Dörfler & Bullo (IEEE TAC 2013) · Mo & Sinopoli
(2010) · Teixeira et al. (Automatica 2015) · Urbina et al. (CCS 2016) · Bai, Gupta & Pasqualetti
(IEEE TAC 2017) · Hendrickx et al. (IEEE TAC 2014) · Zhang, Xia & Liu (IEEE TAC 2023) ·
Tillmann & Pfetsch (IEEE TIT 2014). Full annotated list in [`docs/literature.md`](docs/literature.md).

## License

MIT.
