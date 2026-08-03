# Residual-based detection with observability-aware exclusion — assessment

Evaluating the proposed scheme: *Kalman innovation tests to detect attacks → isolate the offending
sensor → exclude it if the remaining suite stays observable, otherwise substitute the prediction →
statistical tests (CUSUM-type) for gradual attacks.*

Short verdict: **the architecture is standard and correct as engineering, but it answers a different
threat model from the one `d` describes, and it has one structural flaw that is worth fixing before
anything else — the fallback branch triggers precisely where residual-based detection has the least
power.** The interesting research content is not the scheme itself but what you attach to it.

---

## 1. Yes, it is in the literature — in four separate literatures

Your scheme is the intersection of four traditions that rarely cite each other.

**Classical fault detection (1970s–).** Innovation-based detection with a `χ²` test on the normalized
residual is the textbook detector (Mehra & Peschon 1971; Willsky's 1976 survey). Isolation via a bank
of filters (multiple-model adaptive estimation) or generalized likelihood ratio tests. Measurement
rejection by innovation gating is standard in target tracking. Your D-I-E pipeline is the FDIR
pattern.

**Aviation / GNSS integrity monitoring.** RAIM with Fault Detection and Exclusion is *literally* your
scheme, fielded for decades: consistency check on redundant pseudoranges, identify the faulty
satellite, exclude it, recompute. It also already contains your observability guard, in counting
form — a single-constellation receiver needs **5 satellites to detect a fault and 6 to exclude one**.
That gap between "detect" and "exclude" is exactly the `q < d` versus `q < d/2` gap in the
Fawzi framework, expressed as a redundancy count. And when redundancy is insufficient, RAIM does not
substitute a prediction — it **declares the solution unavailable**, which is a deliberate and, I
think, better design choice than yours (see §4).

**Power system state estimation.** `χ²` bad-data detection, largest-normalized-residual
identification, measurement rejection, re-estimation. This literature also contains the sharpest
objection to your scheme — see §3.

**CPS security (2010–).** The modern analysis of exactly this detector against a strategic adversary:

- Mo & Sinopoli (2010), *False data injection attacks in control systems* — stealthy FDI against a
  Kalman filter with a `χ²` detector; the system is "perfectly attackable" iff `A` has an unstable
  eigenvalue.
- Teixeira, Shames, Sandberg & Johansson (Automatica 2015), *A secure control framework for
  resource-limited adversaries* — the attack space (model knowledge / disclosure / disruption
  resources) that tells you which attacks your detector can and cannot see: DoS, replay,
  zero-dynamics, bias injection, covert.
- Urbina, Giraldo, Cárdenas et al. (CCS 2016), *Limiting the impact of stealthy attacks on ICS* —
  the empirical case for your point 4: **stateful tests (CUSUM, EWMA) strictly outperform stateless
  `χ²`**, and the right figure of merit is *impact of undetected attacks versus false-alarm rate*,
  not detection probability.
- Bai, Gupta & Pasqualetti (IEEE TAC 2017), *On Kalman filtering with compromised sensors: attack
  stealthiness and performance bounds* — ε-stealthiness, and the largest estimation error an attacker
  can induce at a given stealthiness level, **independent of which detection algorithm you use**.

So: not novel as an architecture. That is not a criticism — it is the right architecture. It just
means the contribution has to be elsewhere.

---

## 2. It answers a different threat model from `d`

This is the first thing to be clear about, because the two are often presented as competitors.

| | residual/`χ²` detection | the `d` framework |
|---|---|---|
| attacker | injects something *statistically inconsistent* | injects something *perfectly consistent* |
| noise | central to the model | absent; worst case |
| magnitude | implicitly bounded by detectability | unbounded and arbitrary |
| guarantee | probabilistic, per-window | deterministic, worst case |
| catches | faults, drift, naive or greedy injection | nothing that a smart attacker does not have to reveal |

The interface between them is exact. An attack of the form `e = Φz` produces measurements identical
to those of the state `x + z`. The innovation sequence is then statistically *indistinguishable*
from nominal — not merely small, identical in distribution. Such an attack exists as soon as
`q ≥ d`. So:

> **The power ceiling of any residual test is `q < d`.** Above it, no detector of any kind works;
> this is a property of the data, not of the test. Your detector cannot exceed the bound that the
> offline `d` analysis computes.

Below the ceiling, the attacker is not helpless either. The gradual attacks you want to catch are
exactly the ones studied under ε-stealthiness: keep each innovation within the noise envelope and
accumulate bias over time. Bai–Gupta–Pasqualetti quantify the trade — for a stealthiness budget ε,
there is a maximum induced MSE — and Mo–Sinopoli show that with an unstable eigenvalue the induced
error can be made unbounded while remaining undetected. CUSUM narrows this but does not close it;
it converts "arbitrarily large bias, arbitrarily slowly" into "bounded rate", which is a real gain
but a quantitative one.

**Consequence for how to present the scheme:** it is a filter for faults, noise-model violations, and
unsophisticated attacks. It is not a substitute for the `q < d/2` design condition; it is what you
run *inside* that condition to avoid paying for the combinatorial decoder every cycle.

---

## 3. The structural flaw: the fallback triggers where detection is blind

This is the objection I would raise first, and it comes from the power-systems literature.

> **Classical result (static WLS estimation).** A *critical measurement* — one whose removal makes
> the system unobservable — has **identically zero residual**. Bad data in a critical measurement is
> undetectable by residual analysis. Moreover, all measurements of a *critical set* have equal
> normalized residuals, so they cannot be distinguished from one another either.

Your branch 3 — "removing it violates observability, so substitute the prediction" — is precisely the
critical-measurement branch. In the static setting that branch is **unreachable**: you could never
have detected the attack on such a sensor in the first place. The fallback is designed for the case
where the detector is structurally blind.

In the dynamic Kalman setting it is not quite that stark, and the refinement is worth stating
carefully, because it also tells you the right criterion to use.

Detection power for sensor `i` comes from parity vectors — left null vectors `v` of the stacked
`Φ`, i.e. `Σ_j v_j' O_j = 0` — that are nonzero on sensor `i`'s block. There are two sources:

- **Spatial redundancy.** Other sensors see the directions `i` sees. Available in full iff
  `rowspace(Φ_{−i}) = R^n`, i.e. iff `(A, C_{−i})` is observable — i.e. iff `i` is *not* critical.
- **Temporal redundancy.** Sensor `i`'s own time series is over-determined by the dynamics: if
  `rank(O_i) < T` there exist `v_i ≠ 0` with `v_i' O_i = 0`, a self-consistency check inside one
  sensor. This is what saves you in the dynamic case — but note it only catches attacks that
  *violate the dynamics*. An attacker who injects `e_i(t) = c_i A^t z` passes every temporal check by
  construction.

So the corrected picture:

| sensor `i` | can you detect an attack on it? | can you exclude it? |
|---|---|---|
| not critical (`(A,C_{−i})` observable) | yes, spatial redundancy | yes |
| critical, `rank(O_i) < T` | only dynamics-violating attacks | **no** |
| critical, `rank(O_i) = T` | **no** | **no** |

**You are using one test for two different questions.** "Is `(A, C_{−i})` observable?" answers *can I
keep estimating after excluding `i`* — that is the right criterion for the exclusion step. It is the
wrong criterion for the detection/isolation step, which needs residual redundancy on block `i`. Split
them explicitly and compute both offline.

---

## 4. "Substitute the prediction" is only safe for stable modes, and it blinds you

Three problems with that branch, in increasing order of severity.

**(a) The covariance may diverge.** Dropping a measurement is mathematically `R_i → ∞`; on the
directions you lose, the error covariance propagates as `P⁺ = A P A' + Q` with no correction.
Bounded only if those modes are stable. Integrators and marginally stable modes are ubiquitous in
practice, and there the estimate degrades without bound.

**(b) The failure modes coincide.** Mo & Sinopoli: a system is perfectly attackable iff `A` has an
unstable eigenvalue. So the modes where prediction-substitution diverges are the *same* modes where
stealthy attacks do the most damage. The fallback is weakest exactly where it is most needed.

**(c) It makes the filter self-confirming.** Once you feed the prediction back in as if it were a
measurement, the innovation on that channel is zero by construction. The detector now reports
health on a channel it is no longer watching. If you do this, you must simultaneously remove that
channel from the detector and mark the estimate as degraded — otherwise you have manufactured a
false sense of integrity.

**Better alternatives, in order of preference:**

1. **Declare unavailability**, as RAIM does. Return "estimate not trustworthy" rather than a
   confident wrong number. Downstream controllers can be designed for this.
2. **Inflate `R_i` rather than dropping**, propagate covariance honestly, and expose the growing
   uncertainty as an *integrity level* — the maximum estimation error consistent with all undetected
   hypotheses. This is the number a supervisor should consume, and it is the aviation convention.
3. **Time-budget the fallback.** Open-loop prediction is acceptable for a bounded horizon computed
   from the unstable-mode growth rate and the tolerable error. Compute that horizon offline; when it
   expires, escalate.

---

## 5. Exclusion is itself an attack surface

If the policy is "trip the detector → exclude the sensor", then an attacker who merely wants to
*blind* you does not need a stealthy attack at all. Perturb sensors enough to trip the detector,
one at a time, and let your own policy remove them. Drive the system into the fallback branch on
the critical set and you have denial of estimation at a fraction of the cost of a stealthy attack.
**The response mechanism becomes the vulnerability.**

Two compounding effects:

- **Resilience decays with each exclusion.** After removing sensor `i`, the remaining suite has its
  own, smaller `d`. Exclude a few and `q_max` collapses; the next attack needs far fewer sensors.
  Recompute `d` on the reduced suite as part of the policy, and refuse exclusions that drop it below
  a floor.
- **Hard thresholds create cliffs.** A binary drop turns a marginal statistic into a discrete,
  irreversible loss of redundancy.

Mitigations: hysteresis and re-admission tests; **soft down-weighting** (robust/Huber Kalman,
saturated innovations, variance inflation) instead of binary exclusion; an explicit exclusion budget
of `d − 1`; requiring corroboration from a second, independent statistic before excluding.

---

## 6. What is genuinely right about it

- **The two-tier architecture is correct.** A cheap always-on detector with an expensive exact
  decoder as the slow path is the only thing that is both affordable and sound. Run `χ²`/CUSUM every
  cycle; on a trigger, invoke the `ℓ0`/SMT decoder over a window to identify the support properly.
  Worst-case computation stays bounded, worst-case correctness is retained.
- **Checking observability before excluding is the step people omit**, and you have it.
- **Stateful statistics for gradual attacks is the right instinct** and is empirically supported
  (Urbina et al.): stateless `χ²` is much weaker than CUSUM/EWMA against slow-drift attacks.
- **`d` supplies exactly what the scheme is missing**: the exclusion budget (`d − 1` sensors may be
  removed before observability is lost), which subsets are safe to exclude, which sensors can never
  be excluded, and which physical mode is at risk.

---

## 7. Extensions worth pursuing

Ordered by how much they change the guarantee, not by effort.

1. **Replace "we detect attacks" with an impact bound.** For a given detector threshold, compute the
   reachable set of the estimation error over all attacks that keep the detector statistic below
   threshold (ellipsoidal or zonotopic reachability — Murguia & Ruths and related work). This turns
   the scheme from "attacks are detected" into "the worst undetected attack moves the estimate by at
   most `X`", which is a certifiable statement and the right acceptance criterion. **This is the
   single highest-value extension.**
2. **Design the exclusion policy offline from `d`.** Precompute a table: excluded set → observable?
   → resulting `d` → which modes are lost → tolerable fallback horizon. Mark the critical set as
   non-excludable and harden it instead (§8).
3. **Per-sensor detectability audit.** Using §3, classify every sensor by its residual redundancy
   (spatial, temporal, none) before deployment. Sensors in the "none" class are undetectable by any
   residual test; they must be authenticated, not monitored.
4. **Set-membership / interval observers.** Replace the probabilistic test with guaranteed set
   intersection: flag an attack when the intersection of measurement-consistent sets is empty. Gives
   worst-case guarantees in the same currency as `d`, and composes with bounded noise cleanly.
5. **Watermarking / moving-target defense.** Injecting a secret excitation (Mo & Sinopoli's physical
   authentication) or time-varying auxiliary dynamics changes what the attacker must know, and is
   the only way to detect attacks that are consistent with the nominal dynamics — i.e. the only way
   to break the `q ≥ d` ceiling. Cost: control performance and actuation effort.
6. **Trusted sensor subset.** A small authenticated subset that alone preserves observability turns
   the fallback from open-loop prediction into a reduced-but-valid estimator. Usually far cheaper
   than adding hardware, and it targets the critical set identified by the `d` analysis.
7. **Better isolation than largest-normalized-residual.** Residuals are coupled through the shared
   estimate, so one bad sensor smears across all of them. Use a bank of filters / MMAE, or SMT-driven
   hypothesis pruning, rather than ranking residuals.
8. **Soft exclusion by default**, hard exclusion only on corroborated, persistent evidence (§5).
9. **Re-admission protocol.** An excluded sensor should be testable for return: run it in shadow mode
   and re-admit on a sustained statistic. Without this, the suite only ever degrades.
10. **Report an integrity/protection level** alongside the estimate — the aviation convention — so
    that downstream control can degrade gracefully rather than trusting a point estimate.

---

## 8. The question I would actually pose

The scheme as stated is engineering, not a result. The well-posed research question hiding inside it:

> Given a detector threshold `τ` (`χ²` or CUSUM), a noise model, and a sensor suite with
> sparse-observability index `d`, what is the **certified worst-case estimation error** of the
> detect–isolate–exclude policy, as a function of `τ`, `d`, and the spectrum of `A`? And how should
> `τ` and the exclusion policy be chosen to minimise it, subject to a false-alarm budget?

That connects the statistical detection literature (which has thresholds and false-alarm rates but no
worst-case guarantee) with the `d` literature (which has worst-case guarantees but no notion of
noise or gradual attacks). Both halves exist; the bridge is where the contribution is.

---

## References

- Y. Mo, B. Sinopoli, *False data injection attacks in control systems*, 1st Workshop on Secure
  Control Systems, 2010.
  [PDF](https://ptolemy.berkeley.edu/projects/truststc/conferences/10/CPSWeek/papers/scs1_paper_7.pdf)
- A. Teixeira, I. Shames, H. Sandberg, K. H. Johansson, *A secure control framework for
  resource-limited adversaries*, Automatica 51:135–148, 2015.
  [arXiv:1212.0226](https://arxiv.org/abs/1212.0226)
- D. Urbina, J. Giraldo, A. Cárdenas et al., *Limiting the impact of stealthy attacks on industrial
  control systems*, ACM CCS 2016. [PDF](https://users.soe.ucsc.edu/~alacarde/papers/ccs16.pdf)
- Y. Bai, V. Gupta, F. Pasqualetti, *On Kalman filtering with compromised sensors: attack
  stealthiness and performance bounds*, IEEE TAC, 2017. See also *Data-injection attacks in
  stochastic control systems: detectability and performance tradeoffs*, Automatica, 2017.
- C. Murguia, J. Ruths, *Characterization of a CUSUM model-based sensor attack detector* / reachable
  sets of hidden CPS sensor attacks.
  [arXiv:1710.04407](https://arxiv.org/pdf/1710.04407)
- A. Abur, A. Gómez Expósito, *Power System State Estimation: Theory and Implementation* — critical
  measurements, critical sets, zero residuals, largest-normalized-residual identification.
- RAIM / Fault Detection and Exclusion: 5 satellites to detect, 6 to exclude. See e.g. the
  [survey of GNSS RAIM](https://www.frontiersin.org/journals/physics/articles/10.3389/fphy.2025.1567301/full).
- Companion documents: `docs/guide.md`, `examples/demo.m`.
