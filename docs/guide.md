# Security of Dynamical Systems — a complete guide to `d` and `q`

*How much sensor corruption can a linear system survive, how do you compute that number, and what
can you still do once an attacker is inside?*

---

## 0. Introduction

### 0.1 Why dynamical systems need their own security theory

Classical information security asks whether an adversary can *read* or *write* a channel. That
question is necessary and not sufficient here. Assume the attacker has already won it: they own some
of your sensor links and can put any number they like on the wire, at any magnitude, at every
sample. Cryptography has nothing further to say. The system might still be perfectly safe — or
already lost — and which of the two it is depends on the *plant*, not on the protocol.

The reason is that a physical system supplies its own redundancy. Sensors are not independent
information sources; they all observe one state evolving under one known law. That law is a
constraint the attacker must respect, and it comes from two directions at once:

- **Spatially** — several sensors watch the same physical quantity, so their readings must agree.
- **Temporally** — a sensor's readings across time must be consistent with the dynamics `x⁺ = Ax`.
  A single sensor observed over `n` samples yields `n` equations in `n` unknowns.

An attacker who ignores either constraint is caught immediately. An attacker who respects both is
invisible *no matter what detector you deploy*. Everything in this document is about locating the
line between those two, and the line turns out to be a single integer.

This also explains why the usual statistical machinery is not enough on its own. A chi-square test on
Kalman innovations catches noise-model violations, faults and clumsy injection. It has provably zero
power against an adversary who feeds you measurements consistent with some legitimate trajectory,
because there is no statistical difference to find — the data is *legitimate*, just not yours. The
threat model here is worst-case and unbounded: arbitrary magnitude, full model knowledge, arbitrary
values on the compromised channels. The only thing the attacker cannot do is compromise too many
sensors at once. "Too many" is what we are computing.

### 0.2 The setting

A plant with `n` states and `p` sensors, over a window of `T` samples:

```
x(t+1) = A x(t)                 the physics, known
y(t)   = C x(t) + e(t)          measurements, corrupted by e
```

`e(t)` is the attack. Its magnitude is unbounded — that is the point — but its **support** is
sparse: at most `q` of the `p` sensors are compromised, and the same ones throughout the window.
Write `q` for that budget.

Stack each sensor's own view of the state over time, and collect the results:

```
O_i = [c_i ; c_i A ; … ; c_i A^{T-1}]        one block per sensor
Φz  = (O_1 z, …, O_p z)
supp(Φz) = { i : O_i z ≠ 0 }                 the sensors that can "see" direction z
```

`supp(Φz)` is the set of sensors that would notice if the state moved by `z`. By Cayley–Hamilton
nothing is gained past `T = n`, so that is the window used throughout.

### 0.3 What is `d`?

> **`d` is the smallest number of sensors that can witness any nonzero state direction.**
>
> ```
> d = min over all z ≠ 0 of  |supp(Φz)|
> ```

Equivalently, and these are all the same integer:

- the fewest sensors whose **removal** destroys observability;
- the number of sensors you may delete and stay observable, plus one (`s_max = d − 1`, the
  *sparse-observability index*);
- the **security index** — the cheapest perfectly undetectable attack, in sensors;
- the minimum distance of the real code `{Φz}` with sensors as symbols.

`d` is a property of `(A, C)` alone. It is computed once, offline, from the model. It never depends
on a measurement, and no run-time observation will change it.

The set achieving the minimum — `supp(Φz*)` — is the **critical sensor set**, and `z*` is the
direction they alone protect. That is the concrete thing an attacker goes after.

### 0.4 What is `q`?

`q` is the attacker's budget: how many sensors they have compromised. The whole theory is a
comparison between `q` and `d`:

```
q < d/2      you can correct       — recover x exactly, no matter what values are injected
d/2 ≤ q < d  you can only detect   — you know you are under attack, you cannot fix it
q ≥ d        you are blind         — the attack is perfectly undetectable
```

So the largest correctable budget is

```
q_max = ⌈d/2 − 1⌉ = (d − 1) // 2
```

Half the sensor redundancy buys detection; the other half buys correction.

### 0.5 The intuition, in three sensors

Forget the dynamics for a moment. One quantity, measured by identical sensors:

| sensors | one liar | what you can do |
|---|---|---|
| 1 | — | nothing. You believe it. |
| 2 | they disagree | **detect**: something is wrong. You cannot tell which one. |
| 3 | one is outvoted | **correct**: majority wins, and you know who lied. |

That is `d = 1, 2, 3` and `q = 1`: detect needs `q < d`, correct needs `q < d/2`. The factor of two
is the majority-vote margin, and it is not an artefact — it is forced. To confuse you, an attacker
must make two different states equally plausible, which means splitting the critical set in half and
feeding each half a different story. That needs `⌈d/2⌉` sensors.

Everything in this guide generalises that table to dynamical systems, where "voting" is replaced by
*consistency with the dynamics*, sensors measure different combinations of states, and the count `d`
is no longer obvious — it is a hard combinatorial quantity that this document shows how to compute.

Two consequences of the same argument are worth stating up front because they are frequently missed:

- **Corrupting is twice as cheap as jamming.** Deleting sensors needs `d` of them; *falsifying* needs
  only `⌈d/2⌉`. An adversary who can write is far more dangerous than one who can only cut.
- **Past `q_max`, failure is silent.** It is tempting to assume an over-budget attack shows up as an
  ambiguity or a tie between explanations. It does not. The optimal decoder returns a *unique,
  confident, wrong* answer, and nothing in the data says otherwise. The only defence is knowing `d`
  in advance.

### 0.6 Four problems, not one

These are constantly conflated. They share `d` and nothing else.

| | question | when | needs |
|---|---|---|---|
| **P1** resilience | how many attacks can this suite survive? | **offline**, from `(A,C)` | — |
| **P0** detection | is *any* attack present? | online | `q < d` |
| **P3** reconstruction | what is the state? | online | `q < d/2` |
| **P2** identification | which sensors are lying? | online | `q < d/2` |

P1 is a *precondition*, not an answer: it certifies whether the others are solvable, and never solves
them. P3 is strictly easier than P2 — a compromised sensor that reports the truth is
information-theoretically invisible, so identification can only ever recover the sensors that
actually *lied*.

### 0.7 How to read this document

- **§1–12** — Problem 1 in full: the theory, every method for computing `d`, and its complexity.
- **§13–14** — Problems 2 and 3: identification and reconstruction.
- **§15–16** — Problem 0 under noise: Kalman residual testing, what it can and cannot do, and the
  detect–isolate–exclude architecture.
- **§17** — a MATLAB walkthrough exercising all of it on one plant.
- **§18** — the wider literature, and the boundaries of everything above.
- **§19** — a systematic audit: the mathematical foundation, assumptions and limitations of every
  method in the document. Read this before trusting any number.
- **§20** — the `secest` Python toolbox that implements all of it.

If you only want a number, run `secest.analyse(system)` and read §19.1. If you are designing a sensor
suite, read §0, §6, §8 and §19. If you are evaluating a deployed detector, read §15.

---

Everything quoted from Fawzi, Tabuada & Diggavi, *Secure estimation and control for cyber-physical
systems under adversarial attacks*, IEEE TAC 59(6):1454–1467, 2014
([arXiv:1205.5073](https://arxiv.org/abs/1205.5073)), was checked against the arXiv text. Numerical
claims were verified with the accompanying toolbox.

---

## Contents

- [**Read this first — three problems, not one**](#read-this-first--three-problems-not-one)

*Problem 1 — resilience: computing `d` and `q`*

1. [Setting and notation](#1-setting-and-notation)
2. [The results in Fawzi et al., in order](#2-the-results-in-fawzi-et-al-in-order)
3. [Lemma 1 in detail](#3-lemma-1-in-detail)
4. [Six equivalent definitions of *d*](#4-six-equivalent-definitions-of-d)
5. [The catalogue of methods](#5-the-catalogue-of-methods)
6. [From *d* to *q*](#6-from-d-to-q)
7. [Decoder-specific thresholds](#7-decoder-specific-thresholds-the-q-you-can-actually-achieve)
8. [Design: changing *d* instead of measuring it](#8-design-changing-d-instead-of-measuring-it)
9. [Numerical practice](#9-numerical-practice)
10. [Worked examples](#10-worked-examples)
11. [Decision table](#11-decision-table)
12. [Pitfalls](#12-pitfalls)

*Problems 2 and 3 — identification and reconstruction*

13. [Problem 2: identifying the attacked sensors](#13-problem-2-identifying-the-attacked-sensors)
14. [Problem 3: reconstructing the state](#14-problem-3-reconstructing-the-state)

*Problem 0 — detection under noise, and what is actually deployed*

15. [Problem 0: detection, and an evaluation of residual-based statistical testing](#15-problem-0-detection-and-an-evaluation-of-residual-based-statistical-testing)
16. [The detect–isolate–exclude architecture](#16-the-detectisolateexclude-architecture)
17. [The MATLAB walkthrough](#17-the-matlab-walkthrough)

*Scope and the wider field*

18. [Map of the wider literature — and what this guide does not cover](#18-map-of-the-wider-literature--and-what-this-guide-does-not-cover)
19. [Mathematical foundations, assumptions and limitations — method by method](#19-mathematical-foundations-assumptions-and-limitations--method-by-method)
20. [The `secest` toolbox](#20-the-secest-toolbox)
21. [References](#21-references)

---

## Read this first — three problems, not one

Most confusion in this area comes from running three separate questions together. They share the
same combinatorics and the same number `d`, but they have different inputs, different outputs,
different failure modes, and different places in the engineering workflow.

| | **P1 — resilience** | **P2 — identification** | **P3 — reconstruction** |
|---|---|---|---|
| question | how many attacked sensors can this suite survive? | *which* sensors are lying? | what is `x`? |
| input | `(A, C)` only | `(A,C)` + a measurement window | `(A,C)` + a measurement window |
| output | `d`, `q_max`, critical sensor set | `K̂ ⊆ {1,…,p}` | `x̂ ∈ R^n` |
| when | **offline**, design time, once | **online**, every window | **online**, every window |
| changes with the data | **no** | yes | yes |
| feasible iff | — | `q < d/2` | `q < d/2` |
| complexity | NP-hard in general; polynomial for non-derogatory `A` (§5.3) | NP-hard in `q`; polynomial once the support is fixed | polynomial once the support is fixed |
| failure mode | loud — you cannot compute it | **silent** — a unique, confident, wrong `K̂` | **silent** — a unique, confident, wrong `x̂` |

There is a fourth, cheaper question that belongs on the same ladder:

| **P0 — detection** | is *any* attack present? | needs only `q < d`, and is a single residual test: is there any `x` explaining all `p` sensors? This is what is actually deployed — a Kalman residual test — and §15 evaluates it in detail. |
|---|---|---|

### How they relate

- **P1 is a precondition, not an answer.** It certifies whether P2 and P3 are solvable in the worst
  case. It never tells you which sensors are attacked or what the state is, and it is computed once,
  from the model, before any sensor has ever been read.
- **P3 is strictly easier than P2.** A compromised sensor that happens to report the truth is
  information-theoretically invisible: no algorithm can flag it, because its data is identical to an
  honest sensor's. So identification can only ever recover the **effective support** — the sensors
  that actually deviated — while reconstruction is completely unaffected by the distinction. Formally
  `K̂ ⊆ K_true`, with equality only when every compromised sensor actually lied.
- **Solving P2 solves P3**, by least squares on the complement; the converse is false.
- **The thresholds differ by a factor of two.** `q < d` gets you detection; `q < d/2` gets you
  identification and reconstruction; `q ≥ d` gets you nothing at all — the attack is perfectly
  undetectable (§6).
- **Beyond `q_max` the failure is silent, not ambiguous.** It is tempting to assume that an
  over-budget attack shows up as a tie between explanations. It does not. In the worked example of
  §17 the true story is 3-sparse and a *different* 2-sparse story explains the same data exactly; the
  `ℓ0` decoder returns the 2-sparse one as the unique minimiser, with no tie and no warning, and the
  state estimate is wrong by a full unit along the critical mode.

### Which methods go where

The three method families recur in all three problems, but they act on different unknowns.

| family | P1 — computing `d` | P2 — identification | P3 — reconstruction |
|---|---|---|---|
| **rank-based** | observability rank test per sensor subset (§5.1) | consistency test `rank([Φ_S ∣ y_S]) = rank(Φ_S)` per candidate support (§13.1) | least squares / pseudo-inverse on the healthy rows (§14.1) |
| **null-space-based** | intersect `ker(O_i)` down a search tree; returns the witness `z` (§5.2) | **syndrome decoding**: `P` with `PΦ = 0` gives `s = Py = Pe`, projecting the state out (§13.2) | recover `x` from `y − ê` once the attack is estimated (§14.2) |
| **graph-based** | mode–sensor bipartite graph, min degree; min-cut and matchings for structured systems (§5.6) | **consistency graph**: honest sensors form a clique, find the maximum one (§13.3) | distributed / decomposed observers over the sensor graph (§14.3) |

Sections 1–12 are entirely about **P1**. Sections 13–14 cover **P2** and **P3**. Section 15 runs all
of them on one system in MATLAB.

---

## 1. Setting and notation

The plant, with `p` sensors and `n` states:

```
x(t+1) = A x(t),        A ∈ R^{n×n}
y(t)   = C x(t) + e(t), C ∈ R^{p×n},  e(t) ∈ R^p
```

The attacker corrupts a set `K` of sensors, `|K| ≤ q`, fixed over time; `supp(e(t)) ⊆ K` for all
`t`. The magnitude of the corruption is **unbounded and arbitrary** — this is what separates the
problem from fault detection and from stochastic filtering, and why the answer is combinatorial
rather than statistical.

Per-sensor observability blocks, and the object everything reduces to:

```
O_i  = [c_i ; c_i A ; … ; c_i A^{n-1}]           n × n,  one block per sensor i
Φ z  = (O_1 z, …, O_p z)
supp(Φ z) = { i : O_i z ≠ 0 }                    the sensors that "see" the mode z

     d  =  min_{z ≠ 0} |supp(Φ z)|
```

Read *d* as: **the fewest sensors that can witness any nonzero state direction.** It is the single
number that controls everything below.

A known input `B u(t)` with `u` known changes nothing — subtract its contribution from `y`. Unknown
inputs are a different problem (see §5.11).

---

## 2. The results in Fawzi et al., in order

The paper builds a ladder. Knowing which rung you are on prevents most confusion.

**Definition 1.** *q errors are correctable after T steps by the decoder D* if for every
`x(0) ∈ R^n` and every sequence `e(0),…,e(T−1)` with `supp(e(t)) ⊆ K`, `|K| ≤ q`, the decoder
returns `D(y(0),…,y(T−1)) = x(0)`.

Note this is a property of a *decoder*. "q errors are correctable" without qualification means some
decoder achieves it.

**Proposition 1.** There is **no** decoder correcting q errors after T steps ⟺ there exist
`x_a ≠ x_b` and two q-sparse error sequences producing identical outputs. This is just injectivity
of the measurement map restated — useful conceptually, useless computationally.

**Proposition 2 (the master condition).** The following are equivalent:

> (i) There is a decoder that can correct q errors after T steps;
> (ii) For all `z ∈ R^n \ {0}`:  `|supp(Cz) ∪ supp(CAz) ∪ ⋯ ∪ supp(CA^{T−1}z)| > 2q`.

The union over `t` of `supp(CA^t z)` is exactly `supp(Φz)` when `T = n`. So Proposition 2 says

```
q errors correctable   ⟺   d > 2q
```

The proof of (i)⇒(ii) is the construction worth internalising: if some `z` has
`|supp(Φz)| ≤ 2q`, split that support into two disjoint halves `L_a`, `L_b`, each of size `≤ q`,
set `e_a(t) = (CA^t z)|_{L_a}` and `e_b(t) = −(CA^t z)|_{L_b}`. Then the state `0` with attack
`e_a` and the state `z` with attack `e_b` produce **identical** measurements. This is the source of
the factor of two, and it is also the explicit recipe for the cheapest attack (§6).

**The horizon is `T = n`.** By Cayley–Hamilton, `supp(CA^t z) ⊆ supp(Cz) ∪ ⋯ ∪ supp(CA^{n−1}z)`
for every `t ≥ n`, so the number of correctable errors stops growing at `T = n`. Never use `T > n`;
you gain nothing and lose conditioning.

**The hard ceiling.** Directly from Proposition 2, `d ≤ p` gives `q < p/2` always: *if more than
half the sensors are attacked, no decoder exists.*

**Proposition 3 (the generic answer).** For almost all pairs `(A,C) ∈ R^{n×n} × R^{p×n}` — all but
a set of Lebesgue measure zero — the number of correctable errors after `T = n` steps is maximal,
equal to `⌈p/2 − 1⌉`. Equivalently `d = p` generically. **If your `(A,C)` came from random or
unstructured data, the answer is `d = p` and you do not need to compute anything.** Interesting
cases are always structured: shared sensors, decoupled subsystems, symmetry, zero patterns.

**The paper's own algorithm.** Quoting the text directly: look for the smallest `|K|`,
`K ⊆ {1,…,p}`, for which

```
[ P_{K^c} C ; P_{K^c} C A ; … ; P_{K^c} C A^{T−1} ]
```

has a nontrivial kernel. *"If `s` is the cardinality of the smallest `K` for which this matrix has
nontrivial kernel, then by proposition 2 the maximum number of correctable errors is `⌈s/2 − 1⌉`.
This algorithm is however computationally expensive and requires computing the rank of `2^p`
matrices in the worst-case. A recent result [21] shows that it is very unlikely that there is a
more efficient way to perform the computation."*

Their `s` is exactly our `d`, and `⌈d/2 − 1⌉ = ⌊(d−1)/2⌋` for every integer `d`.

**Proposition 5.** The `ℓ0` decoder `D_0^T(y) = argmin_x |rowsupp(Y − Φx)|` is **optimal**: it
corrects q errors whenever any decoder does. So `d` is not an artefact of a particular estimator —
it is the information-theoretic limit.

**Proposition 6.** The convex `ℓ1/ℓr` decoder corrects q errors ⟺ for all `K` with `|K| = q` and
all `G = Φz`, `z ≠ 0`:  `Σ_{i∈K} ‖G_i‖_r < Σ_{i∉K} ‖G_i‖_r`. This is a null-space property; it
defines a *second, smaller* threshold (§7).

**Lemma 1 and Proposition 4** — §3 and §8.

---

## 3. Lemma 1 in detail

### 3.1 The statement

> **Lemma 1.** Let `A ∈ R^{n×n}` and `C ∈ R^{p×n}`. Assume `A` has `n` eigenvalues all with
> **distinct magnitudes** (in particular `A` is diagonalizable). Then the following are equivalent:
>
> (i) q errors are correctable for `(A,C)` after `n` steps;
> (ii) for every eigenvector `v` of `A`,  `|supp(Cv)| > 2q`.

In our notation, under that hypothesis:

```
d  =  min over eigenvectors v of A  of  |supp(C v)|
```

This is the single most useful computational statement in the paper and it is easy to miss, because
it appears as a stepping stone to Proposition 4 (a pole-placement result) rather than as a result
about computing `d`.

### 3.2 Why it is true

**(i) ⇒ (ii)** is immediate: put `x = v` in Proposition 2's condition. For an eigenvector,
`c_i A^k v = λ^k c_i v`, so `O_i v = 0 ⟺ c_i v = 0` and therefore

```
supp(Φ v) = supp(C v)
```

The union over time collapses to a single term. Eigenvectors are the directions on which the
observability matrix carries no extra information beyond `C` itself.

**(ii) ⇒ (i)** is the substantive half, and the paper's argument is a *dominance* argument.
Take any `x ≠ 0` and expand it in the eigenbasis, `x = Σ_{i=1}^s α_i v_i` with all `α_i ≠ 0`, and
order the eigenvalues `|λ_1| > |λ_2| > ⋯ > |λ_s|` — possible precisely because the magnitudes are
distinct. Then

```
(A^t x − α_1 λ_1^t v_1) / λ_1^t  →  0     as t → ∞
```

so for large `t` the vector `A^t x` points essentially along the dominant eigenvector `w = v_1`.
Concretely, with `S = supp(Cw)` and `β = min_{i∈S} |(Cw)_i| > 0`, choosing `t` large enough that
`|C(A^t x − α_1 λ_1^t w)|_i / |λ_1|^t < β/2` for all `i ∈ S` gives, for every `i ∈ S`,

```
|CA^t x|_i / |λ_1|^t  ≥  |λ_1^t C w|_i/|λ_1|^t − |CA^t x − λ_1^t C w|_i/|λ_1|^t  >  β − β/2  >  0
```

Hence `S ⊆ supp(CA^t x)` for large `t`. Cayley–Hamilton then folds that back into the finite union:
`supp(CA^t x) ⊆ supp(Cx) ∪ ⋯ ∪ supp(CA^{n−1}x)`. So the union contains `S`, which has more than
`2q` elements by hypothesis. Since `x` was arbitrary, Proposition 2 gives (i). ∎

### 3.3 Why "distinct magnitudes" and not "distinct eigenvalues"

The hypothesis is stronger than diagonalizability because the proof singles out a **strictly
dominant** mode. With `|λ_1| = |λ_2|` (e.g. a complex-conjugate pair, or `±λ`) the ratio
`A^t x / λ_1^t` does not converge and the argument breaks.

The *conclusion*, however, survives under much weaker hypotheses. Two independent routes:

**Route A — Vandermonde, needs only distinct eigenvalues.** For `z = Σ α_j v_j` with distinct
`λ_j`, sensor `i` is blind to `z` iff `c_i A^k z = Σ_j α_j λ_j^k c_i v_j = 0` for `k = 0,…,n−1`.
The Vandermonde matrix in the `λ_j` is invertible, so this forces `α_j c_i v_j = 0` for every `j`.
Therefore

```
supp(Φ z)  =  ⋃_{j : α_j ≠ 0} supp(C v_j)
```

A union is never smaller than any single term, so the minimum is attained at a single eigenvector.
This covers complex-conjugate pairs, which Lemma 1 as stated excludes.

**Route B — invariant subspaces, needs nothing at all.** Let `z*` minimise `|supp(Φz)|`, let
`S = supp(Φz*)` and `Γ = S^c`. The joint kernel `N = ⋂_{i∈Γ} ker(O_i)` is **A-invariant**: if
`c_i A^k z = 0` for `k = 0,…,n−1` then by Cayley–Hamilton it holds for all `k ≥ 0`, hence
`Az ∈ ker(O_i)` too. A nonzero invariant subspace contains an eigenvector `v` (over `C`). Then
`supp(Φv) = supp(Cv) ⊆ S`, and minimality forces equality. Hence:

> **General form.** For every `A ∈ R^{n×n}`,
> ```
> d  =  min over eigenvalues λ of A   min{ |supp(C v)| : 0 ≠ v ∈ ker(A − λI) }
> ```

The only thing lost when eigenvalues repeat is the right to pick *an* eigenvector: for an eigenvalue
whose eigenspace has dimension `m > 1` you must **minimise the support over the whole eigenspace**,
not evaluate one basis vector. That inner problem is where all the hardness lives (§5.3), and it is
exactly the *derogatory* case identified by Mao, Mitra, Sundaram & Tabuada (2021).

For complex `λ` the computation is done over `C`; the correspondence with real state vectors is
exact, because every real vector in the real invariant subspace of a conjugate pair has the form
`v + v̄`, and `c_i A^k(v + v̄) = 2 Re(λ^k c_i v)` vanishes for all `k` iff `c_i v = 0` whenever
`λ` is not real.

### 3.4 What this buys

| structure of A | inner problem | cost of computing *d* |
|---|---|---|
| distinct magnitudes (Lemma 1 as stated) | evaluate `|supp(Cv)|` per eigenvector | `O(n·p·n²)`, **polynomial** |
| distinct eigenvalues (Route A) | same | polynomial |
| defective, geometric multiplicity 1 everywhere (e.g. Jordan blocks) | same | polynomial |
| derogatory: some `dim ker(A−λI) = m > 1` | cospark of a `p × m` matrix | `O(p^{m−1})`, polynomial for fixed `m`, NP-hard as `m` grows |

Verified numerically: on 30 random defective (Jordan-block) systems the eigenvector method matched
the exhaustive search 30/30; on 30 random derogatory systems it was wrong 30/30. The obstruction is
**geometric** multiplicity, not repeated eigenvalues per se.

---

## 4. Six equivalent definitions of *d*

All of these are the same number. Different literatures use different ones; recognising them saves
a lot of reading.

1. **Minimum witness support.** `d = min_{z≠0} |supp(Φz)|`.
2. **Sparse observability.** `(A,C)` is `s`-sparse observable if it remains observable after
   deleting *any* `s` sensors; `s_max = d − 1`. (Shoukry & Tabuada.)
3. **Minimum destructive removal.** `d = min{|S| : (A, C_{[p]\S}) unobservable}` — the fewest
   sensors whose *loss* destroys observability. Proof: removing `S` leaves the system unobservable
   iff some `z ≠ 0` has `supp(Φz) ⊆ S`.
4. **Security index / critical tuple.** The size of the smallest set of measurements whose
   compromise permits a perfectly undetectable attack. (Sandberg–Teixeira–Johansson;
   Sou–Sandberg–Johansson; Chong–Kuijper.)
5. **Minimum distance.** The minimum block-weight of the real "code" `{Φz : z ∈ R^n}` with the
   `p` sensor blocks as symbols. Fawzi et al. build the whole paper on this analogy.
6. **Cospark.** `d = min_{z≠0} ‖Φz‖_0` (block version) `= spark(N)` where `N` is any matrix with
   `ker(N) = range(Φ)`. This is the form in which NP-hardness is known (Tillmann & Pfetsch, 2014).

---

## 5. The catalogue of methods

Ordered roughly from "always correct, always slow" to "fast, conditional". Methods 1–6 are exact;
7–9 give bounds; 10–11 change the question.

### 5.1 Exhaustive subset enumeration (the paper's algorithm)

Sweep `k = 0,1,2,…`; for each `k`-subset `K` test whether `[P_{K^c}C; P_{K^c}CA; …]` has a
nontrivial kernel. First `k` that succeeds is `d`.

- **Cost:** `Σ_{k≤d} C(p,k)` rank tests of `(|Γ|n × n)` matrices, `O(|Γ|n³)` each; up to `2^p`.
- **Correct for:** everything.
- **Use when:** `p ≲ 15`, or as a reference implementation to validate anything else.
- **Note:** `k = 0` failing means the system is not observable even without attacks — `d = 0`.

### 5.2 Null-space branch and bound

Carry the joint kernel down a binary tree over sensors: at sensor `i`, branch on "blind to `i`"
(intersect the running subspace with `ker(O_i)`, prune when it collapses to `{0}`) versus "sees `i`"
(cost `+1`). Two extra cuts:

- **Bound.** Kill any branch whose cost already reaches the best `d` found. Sound because the
  optimal `z*` is reachable along the branch that includes *every* sensor blind to it, where the
  cost never exceeds `d`.
- **Dimension-1 closed form.** When the live subspace becomes one-dimensional the witness is pinned;
  read off `supp(Φz)` over all `p` sensors and return — the rest of that subtree is settled.

Measured on `p = 16`, `n = 6`: **17 nodes** versus **63,019** subsets for the same answer.

The key structural reason this works and per-subset rank testing does not: kernels **compose**,
`N_{Γ∪{i}} = N_Γ ∩ ker(O_i)`, so state carries down the tree, and the work per node shrinks as the
subspace collapses. Incremental QR on the range achieves the same thing dually.

### 5.3 Modal reduction — the method of choice

From §3.3:

```
d = min over distinct eigenvalues λ   min{ |supp(Cv)| : 0 ≠ v ∈ ker(A − λI) }
```

Algorithm:

1. Eigenvalues of `A`, clustered numerically into distinct values.
2. For each `λ`, an orthonormal basis `V_λ` of `ker(A − λI)` by SVD of `A − λI`. Let `m = dim`.
3. Form `M_λ = C V_λ`, a `p × m` matrix.
4. If `m = 1`: `d_λ = ‖M_λ‖_0` — a single count.
   If `m > 1`: `d_λ = min_{0≠α∈C^m} ‖M_λ α‖_0` — the **cospark** of `M_λ`. Solve exactly by
   (a) enumerating `(m−1)`-subsets of rows and taking the null direction of each — `O(p^{m−1})`,
   (b) branch and bound on `M_λ`'s rows, or (c) MILP. All three are exact; (a) is the standard
   argument behind "polynomial for bounded geometric multiplicity".
5. `d = min_λ d_λ`. The minimising `λ` is the **critical mode**, and its `v` is the witness.

**Why this is the right default:** it replaces one search over `2^p` sensor subsets with at most
`n` searches over spaces of dimension `m ≤ n`, and for the overwhelming majority of real models
every `m = 1`, making the whole thing a handful of matrix products. Measured on `p=16, n=6`:
**6 inner nodes plus one eigensolve**.

**Interpretation bonus:** vulnerability is a property of a *mode*, not of the sensors. Sorting the
modes by `d_λ` gives a full exposure ladder — `d` is the bottom rung, and the next rungs tell you
what breaks after you fix the first. It also names the fix: the thinly observed physical mode is
the thing that needs another sensor.

**Related result:** Mao, Mitra, Sundaram & Tabuada (2021) formalise the tractable side as
*eigenvalue observability* — polynomial-time reconstruction when every eigenvalue is observed by at
least `2s+1` sensors — and prove that computing sparse observability is NP-hard exactly for
derogatory `A`.

### 5.4 Mixed-integer programming

```
minimise   Σ_i b_i
subject to  b_i = 0  ⟹  O_i z = 0        (indicator constraints)
            b ∈ {0,1}^p
            z_j = 1                      (normalisation; solve once per j = 1..n, take the min)
```

Any nonzero `z` can be scaled so some coordinate equals 1, and support is scale-invariant, so `n`
solves suffice.

- **Use indicator constraints, not big-M.** A big-M formulation needs a bound on `‖z‖`, which can
  silently cut off the optimum. Gurobi/CPLEX/HiGHS support indicators natively.
- Weights are free: minimise `Σ w_i b_i` for a per-sensor attack cost.
- Applied per-eigenspace (step 4 of §5.3) instead of globally, it is far smaller.
- This is the standard route in power systems: Sou, Sandberg & Johansson formulate the sparsest
  critical tuple as an MILP.
- **Use when:** `p ≳ 30` and you have a solver.

### 5.5 SMT / conflict-driven search

Shoukry et al.'s Imhotep-SMT poses "is there a state consistent with all but `q` sensors?" as
satisfiability modulo a linear-algebra theory. When a sensor set is infeasible the solver extracts
an **UNSAT core** — a minimal conflicting subset — and blocks every superset at once. This is a
strictly stronger version of §5.2's pruning: branch and bound prunes one subtree, clause learning
prunes all subtrees sharing the conflict. If you intend to scale a combinatorial search, use a
solver rather than growing your own tree.

### 5.6 Graph-based search

Two distinct graphical readings, one exact and one generic.

**(a) The mode–sensor bipartite graph — exact, and the clearest picture of `d`.**
Build a bipartite graph with the `n` modes of `A` on one side and the `p` sensors on the other:

```
edge (λ_j , sensor i)   ⟺   c_i v_j ≠ 0     ("sensor i sees mode j")
```

By §3.3, `supp(Φv_j) = supp(Cv_j)`, so the neighbourhood of mode `j` **is** the critical sensor set
for that mode, and

```
d = minimum degree on the mode side
```

For non-derogatory `A` this reduces the whole of Problem 1 to *counting edges in a bipartite graph*.
Three things fall out of the picture at once: the critical mode is the lowest-degree vertex; the
critical sensor set is its neighbourhood; and the full degree sequence, sorted, is the vulnerability
ladder — what breaks first, second, third. Adding a sensor is adding a vertex on the sensor side, and
it raises `d` only if it attaches to every minimum-degree mode.

Two caveats. For a **derogatory** eigenvalue the "mode" is a whole eigenspace and its neighbourhood
is not well defined by a single vertex — the min-degree reading fails exactly where §5.3's inner
cospark problem appears. And the graph is built from the *numerical* eigenvectors, so it is a
statement about this `(A,C)`, not about its zero pattern — which is what (b) addresses.

**(b) Structural / generic graph theory.** Replace numerical entries with "zero" or "free parameter"
and ask for the *generic* answer.

- Hendrickx, Johansson, Jungers, Sandberg & Vu (IEEE TAC 2014): NP-hard in general, but in the
  full-measurement case exactly solvable in polynomial time as a **minimum cut with costly nodes**,
  reducible to standard min-cut on a modified graph of proportional size.
- Gracy, Milošević & Sandberg (Automatica 2021): lower and upper bounds on the security index valid
  for *all* nonzero edge weights, via **uniquely restricted matchings** on bipartite graphs.
- Zhang, Xia & Liu (IEEE TAC 2023): polynomial algorithms for structured systems with bounded
  **matching deficiency**, and for numerical systems with bounded geometric multiplicity — the
  structural mirror of §5.3.

**Caveat:** structural results hold for almost all parameter values. Exactly the degeneracies that
make a specific system interesting — symmetry, identical subsystems, repeated eigenvalues — are
where the generic answer can be optimistic.

### 5.7 Certified lower bounds

Partition the sensors greedily into disjoint groups `Γ_1,…,Γ_m`, each of which alone makes `(A,C_Γ)`
observable. Every `z ≠ 0` must be seen by at least one sensor in each group, and the groups are
disjoint, so

```
d ≥ m
```

Cheap (`m` observability tests), and it is what lets a branch-and-bound **stop early with a
certificate of optimality** rather than exhausting the tree. This is the part of the coding-theory
information-set idea that transfers to the reals; Brouwer–Zimmermann itself does not, since it
enumerates codewords over a finite field.

I have not found this stated in the CPS literature — treat it as a technique to verify, not to cite.

### 5.8 Heuristic upper bounds

Any witness gives a valid global bound `d ≤ |supp(Φz)|`. Cheap sources of witnesses:

- **Every eigenvector** you can get your hands on (§5.3) — for non-derogatory `A` these are not
  heuristic at all, they are the answer.
- **Greedy destruction:** repeatedly delete the sensor that most reduces the smallest singular value
  of the remaining observability matrix, until observability is lost. The deleted set bounds `d`
  from above.
- **Random sampling** of `z` in low-dimensional invariant subspaces.

Pair any of these with §5.7; when the bounds meet you are done without a full search.

### 5.9 Convex relaxation

The `ℓ1/ℓr` null-space property of Proposition 6 has LP/SDP relaxations that certify *sufficient*
conditions. These do not compute `d`; they certify that a specific efficient decoder tolerates a
given `q` (§7). Useful when you care about a deployable estimator rather than the information limit.

### 5.10 Just use the generic answer

Proposition 3: for almost all `(A,C)`, `d = p` and `q_max = ⌈p/2 − 1⌉`. Before running anything,
ask whether your model has any structure at all — shared/duplicated sensor rows, decoupled
subsystems, exact symmetry, integrators. If not, you already know the answer.

### 5.11 Extensions that change the object

- **Unknown inputs / disturbances.** Sparse observability must be replaced by **sparse strong
  observability**; invariant zeros enter, and the relevant condition involves the Rosenbrock pencil
  rather than the observability matrix (Shoukry et al.; Chong et al.).
- **Actuator attacks.** Propositions 7–8 of the paper handle sensor + actuator attacks jointly, with
  the same generic-maximality conclusion.
- **Noise.** `d` is a property of the noise-free geometry. Under noise the binary question becomes
  quantitative — see §9.
- **Continuous time.** Chong, Wakaiki & Hespanha's "observability under attacks" is the
  continuous-time equivalent, with the same `N > 2M` structure.

---

## 6. From *d* to *q*

```
q_max = ⌈d/2 − 1⌉ = ⌊(d − 1)/2⌋           (the two expressions agree for every integer d)
```

with `d = 0` giving `q_max = −1`, meaning the system is not observable even unattacked.

Three regimes, all read off the same `d`:

| condition | what the attacker achieves | what you can do |
|---|---|---|
| `q < d/2` | nothing | correct exactly; the `ℓ0` decoder is optimal (Prop. 5) |
| `d/2 ≤ q < d` | ambiguity | **detect** the attack but not correct it — fail safe, discard the estimate |
| `q ≥ d` | full stealth | shift the state along the critical mode `z*` with no inconsistency at all |

**The cheapest attack is explicit.** From Proposition 2's proof: take a minimum witness `z*`, split
`supp(Φz*)` into `L_a` and `L_b` with `|L_a| = ⌈d/2⌉`, and feed the sensors in `L_a` values
consistent with `x + z*`. The measurements are then equally explained by `(x, L_a)` and
`(x + z*, L_b)`. So **corruption costs `⌈d/2⌉` sensors while deletion costs `d`** — falsifying is
twice as cheap as jamming.

Two consequences for defence:

- *Any* half of the critical support works, so there are `C(d, ⌈d/2⌉)` equally good attacks per
  witness. You cannot defend by protecting a particular subset; you must break the witness.
- The right defensive target is the **union of all minimum witnesses**, not the one your solver
  happened to return. Two one-line variations on the same search classify each sensor:
  - *in some minimum witness* — delete sensor `i`, recompute; if `d` drops to `d−1`, it participates;
  - *in every minimum witness* — rerun the search initialised with `B = ker(O_i)`; if the resulting
    value exceeds `d`, no minimum witness avoids `i`. These are the sensors whose hardening
    provably buys a level.

---

## 7. Decoder-specific thresholds (the *q* you can actually achieve)

`q_max` is what *some* decoder achieves; the `ℓ0` decoder achieves it but is combinatorial.
Proposition 6 gives the threshold for the convex `ℓ1/ℓr` decoder
`min_x ‖Y − Φx‖_{ℓ1/ℓr}`:

> `D^T_{1,r}` corrects q errors ⟺ for all `K` with `|K| = q` and all `G = Φz`, `z ≠ 0`:
> `Σ_{i∈K} ‖G_i‖_r < Σ_{i∉K} ‖G_i‖_r`.

Call the largest such q `q_1`. Then

```
q_1  ≤  q_max = ⌊(d−1)/2⌋
```

and the gap can be strict. So there are genuinely **two numbers to report**:

- `q_max` — the information-theoretic resilience of the plant. Answers "is this sensor suite good
  enough?"
- `q_1` — what your deployed convex estimator tolerates. Answers "will my estimator actually
  recover the state?"

Checking Proposition 6's condition is itself combinatorial, but unlike `d` it has usable convex
relaxations and, for random `C`, high-probability guarantees that `q_1` is a constant fraction of
`p`. Under noise, the relevant results are Shoukry & Tabuada (ISIT 2015) and Mishra et al.
(IEEE TCNS 2017).

---

## 8. Design: changing *d* instead of measuring it

**Proposition 4 (pole placement raises resilience).** If `(A,B)` is controllable, then there is a
finite exceptional set `F ⊂ C` such that for any `n` numbers `λ_1,…,λ_n ∈ C\F` with **distinct
magnitudes**, there exists `K` with: the eigenvalues of `A + BK` are exactly `λ_1,…,λ_n`, and the
number of correctable errors for `(A+BK, C)` is **maximal**, `⌈p/2 − 1⌉`.

The proof is a nice illustration of Lemma 1's role. If `λ` is an eigenvalue of `A + BK` with
eigenvector `x`, then `Ax + BKx = λx`, so `x ∝ (λI − A)^{-1}B` (because `Kx` is a scalar). Hence the
closed-loop eigenvectors are forced, and one only needs `C(λI − A)^{-1}B` to have full support. For
each `i`, controllability guarantees `e_i^T C(λI−A)^{-1}B` is not identically zero, so its zero set
`F_i` is finite; take `F = ⋃_i F_i`. Then Lemma 1 converts "every closed-loop eigenvector has full
support" into "the maximum number of errors is correctable".

**Practical reading: resilience is a design variable, not a fixed property.** A local control loop
chosen for performance can be re-chosen to also maximise attack resilience, at essentially no cost
in pole placement freedom (you avoid a finite set and keep magnitudes distinct).

Other levers:

- **Add a sensor.** A new row raises `d` by one only if it sees *every* minimum witness. For a
  physically realisable sensor measuring state coordinate `j`, that means `(z_k)_j ≠ 0` for all
  minimum witnesses `z_k` — directly checkable. If no single coordinate qualifies, one addition is
  not enough. The global version of this problem (place a minimum number of sensors to guarantee a
  target sparse-observability level) is **coNP-hard** — *Optimal resilient sensor placement problem
  for secure state estimation*, Automatica 160 (2023) — with polynomial results under structural
  conditions.
- **Harden a sensor.** Making a sensor trusted/authenticated removes every witness it sees from the
  attacker's reach, changing the condition to "every `z` is either seen by a trusted sensor or has
  support `> 2q`". Usually much cheaper than adding hardware, and the bottleneck sensors of §6 are
  the right targets.
- **Weight the objective.** Real attackers face unequal costs. Minimise `Σ_{i∈supp(Φz)} w_i` instead
  of the cardinality; the branch-and-bound bound becomes a weight sum and the MILP takes it
  directly. Zhang, Xia & Liu cover the weighted removal problem explicitly. The cheapest-attack set
  is often quite different from the smallest one.

---

## 9. Numerical practice

**Never form `[c_i; c_iA; …; c_iA^{n−1}]` explicitly.** Its conditioning degrades roughly like the
product of the per-row conditioning; for even moderate `n` or spectral radius, the computed rank —
and therefore `d` — is wrong. Two fixes, both free:

- Rescale `A ← A/‖A‖₂`. This rescales rows of `O_i` and leaves `ker(O_i)` untouched.
- Replace `O_i` by an **orthonormal basis of its row space**, built by Arnoldi-style
  orthogonalization of the Krylov sequence (start from `c_i/‖c_i‖`, orthogonalize, apply `A`,
  repeat, stop when the residual dies). Identical kernel, all singular values in `[0,1]`, so a fixed
  threshold means something.

After that, the thresholds you set are on **principal angles between subspaces**, a far better-posed
quantity than `σ_min` of a badly scaled stack — and the smallest principal angle doubles as a
**robustness margin**: how close the system sits to losing an error-correction level.

**`d` is discontinuous in `(A,C)`.** Generic perturbation raises it to `p` (Proposition 3). Any
computed `d < p` is therefore a statement about exact structural coincidences, and you should report
it together with the margin that justified the rank decisions. If the margin is tiny, the honest
answer is "`d` is `p` but the system is nearly `d`-critical" — which is often the more actionable
statement anyway.

**Eigenvalue clustering.** For `d_modal`, a defective eigenvalue of multiplicity `m` is computed
with error `~ε^{1/m}`, so cluster with a generous tolerance (`10^{-6}` relative, not `10^{-12}`)
before computing `ker(A − λI)`. Getting the clustering wrong is the main failure mode of the modal
method: too tight and you split an eigenspace and overestimate `d`.

---

## 10. Worked examples

All computed with `examples/reference_solver.py`; the three exact methods agree in every case.

**1. Generic.** `A = diag(1,2,3)`, `C` random `6×3`. → `d = 6`, `q_max = 2`. Every sensor sees every
mode; this is Proposition 3's generic case, `⌈6/2 − 1⌉ = 2`.

**2. Structured blind spot.** Same `A`, but sensors 0,1,2 have a zero in the third column. → `d = 3`
(witness `e₃`, seen only by sensors 3,4,5), `q_max = 1`. Deleting sensors {3,4,5} destroys
observability; corrupting **two** of them defeats any decoder.

**3. Unobservable.** No sensor sees the third mode. → `d = 0`, `q_max = −1`.

**4. Defective, non-derogatory.**
`A = [[2,1,0],[0,2,0],[0,0,5]]`, rows `c = [1,0,0], [1,0,0], [0,1,0], [0,0,1], [1,1,1]`.
Eigenvalue 2 has algebraic multiplicity 2 but geometric multiplicity 1, `ker(A−2I) = span(e₁)`;
`|supp(Ce₁)| = 3`. Eigenvalue 5: `|supp(Ce₃)| = 2`. → `d = 2`, witness support `{3,4}`, `q_max = 0`.
**The modal method is valid here** — repeated eigenvalues alone are not an obstruction.

**5. Derogatory — where the naive shortcut fails.**
`A = diag(2,2,5)`, rows `[1,1,0]×3, [1,0,0], [0,0,1], [1,1,1], [0,1,1]`.
The eigenspace of `λ=2` is `span(e₁,e₂)`, two-dimensional. Any basis an eigensolver returns
(`e₁`, `e₂`) gives support 5. But `v = e₁ − e₂` is annihilated by the three `[1,1,0]` rows and by
`[1,1,1]` and `[0,0,1]`, leaving support `{3,6}` of size **2**. Meanwhile `λ=5` gives support 3.

| method | answer |
|---|---|
| exhaustive enumeration | **2** |
| null-space branch and bound | **2** |
| modal reduction with cospark over the eigenspace | **2** |
| Lemma 1 applied to `eig()`'s eigenvectors | 3 ✗ |

**6. Randomised agreement (90 systems).**

| family | exhaustive = B&B = modal | naive eigenvector method wrong |
|---|---|---|
| distinct real eigenvalues | 30/30 | 0/30 |
| defective (Jordan blocks) | 30/30 | 0/30 |
| derogatory (repeated eigenspaces) | 30/30 | **30/30** |

**7. Cost.** `p = 16`, `n = 6`, one blind spot: `d = 11`, `q_max = 5`.

| method | work |
|---|---|
| exhaustive enumeration | 63,019 subsets |
| branch and bound | 17 nodes |
| modal reduction | 6 inner nodes + one eigensolve |

---

## 11. Decision table

| situation | method | reference |
|---|---|---|
| `(A,C)` unstructured / from data | none needed: `d = p`, `q_max = ⌈p/2−1⌉` | Prop. 3 |
| every geometric multiplicity is 1 (the usual case) | **modal reduction**, polynomial | §5.3, Lemma 1 generalised |
| eigenvalues of distinct magnitude | Lemma 1 verbatim | §3.1 |
| some eigenspace of dimension `m`, `m` small | modal + cospark by `(m−1)`-subset enumeration | §5.3 |
| `p ≲ 15`, want a reference answer | exhaustive enumeration | §5.1 |
| `p ≲ 30`, need the witness and a margin | null-space branch and bound + lower bound | §5.2, §5.7 |
| `p ≳ 30` | MILP with indicator constraints, or SMT | §5.4, §5.5 |
| large sparse network, generic parameters acceptable | min-cut / matching | §5.6 |
| per-sensor attack costs differ | weighted MILP or weighted B&B | §5.4, §8 |
| you need what your convex estimator tolerates | Proposition 6 condition, not `d` | §7 |
| you can redesign the loop | pole placement to maximal resilience | Prop. 4, §8 |

---

## 12. Pitfalls

1. **Forming the observability matrix explicitly.** The single most common way to get a wrong `d`.
2. **Assuming repeated eigenvalues break the modal method.** Only *derogatory* ones do — geometric,
   not algebraic multiplicity. Verified 30/30 on defective systems.
3. **Trusting `eig()`'s eigenvectors on a derogatory eigenvalue.** You get an arbitrary basis of the
   eigenspace; the minimiser is generally not in it. This yields an upper bound on `d`, never a
   lower one — so it silently reports the system as *more* secure than it is.
4. **Using `T > n`.** No gain (Cayley–Hamilton), worse conditioning.
5. **Confusing removal with corruption.** Deletion costs `d`, falsification costs `⌈d/2⌉`.
6. **Reporting one witness as "the vulnerable set".** Harden it and an equally small witness may
   remain elsewhere; you want the union of all minimum witnesses.
7. **Confusing `q_max` with what your estimator achieves.** Proposition 6's `q_1` can be strictly
   smaller.
8. **Big-M in the MILP.** Bounds `‖z‖` and can cut off the optimum; use indicator constraints.
9. **Treating `d` as robust.** It is discontinuous; always report the margin alongside it.
10. **Ignoring the trivial case.** `k = 0` failing means plain unobservability — check it first.
11. **Conflating the three problems.** `d` is offline and data-free; identification and
    reconstruction are online and data-dependent. Computing `d` tells you nothing about which
    sensors are currently attacked, and a working estimator tells you nothing about `d`.
12. **Reading a unique minimiser as a correctness certificate.** Past `q_max` the wrong support can
    be the unique sparsest explanation, with no tie to warn you (§17, scenario C). The only
    justification for trusting an estimate is `q < d/2`, established offline.
13. **Claiming to have identified "the compromised sensors".** You identified the ones that *lied*.
    A compromised sensor reporting truthfully is invisible to every possible algorithm.

---

## 13. Problem 2: identifying the attacked sensors

**Statement.** Given a measurement window `Y ∈ R^{p×T}`, find the smallest `K ⊆ {1,…,p}` such that
the sensors *outside* `K` are jointly consistent with a single state:

```
K̂ = argmin |K|   subject to   ∃ x :  y_i = O_i x   for all i ∉ K
```

This is online, per-window, and its answer changes with the data — unlike `d`, which is fixed by the
model.

**What is recoverable, and what is not.** Only the **effective support** — the sensors whose readings
actually deviated. A compromised sensor that reports the truth produces data identical to an honest
one, so no algorithm can flag it. Always `K̂ ⊆ K_true`. Any claim to have identified "the compromised
set" is really a claim about the lying set; the two coincide only when every compromised sensor
chose to lie.

**Threshold.** The minimiser is the true effective support iff `q < d/2` — the same condition as
reconstruction, because both reduce to injectivity of the measurement map (Proposition 2).

**Uniqueness is not correctness.** Beyond `q_max` the minimiser can still be unique — and wrong. See
the verified example in §17: truth is 3-sparse, a different 2-sparse explanation fits exactly, the
minimiser is unique, and nothing in the output signals a problem. Do not use "the solver found a
unique support" as a validity check; use `q < d/2`, established offline.

### 13.1 Rank-based identification

Sweep candidate supports by increasing size; accept `K` when the complement is consistent, tested by

```
rank([ Φ_{K^c}  ∣  y_{K^c} ]) == rank(Φ_{K^c})
```

equivalently when the least-squares residual on the complement vanishes. Cost `Σ_{k≤q} C(p,k)`
consistency tests, each an SVD of an `(|K^c|·T) × n` matrix. Same combinatorics as §5.1, but note
what changed: in P1 the unknown was a *state direction* `z` and the data played no role; here the
unknown is the *attack*, and the test is against actual measurements.

### 13.2 Null-space-based identification — syndrome decoding

Let `Φ = [O_1; …; O_p]` be the stacked observability map and let `P` be any matrix whose rows span
the **left** null space of `Φ`, so `PΦ = 0`. Then, writing `y` and `e` as stacked vectors,

```
s := P y = P (Φ x + e) = P e
```

The **state is projected out**. The syndrome `s` depends only on the attack, and identification
becomes: *find the sparsest block-sparse `e` with `Pe = s`*. That is literally syndrome decoding of
a real-valued code, and it is the reason the whole subject borrows compressed-sensing machinery.

Why this matters practically:

- It removes `x` from the problem entirely, shrinking the unknown from `n + attack` to `attack`.
- It is the form on which **convex relaxation** works: minimising `‖e‖_{ℓ1/ℓr}` subject to `Pe = s` is
  exactly Fawzi et al.'s `ℓ1/ℓr` decoder (Proposition 6), and its exact-recovery condition is the
  null-space property stated there.
- It is the form **SMT and MILP solvers** want: a linear system plus a cardinality objective.
- The residual/parity-space view is the classical fault-detection formulation, so this is the bridge
  between the CPS-security literature and the FDI literature.

Compared with the rank-based sweep, the trade is the same as in §5.2: the rank test answers one bit
per subset, while the syndrome carries information reusable across all of them.

### 13.3 Graph-based identification — the consistency graph

Build a graph on the sensors with

```
edge (i, j)   ⟺   some single state x explains sensors i and j simultaneously
```

Honest sensors are pairwise consistent with one another, so **the honest set is a clique**. Identify
the attacked sensors by finding the **maximum clique** and taking its complement.

Two properties worth being precise about:

- **Pairwise consistency is necessary but not sufficient.** Three sensors can be pairwise compatible
  with no single state explaining all three. So the clique is a *relaxation*: every candidate must be
  re-verified jointly before it is accepted. The MATLAB code in §17 does exactly this.
- **Max clique is NP-hard**, so this is not a complexity win in general — but `p` is usually small,
  the graph is dense (most sensors are honest), and the structure is very informative: an isolated
  or low-degree vertex is an immediate suspect, and the graph degrades gracefully under noise if you
  threshold the pairwise residual instead of testing it exactly.

Related formulations in the literature: set-cover and switched-observer approaches, which partition
sensors into consistent groups rather than searching supports; and Byzantine-resilient distributed
observers (Mitra & Sundaram), where the condition becomes a graph property of the communication
network rather than of the sensors.

---

## 14. Problem 3: reconstructing the state

**Statement.** Given `Y`, return `x̂`. Feasible for all attacks iff `q < d/2` (Proposition 2), and the
`ℓ0` decoder `D_0(Y) = argmin_x |rowsupp(Y − Φx)|` achieves that bound (Proposition 5).

**Reconstruction does not require identification.** If you know the attacked set you can reconstruct;
but you can also reconstruct without ever resolving which compromised sensors were lying, because
sensors that told the truth do not disturb the estimate. This is the precise sense in which P3 sits
below P2.

### 14.1 Rank-based reconstruction

Once a support `K̂` is fixed, this is ordinary least squares on the healthy rows:

```
x̂ = Φ_{K̂^c}^† y_{K̂^c}
```

Well-posed because `|K̂| < d` guarantees `(A, C_{K̂^c})` is observable — that is exactly what `d` means
(§4, definition 3). Cost `O(p n³)`. Everything hard about P3 is in choosing `K̂`, not in this step.

### 14.2 Null-space-based reconstruction

Estimate the attack first via the syndrome (§13.2), then

```
x̂ = Φ^† (y − ê)
```

using **all** sensors. This is what the convex decoders actually do, and it has two advantages over
selecting a support: it degrades continuously under noise, and it needs no discrete decision. The
price is Proposition 6's threshold `q_1 ≤ q_max` — the convex decoder may tolerate strictly fewer
attacks than the plant allows (§7).

Observer-form variants, for streaming rather than batch operation:

- **Event-triggered projected Luenberger observer** (Shoukry & Tabuada) — projects the estimate onto
  the consistent set when a trigger fires.
- **Projected gradient / switched observers** — gradient descent on the `ℓ0` objective with support
  switching.
- **SMT-based** (Imhotep) — exact, with conflict-driven pruning; the practical choice when `p` is
  large and exactness matters.
- **Multi-observers / switched Luenberger observers.** Run one observer per candidate sensor subset
  and select among them. The obvious objection is that the bank has `C(p,q)` members. Chong and
  co-workers answer it directly with the **state-sharing multi-observer**: a single observer that
  integrates the whole bank, whose state dimension is *independent of the number of observers*. That
  turns the combinatorial obstruction from a memory/computation problem into a selection problem, and
  it extends to nonlinear plants (§18.2). If you intend to implement anything from §14, start here.

### 14.3 Graph-based reconstruction

Decompose rather than search:

- **Sensor-group observers.** Partition sensors into groups each of which is individually observable;
  each group yields its own state estimate; the correct estimate is the one with the largest agreeing
  cluster. This is the estimation-side twin of §13.3's clique, and it is also the constructive form
  of the lower bound in §5.7 — `m` disjoint observable groups both certify `d ≥ m` and give `m`
  independent estimates to vote among.
- **Distributed observers over a network** (Mitra & Sundaram). When sensors are spread over a
  communication graph, resilience becomes a joint condition on sensor redundancy *and* graph
  connectivity — typically expressed through source components of the condensation and a
  `(2f+1)`-robustness property of the network.

### 14.4 Under noise

`d` and everything above are noise-free statements. With bounded noise, "consistent" becomes
"residual below a threshold", exact supports become confidence sets, and the guarantees become
error bounds rather than exact recovery — see Shoukry & Tabuada (ISIT 2015) and Mishra et al.
(IEEE TCNS 2017). The practical consequence: report the residual margin alongside `K̂`, and treat a
small margin the same way you treat a small principal angle in §9 — as a warning that the discrete
decision was nearly arbitrary.

---

## 15. Problem 0: detection, and an evaluation of residual-based statistical testing

Sections 1–14 are noise-free and worst-case. Practice is neither: plants have process and measurement
noise, and no one runs an `ℓ0` decoder every millisecond. What is actually deployed is a **residual
test on a Kalman filter**. This section states what such a test can and cannot do, and where its
limits coincide exactly with `d`.

### 15.1 The deterministic ceiling: `q < d`

Detection asks only *is any attack present?* — not which sensors, not what the state is. An attack is
**undetectable** iff the corrupted data is explained by some state with no attack at all, i.e. iff
`y = Φx'` for some `x'`, i.e. iff `Φ(x − x') = −e` is `q`-sparse and nonzero. That is possible iff
`q ≥ d`. Hence

```
detection possible for every attack   ⟺   q < d
correction possible for every attack  ⟺   q < d/2       (Proposition 2)
```

Half the sensor budget buys you detection; the other half buys you correction. This is the same
statement as Pasqualetti, Dörfler & Bullo's detectability-versus-identifiability gap, reached there
through the system's zero dynamics rather than through kernels
([IEEE TAC 58(11), 2013](https://motion.me.ucsb.edu/pdf/2010y-pdb.pdf)), and it is the
"perfectly undetectable attack" of the security-index literature (§4, definition 4).

> **Consequence, and it is not negotiable.** For `q ≥ d` the corrupted measurement sequence is
> *identical* to a legitimate one. No detector — χ², CUSUM, GLR, a neural network, anything — has
> nonzero power, because there is no statistical difference to find. **The power ceiling of every
> residual test is set by `d`, computed offline by the methods of §5.** A detector cannot be
> evaluated without knowing `d` first.

### 15.2 The detectors

Let `r(k) = y(k) − C x̂(k|k−1)` be the innovation, with covariance `Σ = CPCᵀ + R` in steady state.

**Stateless (memoryless) tests** — decide from the current sample alone.

```
χ²  :  g(k) = r(k)ᵀ Σ⁻¹ r(k)  ≷  τ ,      g ~ χ²_p under H₀
```

Classical innovation-based fault detection: Mehra & Peschon (*Automatica*, 1971), surveyed by
Willsky (*Automatica*, 1976). The power-systems equivalent is the χ² test on the weighted residual
plus the **largest normalized residual** test for identification (Abur & Gómez Expósito,
*Power System State Estimation: Theory and Implementation*).

**Stateful tests** — accumulate evidence over time.

```
CUSUM :  S(k) = max(0, S(k−1) + z(k) − δ)  ≷ τ ,   z(k) = |r(k)|_Σ ,  δ = drift/bias
EWMA  :  S(k) = (1−λ) S(k−1) + λ z(k)
GLR   :  likelihood ratio maximised over unknown jump time and magnitude
         (Willsky & Jones, IEEE TAC, 1976)
```

**Set-membership / interval alternatives** — replace the probabilistic test with a guaranteed one:
propagate a set of states consistent with bounded noise, and flag an attack when the intersection
with the measurement-consistent set is empty. Same currency as `d` (worst case), no false alarms
under a correct noise bound.

### 15.3 Evaluation

**What residual testing does well.**

- **Faults, drift, dropouts, miscalibration** — the workload it was designed for, and it remains the
  cheapest useful thing you can run.
- **Naive or greedy injection.** Any attacker who does not model the plant produces large,
  non-white innovations and is caught immediately.
- **DoS and replay without watermarking** — see the attack taxonomy in Teixeira, Shames, Sandberg &
  Johansson, *A secure control framework for resource-limited adversaries*
  ([Automatica 2015](https://arxiv.org/abs/1212.0226)), which classifies attacks by the adversary's
  model knowledge, disclosure and disruption resources; residual tests catch the low-knowledge
  corners of that space.
- **Cheap.** `O(p²)` per step against the combinatorial decoders of §13.

**What it provably cannot do.** Five distinct failure modes, worth separating because they have
different fixes.

1. **Attacks consistent with the dynamics.** Any `e = Φz` is invisible (§15.1). Requires `q ≥ d`.
   *Fix:* raise `d`, or watermark (§16.6).
2. **Zero-dynamics attacks.** With inputs, an attack aligned with the system's invariant zeros
   produces no output signature at all — Teixeira et al. (2015), and Pasqualetti et al. (2013).
   *Fix:* redesign so the relevant zeros are absent or stable.
3. **ε-stealthy gradual attacks.** Keep every innovation inside the noise envelope and accumulate
   bias. Mo & Sinopoli, *False data injection attacks in control systems*
   ([SCS 2010](https://ptolemy.berkeley.edu/projects/truststc/conferences/10/CPSWeek/papers/scs1_paper_7.pdf)),
   show a system is **perfectly attackable iff `A` has an unstable eigenvalue** — with an unstable
   mode the induced error is unbounded while the detector stays quiet. Bai, Gupta & Pasqualetti,
   *On Kalman filtering with compromised sensors: attack stealthiness and performance bounds*
   (IEEE TAC 2017) and *Data-injection attacks in stochastic control systems* (Automatica 2017)
   quantify it: for a stealthiness level ε, there is a largest inducible MSE, and the bound holds
   **for any detection algorithm whatsoever** — it is not an artefact of choosing χ².
   *Fix:* stateful tests reduce the *rate*, not the existence; the real fix is an impact bound
   (§16.6, item 1).
4. **The critical-measurement blind spot.** In static WLS estimation there is a hard theorem: a
   *critical measurement* — one whose removal makes the system unobservable — has **identically zero
   residual**, so bad data in it is undetectable by residual analysis; and all members of a *critical
   set* have equal normalized residuals, so they cannot be told apart either (Abur & Gómez Expósito;
   see also the literature on identifying critical measurements and sets). In our notation the
   critical set is `supp(Φz*)`, the very set the security-index analysis identifies. **Residual
   testing is systematically weakest on exactly the sensors that matter most.**
5. **Model mismatch masquerading as an attack, and vice versa.** χ² assumes a converged filter,
   correct `Q`, `R` and Gaussianity. Real plants violate all three, so thresholds get raised to
   suppress false alarms, and every raised threshold is extra room for a stealthy attacker. Under
   non-Gaussian noise the χ² calibration is simply wrong.

**The dynamic refinement of blind spot 4 — which sensors are checkable at all.**

Detection power for sensor `i` comes from parity vectors: left null vectors `v` of the stacked `Φ`
(`Σⱼ vⱼᵀ Oⱼ = 0`) that are nonzero on block `i`. Two independent sources:

- **Spatial redundancy** — other sensors see the directions `i` sees. Available in full iff
  `rowspace(Φ₋ᵢ) = R^n`, i.e. iff `(A, C₋ᵢ)` is observable, i.e. iff `i` is not critical.
- **Temporal redundancy** — sensor `i`'s own series is over-determined by the dynamics: if
  `rank(Oᵢ) < T` there is `vᵢ ≠ 0` with `vᵢᵀOᵢ = 0`, a self-consistency check inside one sensor.
  It catches only attacks that *violate* the dynamics; `eᵢ(t) = cᵢAᵗz` passes it by construction.

| sensor `i` | attack on it detectable? | excludable? |
|---|---|---|
| not critical | yes, spatially | yes |
| critical, `rank(Oᵢ) < T` | only dynamics-violating attacks | **no** |
| critical, `rank(Oᵢ) = T` | **no** | **no** |

Audit every sensor against this table before deployment. Sensors in the bottom row cannot be
monitored by any residual test; they must be **authenticated**, not watched. *(I have not found this
per-sensor classification stated in the CPS literature in this form — verify before citing.)*

**Stateless versus stateful, empirically.** Urbina, Giraldo, Cárdenas et al., *Limiting the impact of
stealthy attacks on industrial control systems* ([ACM CCS 2016](https://users.soe.ucsc.edu/~alacarde/papers/ccs16.pdf)),
building on Cárdenas et al. (ASIACCS 2011), show that **stateful tests (CUSUM, EWMA) strictly
outperform stateless χ²** against slow-drift attacks, and — the more important contribution — that
the right figure of merit is **the impact of undetected attacks against the false-alarm rate**, not
detection probability. A detector that never fires on a stealthy attack has excellent ROC and no
value; what you want to know is how far the attacker can move the state while staying quiet.

**Beyond magnitude: test the shape of the residual.** An attacker who keeps `|r|` in range can still
distort the residual's *whiteness* and *distribution*. Autocorrelation tests, skewness/higher-moment
tests (e.g. residual-skewness analysis, EURASIP JWCN 2019) and sign-based detectors (*Memoryless
cumulative sign detector for stealthy CPS sensor attacks*,
[arXiv:2005.07821](https://arxiv.org/pdf/2005.07821)) close part of the gap cheaply. Murguia & Ruths
characterise model-based detectors and the reachable sets of hidden attacks
([arXiv:1710.04407](https://arxiv.org/pdf/1710.04407)) — the right formal framework for this whole
question.

**Summary judgement.**

| criterion | verdict |
|---|---|
| cost | excellent — the cheapest useful defence |
| faults and unsophisticated attacks | excellent |
| worst-case guarantee | **none** |
| power for `q ≥ d` | **provably zero**, for any detector |
| power on critical sensors | **structurally weakest exactly where it matters** |
| gradual/ε-stealthy attacks | partial; stateful ≫ stateless, but bounded damage remains |
| calibration robustness | poor — sensitive to `Q`, `R`, Gaussianity, filter convergence |
| right way to report it | not detection probability — **maximum impact of an undetected attack** |

**Where it sits.** Residual testing is the *fast path*, not the guarantee. Use it inside the
`q < d/2` design condition established offline, with the exact decoder of §13–14 as a slow path
invoked on a trigger. It cannot replace the `d` analysis and the `d` analysis cannot replace it: one
bounds the worst case with no notion of noise, the other handles noise with no worst-case bound.

---

## 16. The detect–isolate–exclude architecture

The natural way to use §15 online: detect an anomaly, isolate the sensor, exclude it if the remaining
suite stays observable, otherwise fall back. This section evaluates that architecture, because it is
what most practical designs converge to.

### 16.1 It already exists, three times over

- **FDIR / fault-tolerant filtering.** Detect–identify–accommodate with a bank of filters (MMAE) or
  GLR; measurement rejection by innovation gating is standard in target tracking.
- **GNSS RAIM with Fault Detection and Exclusion.** Literally this scheme, fielded for decades — and
  it already contains the observability guard in counting form: a single-constellation receiver needs
  **5 satellites to detect a fault and 6 to exclude one**
  ([RAIM survey](https://www.frontiersin.org/journals/physics/articles/10.3389/fphy.2025.1567301/full)).
  That 5/6 gap is exactly the `q < d` versus `q < d/2` gap of §15.1 in redundancy-count form.
  Note also what RAIM does when redundancy is insufficient: it **declares the solution unavailable**
  rather than returning a degraded estimate.
- **Power system bad-data processing.** χ² detection → largest-normalized-residual identification →
  measurement rejection → re-estimation (Abur & Gómez Expósito).

So the architecture is not novel. That is fine; it is the right architecture. The contribution has to
be in what is attached to it.

### 16.2 Two different observability questions

The most common design error here is using one test for both:

- *Can I detect and isolate an attack on sensor `i`?* → needs **residual redundancy** on block `i`
  (§15.3 table). Not the same as observability.
- *Can I keep estimating after excluding `i`?* → needs **`(A, C₋ᵢ)` observable**.

Both are offline computations. Do them once, tabulate, and let the online policy read the table.

### 16.3 The fallback branch is the weak point

Substituting the one-step prediction for a rejected measurement — equivalently `Rᵢ → ∞` — has three
problems, in increasing severity.

1. **The covariance may diverge.** On the lost directions the error propagates as `P⁺ = APAᵀ + Q`
   with no correction; bounded only if those modes are stable. Integrators and marginally stable
   modes are common.
2. **The failure modes coincide.** Mo & Sinopoli: perfectly attackable iff `A` has an unstable
   eigenvalue. The modes on which prediction-substitution diverges are the same modes on which
   stealthy attacks do unbounded damage. The fallback is weakest precisely where it is needed.
3. **It makes the filter self-confirming.** Feed the prediction back and the innovation on that
   channel is zero by construction; the detector now certifies health on a channel it has stopped
   watching. If you do this you must simultaneously drop that channel from the detector and mark the
   estimate degraded.

Preferred alternatives, in order: **declare unavailability** (the RAIM convention); or inflate `Rᵢ`,
propagate covariance honestly, and publish an **integrity level** — the maximum estimation error
consistent with all undetected hypotheses; or **time-budget** the fallback using the unstable-mode
growth rate, escalating when the budget expires.

### 16.4 Exclusion is itself an attack surface

If the policy is "trip the detector → exclude", an attacker who only wants to *blind* you need not be
stealthy at all: perturb sensors until your own policy removes them, then drive the system into the
fallback branch on the critical set. The response mechanism becomes the vulnerability.

Two compounding effects:

- **Resilience decays with every exclusion.** The reduced suite has its own, smaller `d`; exclude a
  few and `q_max` collapses. Recompute `d` on the reduced suite as part of the policy.
- **Hard thresholds create cliffs**, turning a marginal statistic into an irreversible loss of
  redundancy.

Mitigations: hysteresis and re-admission tests; **soft down-weighting** (robust/Huber filtering,
saturated innovations, variance inflation) instead of binary exclusion; an explicit exclusion budget
of `d − 1`; corroboration from a second independent statistic before excluding.

### 16.5 Designing the policy from `d`

Everything the architecture is missing comes from §5:

| offline quantity | what it fixes in the policy |
|---|---|
| `d` | exclusion budget: at most `d − 1` sensors may be removed before observability is lost |
| `supp(Φz*)` | the non-excludable critical set — harden it instead (authentication, §8) |
| critical mode `λ*` | which physical quantity is at risk, and therefore where to add a sensor |
| per-sensor table (§15.3) | which sensors can be monitored at all |
| `d` of each reduced suite | when to refuse a further exclusion |

### 16.6 Extensions, ranked by how much they change the guarantee

1. **Replace "attacks are detected" with an impact bound.** For threshold `τ`, compute the reachable
   set of estimation error over all attacks keeping the detector statistic below `τ` (ellipsoidal or
   zonotopic reachability — Murguia & Ruths, [arXiv:1710.04407](https://arxiv.org/pdf/1710.04407);
   the impact-versus-false-alarm metric of Urbina et al.). This yields a certifiable statement:
   *the worst undetected attack moves the estimate by at most `X`.* Highest-value extension by a
   wide margin.
2. **Precompute the exclusion policy offline** from the table in §16.5.
3. **Per-sensor detectability audit** (§15.3): classify by spatial/temporal redundancy; the
   unmonitorable class must be authenticated.
4. **Set-membership / interval observers**: guaranteed rather than probabilistic flags; composes with
   the worst-case framework.
5. **Watermarking / moving-target defence.** Mo & Sinopoli's physical authentication injects a secret
   excitation so that dynamics-consistent attacks become detectable — the only way to break the
   `q ≥ d` ceiling, since it changes what the attacker must *know* rather than what they must
   *corrupt*. Cost: control performance and actuation effort.
6. **Trusted sensor subset**: a small authenticated subset that alone preserves observability turns
   the fallback from open-loop prediction into a reduced-but-valid estimator.
7. **Better isolation than largest-normalized-residual.** Residuals couple through the shared
   estimate, so one bad sensor smears across all of them; use a bank of filters, or SMT-driven
   hypothesis pruning (§13.2), rather than ranking residuals.
8. **Higher-moment and whiteness tests** alongside magnitude tests (§15.3).
9. **Soft exclusion by default**; hard exclusion only on corroborated, persistent evidence.
10. **Re-admission protocol** — shadow-mode testing so the suite can recover, not only degrade.
11. **Publish an integrity/protection level** with every estimate, so downstream control degrades
    gracefully instead of trusting a point estimate.

### 16.7 The open question

The architecture is engineering; the result it is missing is:

> Given a detector threshold `τ`, a noise model, and a suite with sparse-observability index `d`,
> what is the **certified worst-case estimation error** of the detect–isolate–exclude policy as a
> function of `τ`, `d`, and the spectrum of `A` — and how should `τ` and the exclusion policy be
> chosen to minimise it subject to a false-alarm budget?

The statistical side has thresholds and false-alarm rates but no worst-case guarantee; the `d` side
has worst-case guarantees but no noise and no notion of gradual attacks. Both halves exist. The
bridge is where the contribution is.

---

## 17. The MATLAB walkthrough

`examples/demo.m` runs all three problems on one plant, base MATLAB, no toolboxes. The
system is written in modal coordinates so the answer is checkable by eye:

```
A = diag(1.2, 0.8, -0.5, 2.0)          eigenvalues of distinct magnitude → Lemma 1 applies verbatim
C = 8 × 4, entries 0/1                 so d = the fewest nonzeros in any COLUMN of C
```

**Problem 1**, solved three ways — rank enumeration, null-space search, and minimum degree of the
mode–sensor bipartite graph — all return

```
d = 5,   q_max = 2,   critical mode λ = −0.5,   critical sensors {1,3,4,5,7}
mode-side degrees = [8, 6, 5, 6]
```

None of this touches a measurement. Then four scenarios exercise P0/P2/P3:

| scenario | attack | detection | identification | reconstruction |
|---|---|---|---|---|
| **A** `q = 2 ≤ q_max` | sensors {2,6}, arbitrary magnitude | detected | `{2,6}` by all three methods, unique minimiser | error `5·10⁻¹⁵` |
| **B** compromised ≠ lying | {2,6} compromised, 6 reports honestly | detected | `{2}` — sensor 6 is unknowable | error `2·10⁻¹⁵`, unaffected |
| **C** `q = ⌈d/2⌉ = 3` | crafted: half the critical support | detected | `{5,7}` — **wrong**, truth was `{1,3,4}`, and *unique* | `‖x̂ − x‖ = 1.000` — **wrong**, silently |
| **D** `q = d = 5` | whole critical support, `e = Φz` | **not detected**, residual `5·10⁻¹⁶` | n/a | biased by exactly `z` |

Scenario C is the one worth studying. It is built directly from the proof of Proposition 2: take the
critical mode `z`, split `supp(Φz) = {1,3,4,5,7}` into `L_a = {1,3,4}` and `L_b = {5,7}`, and corrupt
`L_a`. The resulting data is bit-identical to what state `z` with only `L_b` corrupted would produce
— the script checks `‖Y_a − Y_b‖ = 0` — so the `ℓ0` decoder prefers the 2-sparse story and returns
the wrong state as a unique minimiser. Detection still fires, because `q = 3 < d = 5`; that is the
detect-but-cannot-correct regime of §6, and the only safe response is to discard the estimate.

Scenario D is the security-index attack: cost `d = 5` sensors, and the estimator is displaced by a
full unit along the critical mode with a residual of `10⁻¹⁶`. Nothing downstream can tell.

All figures above were reproduced by an independent implementation before being written down.

---

## 18. Map of the wider literature — and what this guide does not cover

### 18.1 The honest answer: no, this is not everything

Sections 1–17 cover **one thread**: worst-case, unbounded-magnitude sensor attacks on *linear
time-invariant* systems with a *fixed attack support*, judged by exact state recovery, plus a
detection layer bolted on in §15–16. That thread is deep and well-developed, and it is the right
place to start because it produces a single hard number, `d`. But it is a slice of the field, and
several of the omissions are load-bearing. This section maps what is outside, so the boundaries of
everything above are explicit.

### 18.2 Michelle Chong's line of work

Chong appears repeatedly above, but her contributions form a coherent programme worth seeing whole —
and one part of it belongs in §14 rather than as a citation.

- **Continuous-time observability under attack.** Chong, Wakaiki & Hespanha, *Observability of linear
  systems under adversarial attacks*, ACC 2015
  ([PDF](https://web.ece.ucsb.edu/~hespanha/published/19_observability-adversarial-acc-submit-revised.pdf)).
  Introduces "observability under `M` attacks", the continuous-time counterpart of sparse
  observability, with the same `N > 2M` structure plus observability of a derived family of LTI
  systems. Where Fawzi et al. are discrete-time, this is the continuous-time statement.
- **The security index of an LTI system.** Chong & Kuijper, *Vulnerability of linear systems against
  sensor attacks — a system's security index*, MTNS 2016
  ([arXiv:1602.06594](https://arxiv.org/abs/1602.06594)). The closest published match to the
  vulnerability framing of §4 and §6: a quantitative security measure derived explicitly from
  error-control coding, with the detection and correction thresholds stated side by side.
- **Detection versus correction, separated.** Chong, Sandberg & Hespanha, *Linear system security —
  detection and correction of adversarial sensor attacks in the noise-free case*
  ([arXiv:1711.05400](https://arxiv.org/pdf/1711.05400)), and the companion *Attack correction for
  noise-free linear systems subject to sensor attacks*. This is the same P0-versus-P3 split the
  guide makes in the preface, developed formally: the conditions and the algorithms for the two are
  different, and conflating them is the standard error.
- **Nonlinear secure state estimation.** Chong and co-authors, *A secure state estimation algorithm
  for nonlinear systems under sensor attacks*
  ([arXiv:2008.12697](https://arxiv.org/pdf/2008.12697); CDC version
  [here](https://web.ece.ucsb.edu/~hespanha/published/CDC_6_page_final_observability_attack_nonlinear_systems.pdf)).
  **This is the largest single gap in the guide** — everything in §1–17 assumes LTI, and `d` as
  defined has no direct nonlinear analogue. The notion that survives is observability-under-attack
  stated on trajectories rather than on a matrix kernel.
- **Multi-observers and the state-sharing multi-observer.** The practical answer to the
  combinatorial blow-up: a single observer integrating an entire bank, with state dimension
  independent of the number of observers. Folded into §14.2, where it belongs.
- **The tutorial.** Chong, Sandberg & Teixeira, *A tutorial introduction to security and privacy for
  cyber-physical systems*, ECC 2019, pp. 968–978
  ([PDF](https://www.andre-teixeira.eu/papers/chongsandbergteixeira_ECC2019.pdf)). The best single
  entry point to the field, and it supplies an axis this guide lacks entirely: **risk**, i.e.
  impact × likelihood. `d` measures only how *hard* an attack is (likelihood side). It says nothing
  about how *bad* the consequences are. Two systems with the same `d` can have wildly different risk,
  and a defence budget should be allocated on risk, not on `d` alone.

### 18.3 What else is outside this guide

| area | why it matters | entry points |
|---|---|---|
| **Nonlinear / hybrid plants** | `d` is defined through a linear kernel; no direct analogue | Chong et al. (§18.2); observers for hybrid systems |
| **Distributed & networked estimation** | sensors spread over a network; resilience becomes a joint condition on redundancy *and* graph connectivity | Mitra & Sundaram, Byzantine-resilient distributed observers; resilient consensus (W-MSR) |
| **Actuator attacks and secure control** | the guide is sensor-side; actuators need the Rosenbrock pencil and invariant zeros | Fawzi et al. Prop. 7–8; Milošević et al. actuator security indices; covert attacks |
| **Risk and impact quantification** | `d` is a feasibility measure, not a consequence measure | Chong–Sandberg–Teixeira ECC 2019; Milošević impact estimation; *Quantifying impact on safety from cyber-attacks* ([arXiv:2211.12196](https://arxiv.org/pdf/2211.12196)) |
| **Privacy / confidentiality** | integrity and confidentiality are different objectives with a real trade-off | differential privacy in control; encrypted/homomorphic control |
| **Watermarking & moving-target defence** | the only way past the `q ≥ d` ceiling (§15.1) | Mo & Sinopoli physical authentication |
| **Set-membership, reachability, safety** | guaranteed rather than probabilistic guarantees; the impact-bound extension of §16.6 | Murguia & Ruths; interval/zonotopic observers |
| **Learning-based attacks and defences** | attackers who identify the plant from data rather than knowing it | *Learning-based attacks in CPS* ([arXiv:1809.06023](https://arxiv.org/pdf/1809.06023)) |
| **Game-theoretic resource allocation** | where to spend a finite hardening budget | security allocation in networked control |
| **Empirical evaluation** | none of the above is validated on real ICS traffic in this guide | SWaT / BATADAL testbeds; Urbina et al.'s evaluation methodology |

### 18.4 Surveys — the reading list

1. **Chong, Sandberg & Teixeira**, *A tutorial introduction to security and privacy for CPS*, ECC
   2019 — start here; risk-based framing, attack scenarios, impact and likelihood.
2. **Dibaji, Pirani, Flamholz, Annaswamy, Johansson & Chakrabortty**, *A systems and control
   perspective of CPS security*, Annual Reviews in Control 47:394–411, 2019
   ([PDF](https://dspace.mit.edu/server/api/core/bitstreams/9935e20d-d1eb-4a9a-999f-c8bd260c905d/content))
   — the broadest map.
3. **Sandberg, Gupta & Johansson**, *Secure networked control systems*, Annual Review of Control,
   Robotics, and Autonomous Systems 5:445–464, 2022
   ([PDF](https://people.kth.se/~kallej/papers/secure_arcras22sand.pdf)) — attack space and
   adversarial resource allocation.
4. ***Quantifying security for networked control systems: a review*** (2025),
   [arXiv:2510.18645](https://arxiv.org/pdf/2510.18645) — current state of security metrics,
   including the security index.

### 18.5 What this guide deliberately does not claim

Stated plainly so the scope is not overread:

- Linear, time-invariant, discrete-time plants (with continuous-time noted via Chong et al.).
- **Sensor** attacks only; actuators appear only in passing.
- Attack support **fixed** over the estimation window.
- §1–14 are **noise-free**; noise enters only in §15–16 and only for detection.
- A single **centralised** estimator; nothing distributed.
- **Integrity**, not confidentiality or availability.
- **Feasibility of attack**, not consequence — no impact or risk model.

Anything outside those brackets needs a source from §18.3, not an extrapolation from `d`.

---

## 19. Mathematical foundations, assumptions and limitations — method by method

Everything above, restated as a systematic audit. Each entry gives the identity or theorem the
method actually rests on, what it silently assumes, where it breaks, and what it costs. Read this
before trusting any number produced by any of them.

### 19.0 Four foundations everything inherits

**(F1) Cayley–Hamilton fixes the horizon.** `A^n` is a linear combination of `I, …, A^{n-1}`, so
`supp(CA^t z) ⊆ supp(Cz) ∪ ⋯ ∪ supp(CA^{n-1}z)` for every `t ≥ n`. The union in Proposition 2
therefore stops growing at `T = n`. *Consequence:* `T > n` is never useful and always costs
conditioning. *Assumption:* time-invariance. With time-varying `A(t)` the argument fails and the
horizon must be re-derived.

**(F2) Injectivity of the measurement map gives the factor of two.** Two states `x_a ≠ x_b` are
confusable under `q`-sparse attacks iff `Φ(x_a − x_b)` can be split into two sets of size `≤ q`.
Hence `d > 2q`. *Assumption:* the attack magnitude is unbounded and the support is fixed over the
window. Bound the magnitude and this is no longer tight; let the support move faster than the window
and it is meaningless.

**(F3) Joint kernels are `A`-invariant, so the minimiser is an eigenvector.** If `c_iA^k z = 0` for
`k < n` then by (F1) for all `k`, so `Az ∈ ker(O_i)`. A nonzero invariant subspace contains an
eigenvector `v`, and `supp(Φv) = supp(Cv)` because `c_iA^k v = λ^k c_i v`. This is what turns an
exponential search over sensor subsets into at most `n` eigenspace problems. *Assumption:* none on
`A`. *Limitation:* for a derogatory eigenvalue "the eigenvector" is not unique and the inner problem
is itself a min-support problem.

**(F4) `d` is a spark, hence NP-hard.** `d = min_{z≠0} ‖Φz‖₀` (block-wise) equals `spark(N)` for any
`N` with `ker N = range Φ`; computing spark is NP-hard (Tillmann & Pfetsch 2014). *Consequence:* every
exact method is exponential in the worst case; the differences are constants and pruning, not
complexity class — except where structure (non-derogatory `A`, bounded geometric multiplicity,
bounded matching deficiency) removes the hardness.

**Invariances.** `d` is invariant under state similarity `(A,C) → (TAT^{-1}, CT^{-1})` and under
per-sensor row scaling `c_i → α_i c_i`, `α_i ≠ 0`. It is **not** invariant under mixing sensor rows:
`C → MC` with `M` non-diagonal changes the problem, because the sensor blocks are the unit of
sparsity.

---

### 19.1 Problem 1 — computing `d`

**Exhaustive enumeration** (§5.1, `sparse_observability_index(sys,'enumerate')`)

- *Foundation.* Proposition 2 read literally: `d = min{|K| : ∩_{i∉K} ker O_i ≠ 0}`.
- *Assumes.* Nothing beyond the model. This is the ground truth.
- *Limits.* `Σ_{k≤d} C(p,k)` rank tests, each `O(pn³)`; unusable past `p ≈ 20`. Reports no witness
  unless instrumented. Gives no margin.
- *Fails when.* `p` is large. Never fails silently.

**Null-space branch and bound** (§5.2, `…,'search'`)

- *Foundation.* Kernels compose: `N_{S∪{i}} = N_S ∩ ker O_i`. Ranks do not compose, which is the
  entire difference. Soundness of the bound: the optimal `z*` is reachable along the branch that
  includes every sensor blind to it, where the running cost never exceeds `d`.
- *Assumes.* Nothing.
- *Limits.* Same worst case as enumeration. The dimension-1 shortcut is exact only because that
  subtree contains only multiples of one vector.
- *Fails when.* `p` large *and* `d` large (the bound has little to bite on). Returns the witness and a
  margin, which the rank sweep does not.

**Modal reduction** (§5.3, `…,'modal'`, the default)

- *Foundation.* (F3): `d = min_λ min{|supp(Cv)| : 0 ≠ v ∈ ker(A−λI)}`.
- *Assumes.* A numerically reliable eigendecomposition **and correct eigenvalue clustering**. A
  defective eigenvalue of multiplicity `m` is computed with error `~ε^{1/m}`, so clustering must use
  a generous tolerance (`1e-6` relative, not `1e-12`).
- *Limits.* Polynomial only when every geometric multiplicity is 1. For a derogatory eigenvalue the
  inner problem is the cospark of a `p×m` matrix — exactly where the NP-hardness lives
  (Mao–Mitra–Sundaram–Tabuada 2021).
- *Fails when.* Clustering is wrong. **Clustering too tightly splits an eigenspace and overestimates
  `d`** — i.e. it reports the system as *safer* than it is. This is the dangerous failure direction
  and the reason the default tolerance is loose.

**Naive per-eigenvector evaluation** (Lemma 1 taken literally)

- *Foundation.* Fawzi et al. Lemma 1, valid under "`n` eigenvalues of distinct magnitude".
- *Assumes.* Far more than stated in most retellings. The published hypothesis is distinct
  *magnitudes* (the proof needs a strictly dominant mode); a Vandermonde argument weakens it to
  distinct *eigenvalues*; (F3) removes it entirely — but only if you minimise *over the eigenspace*.
- *Limits.* Evaluating `|supp(Cv)|` on whatever basis `eig()` returns is **wrong for derogatory `A`**,
  and wrong in the unsafe direction (it over-reports `d`). Verified: 30/30 random derogatory systems
  wrong, 30/30 defective-but-not-derogatory systems right.
- *Fails when.* Some `dim ker(A−λI) > 1`. Check with `is_derogatory`.

**Mode–sensor bipartite graph** (§5.6a, `mode_sensor_graph`)

- *Foundation.* `supp(Φv_j) = supp(Cv_j)`, so `d` = minimum degree on the mode side.
- *Assumes.* `A` not derogatory; numerical eigenvectors.
- *Limits.* For derogatory `A` it returns an **upper bound only** (flagged by `exact=False`). It
  describes this numerical `(A,C)`, not its zero pattern.
- *Value beyond the number.* The sorted degree sequence is the vulnerability ladder — what breaks
  first, second, third — and it names the physical mode to instrument.

**Structural / graph-theoretic** (§5.6b)

- *Foundation.* Genericity: replace entries by free parameters and compute the generic answer via
  matchings (Gracy–Milošević–Sandberg) or min-cut with costly nodes (Hendrickx et al., exact and
  polynomial in the full-measurement case).
- *Assumes.* Parameters in general position.
- *Limits.* Optimistic exactly where the interesting degeneracies live — symmetry, identical
  subsystems, repeated eigenvalues. A structural answer is a statement about almost all systems in
  the zero pattern, not about yours.

**MILP** (§5.4)

- *Foundation.* `min Σb_i` with indicator constraints `b_i = 0 ⟹ O_i z = 0`, normalised by `z_j = 1`
  over `j = 1…n` (any nonzero `z` scales so some coordinate is 1; support is scale-invariant).
- *Assumes.* A solver with native indicator constraints.
- *Limits.* **Big-M is not a safe substitute**: it requires bounding `‖z‖` and can silently cut off
  the optimum. Weights are free, which makes this the natural home for cheapest-attack questions.

**SMT / conflict-driven search** (§5.5)

- *Foundation.* Satisfiability modulo a linear-arithmetic theory; on an infeasible sensor set the
  solver extracts an UNSAT core and blocks every superset at once — strictly stronger than pruning
  one subtree.
- *Limits.* Still exponential worst case; performance is instance-dependent and hard to predict.

**Certified lower bound from disjoint observable groups** (§5.7, `lower_bound_disjoint_groups`)

- *Foundation.* If `Γ_1,…,Γ_m` are disjoint and each alone makes `(A,C_Γ)` observable, every `z ≠ 0`
  is seen by ≥1 sensor in each, so `d ≥ m`.
- *Assumes.* Nothing. Always valid.
- *Limits.* Greedy partitioning, so generally loose. Its purpose is to *certify optimality* when it
  meets an upper bound, letting the search stop early. Not found stated in this literature — verify
  before citing.

**Greedy upper bound** (§5.8, `upper_bound_greedy`)

- *Foundation.* Any witness gives a globally valid `d ≤ |supp(Φz)|`.
- *Limits.* Heuristic; a greedy sequence of deletions need not find a minimum destructive set.
  Cannot certify anything on its own.

**Generic answer** (§5.10, `generic_index`)

- *Foundation.* Proposition 3: for almost all `(A,C)`, `d = p`, `q_max = ⌈p/2 − 1⌉`.
- *Assumes.* Your model has no exact structure. Check first: shared or duplicated rows, decoupled
  subsystems, exact symmetry, integrators, zero patterns.
- *Limits.* Says nothing about *your* system if it has any of those — which, if you are asking the
  question at all, it probably does.

---

### 19.2 Problem 2 — identification

**Rank-based subset search** (§13.1, `identify_by_subset`)

- *Foundation.* Consistency of the complement: `rank([Φ_{K^c} ∣ y_{K^c}]) = rank(Φ_{K^c})`.
- *Assumes.* Exact arithmetic consistency (noise-free); correct window length; fixed support.
- *Limits.* `Σ_{k≤q} C(p,k)` solves. Returns one minimiser plus a tie count. **`ties = 1` is not a
  correctness certificate** — beyond `q_max` the wrong support is routinely the unique minimiser.

**Syndrome decoding** (§13.2, `identify_by_syndrome`)

- *Foundation.* `P` spanning the left null space of `Φ` gives `s = Py = Pe`: the state is projected
  out and identification becomes sparse recovery, `min ‖e‖₀ s.t. Pe = s`.
- *Assumes.* The same consistency notion; a well-conditioned parity basis (computed by SVD on a
  scaled `Φ`).
- *Limits.* Mathematically equivalent to the subset test — the value is the *formulation*, which is
  what convex relaxations, MILP and SMT all consume, and which links to classical parity-space FDI.

**Consistency graph / maximum clique** (§13.3, `identify_by_consistency_graph`)

- *Foundation.* Honest sensors are pairwise consistent, hence form a clique.
- *Assumes.* Nothing extra, **but pairwise consistency is necessary and not sufficient** — three
  sensors can be pairwise compatible with no state explaining all three. Every clique must be
  re-verified jointly, which the implementation does.
- *Limits.* Max clique is NP-hard. Its real value is diagnostic structure (isolated or low-degree
  vertices are immediate suspects) and graceful degradation under noise if the pairwise test is
  thresholded.

**What none of them can do.** Only the **effective support** is recoverable. A compromised sensor
that reports truthfully is identical in the data to an honest one, so `K̂ ⊆ K_true` always, with
equality only if every compromised sensor lied.

---

### 19.3 Problem 3 — reconstruction

**Least squares on a fixed support** (§14.1, `reconstruct_on_support`)

- *Foundation.* `x̂ = Φ_{K^c}^† y_{K^c}`, well posed because `|K| < d` guarantees `(A,C_{K^c})`
  observable — the removal definition of `d`.
- *Assumes.* The support is correct.
- *Limits.* If the support is wrong the estimate is silently wrong. `O(pn²T)`.

**`ℓ0` decoder** (§14, `l0_decode`)

- *Foundation.* `argmin_x |rowsupp(Y − Φx)|`; Proposition 5 — optimal, corrects `q` whenever any
  decoder does. This is why `d` is an information-theoretic limit, not an estimator artefact.
- *Limits.* Combinatorial. Guaranteed only for `q < d/2`; beyond that it returns a unique, confident,
  wrong answer.

**`ℓ1/ℓr` convex decoder** (§7, `l1_decode`)

- *Foundation.* Proposition 6: succeeds iff for all `|K| = q` and all `G = Φz`, `z ≠ 0`,
  `Σ_{i∈K}‖G_i‖_r < Σ_{i∉K}‖G_i‖_r` — a null-space property.
- *Assumes.* Its **own** threshold `q₁ ≤ q_max`, which can be strictly smaller. Passing the `d` test
  does not imply this decoder works.
- *Limits.* `r = 1` is an LP; `r = 2` (the usual block form) is an SOCP and needs a conic solver.
  Advantage: continuous degradation under noise, no discrete decision.

**Observer forms** (§14.2)

- *Foundation.* Event-triggered projection, projected gradient, SMT, and multi-observers.
- *The multi-observer caveat.* A bank has `C(p,q)` members; the **state-sharing multi-observer**
  (Chong et al.) collapses it into one observer whose state dimension is independent of the number
  of observers. That changes the practicality, not the `q < d/2` threshold.

---

### 19.4 Problem 0 — detection

**Deterministic test** (§15.1, `detect_exact`)

- *Foundation.* Undetectable ⟺ `y = Φx'` for some `x'` ⟺ some `q`-sparse nonzero `Φz` ⟺ `q ≥ d`.
- *Assumes.* Noise-free.
- *Limits.* Exact, and exactly bounded: catches everything with `q < d`, nothing with `q ≥ d`.

**Stateless χ²** (§15.2, `Chi2Detector`)

- *Foundation.* `g(k) = r(k)ᵀΣ⁻¹r(k) ~ χ²(p)` under `H₀`.
- *Assumes.* Converged filter, correct `Q` and `R`, Gaussian and independent innovations. All three
  are usually false in practice, forcing the threshold up — and every raised threshold is room for a
  stealthy attacker.
- *Limits.* Memoryless: a bias inside the noise envelope is never detected however long it persists.

**Stateful CUSUM / EWMA / GLR** (§15.2)

- *Foundation.* Accumulate evidence: `S(k) = max(0, S(k−1) + z(k) − δ)`.
- *Assumes.* `δ` must exceed `E[z]` under `H₀` — for `z = |r|` with `r ~ N(0,σ)` that is
  `σ√(2/π) ≈ 0.8σ` — or the statistic climbs with no attack at all.
- *Limits.* Bounds the *rate* of bias injection, not the existence of stealthy attacks. Empirically
  much stronger than χ² on slow drift (Urbina et al. 2016; reproduced in the toolbox: 16 alarms vs 3
  on a 1.5σ bias with both calibrated to zero false alarms).

**Set-membership / interval**

- *Foundation.* Flag when the intersection of measurement-consistent sets is empty.
- *Assumes.* A correct **bound** on noise rather than a distribution.
- *Limits.* Conservative if the bound is loose; unsound if it is violated.

**Per-sensor detectability** (§15.3, `redundancy_audit`)

- *Foundation.* Sensor `i` is checkable iff some parity vector is nonzero on block `i` — available
  spatially iff `(A,C_{−i})` is observable, temporally iff `rank(O_i) < T`.
- *Limits.* Deterministic: tells you whether a check *exists*, not how powerful it is under noise.
  Temporal checks catch only dynamics-violating attacks. Not found stated in this form in the
  literature — verify before citing.

---

### 19.5 The detect–isolate–exclude architecture (§16)

- *Foundation.* FDIR; RAIM/FDE; power-system bad-data processing.
- *Assumes, usually without saying so,* that detection and exclusion share one criterion. They do
  not: isolation needs residual redundancy on block `i`; continuation needs `(A,C_{−i})` observable.
- *Limits.* (i) prediction substitution diverges on unstable modes — the same modes on which stealthy
  attacks are unbounded; (ii) it makes the filter self-confirming, since the innovation on a
  substituted channel is zero by construction; (iii) exclusion is an attack surface — an adversary
  can trip the detector to force self-inflicted denial of estimation; (iv) each exclusion shrinks `d`
  for the remaining suite.

---

### 19.6 Cross-cutting assumptions and numerical limits

Inherited by **everything** above:

| assumption | what breaks without it |
|---|---|
| linear, time-invariant | (F1) and the whole kernel formulation |
| discrete time, known window `T = n` | thresholds are stated per window |
| sensor attacks only | actuators need the Rosenbrock pencil and invariant zeros |
| attack support fixed over the window | a faster-moving support invalidates every threshold |
| unbounded attack magnitude | bounding it makes `d` conservative, not wrong |
| noise-free (§1–14) | `d` is exact-geometry; noise turns equalities into thresholds |
| centralised estimator | distributed settings add graph-connectivity conditions |
| integrity only | says nothing about confidentiality or availability |
| feasibility, not consequence | `d` is a likelihood-side measure; risk needs an impact model |

Numerical limits:

- **Never form `[c_i; c_iA; …]` explicitly.** Rescale `A → A/‖A‖₂` and replace each `O_i` by an
  orthonormal row-space basis (Arnoldi). Then all singular values lie in `[0,1]` and the thresholded
  quantities are principal angles.
- **`d` is discontinuous** in `(A,C)`: a generic perturbation raises it to `p`. Any `d < p` asserts an
  exact structural coincidence, so report the margin with it. A tiny margin means "`d = p`, but the
  system is nearly `d`-critical", which is usually the more actionable statement.
- **The dangerous failure direction is over-reporting `d`.** Tight eigenvalue clustering, naive
  eigenvector evaluation, and structural genericity all err towards declaring the system *safer* than
  it is. Prefer the conservative setting in every tolerance.

---

## 20. The `secest` toolbox

Everything in this guide is implemented in the accompanying Python package, structured after
libraries like `ahrs`: pure NumPy core, SciPy optional, one module per problem, 23 tests.

```python
import secest
report = secest.analyse(secest.examples.modal_example())
```

| guide section | API |
|---|---|
| §5.1 / 5.2 / 5.3 | `sparse_observability_index(sys, 'enumerate'|'search'|'modal')` |
| §5.6a | `mode_sensor_graph(sys)` — degrees, ladder, `exact` flag |
| §5.7 / 5.8 | `lower_bound_disjoint_groups`, `upper_bound_greedy` |
| §5.10 | `generic_index(p)` |
| §6 | `Resilience.regime(q)`, `q_max_from_d` |
| §6 (defence) | `sensor_criticality` — bottleneck / critical / redundant |
| §8 | `min_weight_witness(sys, w)` — cheapest rather than smallest attack |
| §13.1 / 13.2 / 13.3 | `identify_by_subset`, `identify_by_syndrome`, `identify_by_consistency_graph` |
| §14.1 / §14 / §7 | `reconstruct_on_support`, `l0_decode`, `l1_decode` |
| §15.1 / 15.2 / 15.3 | `detect_exact`, `Chi2Detector`, `CusumDetector`, `EwmaDetector`, `redundancy_audit` |
| §17 scenarios | `attacks.random_attack`, `stealthy_attack`, `ambiguous_attack`, `ramp_attack` |
| §18.5 | `secest.LIMITATIONS` |
| §19.0 (F3 check) | `is_derogatory(A)` |

Verified output on `examples.modal_example()` (`n = 4`, `p = 8`):

```
d = 5  q_max = 2  critical sensors [0,2,3,4,6]  critical mode -0.5  margin 1.0
work: enumerate 185 subsets | search 9 nodes | modal 4 inner nodes
bounds 4 <= d <= 8       vulnerability ladder (5,6,6,8)     generic would be d = 8
q=2 correctable · q=3,4 detectable only · q>=5 stealthy
```

and the four scenarios of `examples/demo.py` reproduce §17 exactly, including the silent failure:
at `q = 3` the decoder returns support `[4,6]` when the truth was `[0,2,3]`, with `ties = 1` and a
`trustworthy` flag reading `True` — because that flag tests the *recovered* cardinality, not the real
one. Nothing online reveals an over-budget attack. Only `d`, computed offline, can.

---

## 21. References

**Primary**

- H. Fawzi, P. Tabuada, S. Diggavi, *Secure estimation and control for cyber-physical systems under
  adversarial attacks*, IEEE TAC 59(6):1454–1467, 2014. [arXiv:1205.5073](https://arxiv.org/abs/1205.5073)

**Sparse observability and its complexity**

- Y. Shoukry, P. Tabuada, *Event-triggered state observers for sparse sensor noise/attacks*,
  IEEE TAC 61(8), 2016 — the name "sparse observability".
- Y. Mao, A. Mitra, S. Sundaram, P. Tabuada, *On the computational complexity of the secure
  state-reconstruction problem*, Automatica, 2021. [arXiv:2101.01827](https://arxiv.org/abs/2101.01827)
  — eigenvalue observability; NP-hardness for derogatory `A`.
- A. M. Tillmann, M. E. Pfetsch, *The computational complexity of the restricted isometry property,
  the nullspace property, and related concepts*, IEEE Trans. Inf. Theory 60(2), 2014 — spark is
  NP-hard.
- Y. Zhang, Y. Xia, K. Liu, *Observability robustness under sensor failures: a computational
  perspective*, IEEE TAC, 2023. [arXiv:1812.07745](https://arxiv.org/abs/1812.07745) — minimum
  destructive removal, weighted version, polynomial cases.

**Vulnerability / security index**

- H. Sandberg, A. Teixeira, K. H. Johansson, *On security indices for state estimators in power
  networks*, SCS Workshop, 2010 — origin of the term.
- M. S. Chong, M. Kuijper, *Vulnerability of linear systems against sensor attacks — a system's
  security index*, MTNS 2016. [arXiv:1602.06594](https://arxiv.org/abs/1602.06594)
- K. C. Sou, H. Sandberg, K. H. Johansson, *Computing critical k-tuples in power networks*,
  IEEE Trans. Power Systems 27(3), 2012 — MILP formulation.
- J. M. Hendrickx, K. H. Johansson, R. Jungers, H. Sandberg, K. C. Sou, *Efficient computations of a
  security index for false data attacks in power networks*, IEEE TAC, 2014.
  [arXiv:1204.6174](https://arxiv.org/pdf/1204.6174) — exact min-cut algorithm in the
  full-measurement case.
- F. Pasqualetti, F. Dörfler, F. Bullo, *Attack detection and identification in cyber-physical
  systems*, IEEE TAC 58(11), 2013 — detectability vs identifiability, the factor of two.
- S. Gracy, J. Milošević, H. Sandberg, *Security index based on perfectly undetectable attacks:
  graph-theoretic conditions*, Automatica 134:109925, 2021.
- J. Milošević, A. Teixeira, K. H. Johansson, H. Sandberg, *Actuator security indices based on
  perfect undetectability*, IEEE TAC 65(9), 2020 — computation, robustness, sensor placement.

**Algorithms and estimators**

- Y. Shoukry et al., *Secure state estimation for cyber-physical systems under sensor attacks: a
  satisfiability modulo theory approach*, IEEE TAC, 2017.
- M. S. Chong, M. Wakaiki, J. P. Hespanha, *Observability of linear systems under adversarial
  attacks*, ACC 2015.
- Y. Shoukry, P. Tabuada, *Secure state estimation: optimal guarantees against sensor attacks in the
  presence of noise*, ISIT 2015. [arXiv:1504.05566](https://arxiv.org/pdf/1504.05566)
- P. Mishra, Y. Shoukry, N. Karamchandani, S. Diggavi, J. Hespanha, *Secure state estimation against
  sensor attacks in the presence of noise*, IEEE TCNS, 2017.
  [arXiv:1510.02462](https://arxiv.org/pdf/1510.02462)
- *Optimal resilient sensor placement problem for secure state estimation*, Automatica 160, 2023.

**Detection, residual testing and stealthy attacks (§15–16)**

- R. K. Mehra, J. Peschon, *An innovations approach to fault detection and diagnosis in dynamic
  systems*, Automatica 7(5), 1971 — the original innovation-based detector.
- A. S. Willsky, *A survey of design methods for failure detection in dynamic systems*, Automatica
  12(6), 1976; A. S. Willsky, H. L. Jones, *A generalized likelihood ratio approach to the detection
  and estimation of jumps in linear systems*, IEEE TAC 21(1), 1976 — χ², GLR, bank-of-filters.
- A. Abur, A. Gómez Expósito, *Power System State Estimation: Theory and Implementation*, 2004 —
  χ² bad-data detection, largest normalized residual, **critical measurements have zero residual**,
  critical sets are indistinguishable. The source of the blind spot in §15.3.
- Y. Mo, B. Sinopoli, *False data injection attacks in control systems*, 1st Workshop on Secure
  Control Systems, 2010.
  [PDF](https://ptolemy.berkeley.edu/projects/truststc/conferences/10/CPSWeek/papers/scs1_paper_7.pdf)
  — stealthy FDI against Kalman + χ²; perfectly attackable iff `A` has an unstable eigenvalue; also
  the origin of physical watermarking.
- A. Cárdenas et al., *Attacks against process control systems: risk assessment, detection, and
  response*, ASIACCS 2011 — the physics-based detection programme.
- A. Teixeira, I. Shames, H. Sandberg, K. H. Johansson, *A secure control framework for
  resource-limited adversaries*, Automatica 51:135–148, 2015.
  [arXiv:1212.0226](https://arxiv.org/abs/1212.0226) — the attack space (model knowledge /
  disclosure / disruption); DoS, replay, zero-dynamics, bias-injection, covert attacks.
- D. Urbina, J. Giraldo, A. Cárdenas, N. O. Tippenhauer et al., *Limiting the impact of stealthy
  attacks on industrial control systems*, ACM CCS 2016.
  [PDF](https://users.soe.ucsc.edu/~alacarde/papers/ccs16.pdf) — stateful (CUSUM/EWMA) beats
  stateless χ²; **impact of undetected attacks vs false-alarm rate** as the correct metric.
- Y. Bai, V. Gupta, F. Pasqualetti, *On Kalman filtering with compromised sensors: attack
  stealthiness and performance bounds*, IEEE TAC, 2017; and *Data-injection attacks in stochastic
  control systems: detectability and performance tradeoffs*, Automatica, 2017 — ε-stealthiness and
  the largest inducible error, **independent of the detection algorithm**.
- C. Murguia, J. Ruths, *Characterization of model-based detectors for CPS sensor faults/attacks*,
  [arXiv:1710.04407](https://arxiv.org/pdf/1710.04407) — reachable sets of hidden attacks; the
  formal basis for the impact-bound extension (§16.6, item 1).
- *Memoryless cumulative sign detector for stealthy CPS sensor attacks*,
  [arXiv:2005.07821](https://arxiv.org/pdf/2005.07821); residual-skewness analysis, EURASIP JWCN
  2019 — shape-of-residual tests beyond magnitude.
- GNSS RAIM / Fault Detection and Exclusion: 5 satellites to detect, 6 to exclude; unavailability
  declared rather than degraded output.
  [Survey](https://www.frontiersin.org/journals/physics/articles/10.3389/fphy.2025.1567301/full)

**Chong and co-authors (§18.2)**

- M. S. Chong, M. Wakaiki, J. P. Hespanha, *Observability of linear systems under adversarial
  attacks*, ACC 2015.
  [PDF](https://web.ece.ucsb.edu/~hespanha/published/19_observability-adversarial-acc-submit-revised.pdf)
- M. S. Chong, M. Kuijper, *Vulnerability of linear systems against sensor attacks — a system's
  security index*, MTNS 2016. [arXiv:1602.06594](https://arxiv.org/abs/1602.06594)
- M. S. Chong, H. Sandberg, J. P. Hespanha, *Linear system security — detection and correction of
  adversarial sensor attacks in the noise-free case*.
  [arXiv:1711.05400](https://arxiv.org/pdf/1711.05400); and *Attack correction for noise-free linear
  systems subject to sensor attacks*.
- M. S. Chong et al., *A secure state estimation algorithm for nonlinear systems under sensor
  attacks*, CDC. [arXiv:2008.12697](https://arxiv.org/pdf/2008.12697)
- M. S. Chong, H. Sandberg, A. Teixeira, *A tutorial introduction to security and privacy for
  cyber-physical systems*, ECC 2019, pp. 968–978.
  [PDF](https://www.andre-teixeira.eu/papers/chongsandbergteixeira_ECC2019.pdf)
- State-sharing multi-observers for nonlinear systems (bank of observers with state dimension
  independent of the number of observers) — see §14.2 and the TU/e research portal.

**Surveys (§18.4)**

- S. M. Dibaji, M. Pirani, D. B. Flamholz, A. M. Annaswamy, K. H. Johansson, A. Chakrabortty,
  *A systems and control perspective of CPS security*, Annual Reviews in Control 47:394–411, 2019.
  [PDF](https://dspace.mit.edu/server/api/core/bitstreams/9935e20d-d1eb-4a9a-999f-c8bd260c905d/content)
- H. Sandberg, V. Gupta, K. H. Johansson, *Secure networked control systems*, Annual Review of
  Control, Robotics, and Autonomous Systems 5:445–464, 2022.
  [PDF](https://people.kth.se/~kallej/papers/secure_arcras22sand.pdf)
- *Quantifying security for networked control systems: a review*, 2025.
  [arXiv:2510.18645](https://arxiv.org/pdf/2510.18645)
- *Quantifying impact on safety from cyber-attacks on cyber-physical systems*.
  [arXiv:2211.12196](https://arxiv.org/pdf/2211.12196)
- *Learning-based attacks in cyber-physical systems*.
  [arXiv:1809.06023](https://arxiv.org/pdf/1809.06023)
