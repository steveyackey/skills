---
name: formal-verification
description: Choose and run the right formal or lightweight verification method for a property that must hold for every input, not just the ones a test happened to try. Picks by property and language: proof assistants (Lean, Coq/Rocq, Isabelle, Agda, Dafny, F*, Why3) for unbounded mathematics, algorithms, data structures and refinement; bounded implementation checkers (Kani, Prusti, Creusot, CBMC, JBMC, ESBMC, Frama-C, SPARK, Gobra, Miri) for panics, overflow, out-of-bounds and contracts in the real code; protocol and state-machine tools (TLA+/PlusCal, TLC, Apalache, Alloy, P, SPIN, Ivy) for concurrency, crashes, retries and interleavings; SMT (Z3, CVC5) and property-based testing or fuzzing for the rest. Use whenever asked to prove, verify, model-check, formalize, find an invariant bug, prove a rewrite equivalent, or decide whether formal methods are worth it; whenever someone mentions any of those tools, "prove it", "is this always true", "can this overflow", "can two of these run", or "does the new one match the old one"; and before landing an optimization whose equivalence matters. Also use to scope a formal-methods effort, pick the cheapest useful tool, and avoid overclaiming a bounded result.
argument-hint: [property | code | protocol]
---

# Formal verification, without overclaiming

Formal methods answer one question: **does this hold for every input, every
interleaving, every machine state — not just the ones a test tried?** They are
excellent when that question matters and expensive when it does not. The failure
mode to avoid is not "the proof was hard"; it is **claiming more than the tool
checked**.

## 1. Say what you are proving, and how far

Three levels of abstraction, three different tools:

| Level | The claim | Typical tools |
|---|---|---|
| **Specification / mathematics** | "For every `n`, this algorithm sums to the total, terminates, and never returns zero." | Lean, Coq/Rocq, Isabelle, Agda, Dafny, F*, Why3 |
| **Implementation** | "This compiled function cannot overflow, panic, read out of bounds, or violate its contract for any input in this range." | Kani, Prusti, Creusot, CBMC, JBMC, ESBMC, Frama-C, SPARK, Gobra, Miri |
| **Protocol / state machine** | "Two processes, a crash at any step, and a retry cannot produce two owners." | TLA+/PlusCal, TLC, Apalache, Alloy, P, SPIN, Ivy |

Most valuable results need **two layers**: a proof of the contract and a check
of the code that implements it. A proof of a model nobody links to the code is
an essay. A bounded check of the code with no statement of the contract is a
very expensive test.

## 2. Choose by the shape of the property

| You need to know… | First choice | Also worth it | Not this |
|---|---|---|---|
| "Is this formula right for **every** `n`?" | A proof assistant | Dafny/F*/Why3 when SMT fits | A model checker for unbounded `n` |
| "Does this **real implementation** panic, overflow, or go out of bounds?" | The bounded checker for that language | Fuzzing, sanitizers, Miri, `-race` | A proof of a re-implementation |
| "Can two processes, a crash, or a retry break this?" | TLA+/PlusCal (TLC or Apalache) | Alloy, P, SPIN, Ivy | Unit tests alone |
| "Is this data-structure invariant true for every shape?" | A proof assistant | Alloy if the shapes are bounded; Kani/CBMC for code | TLA+ (timing, not data) |
| "Old and new algorithm agree" | Proof for all inputs **and** differential tests for the real code | Bounded equivalence check | A benchmark (it is not equivalence) |
| "Is this arithmetic/bit-vector constraint satisfiable?" | SMT (Z3, CVC5) | A bounded checker | Hand-waving |
| "Is this concurrency bug real in the code?" | A model plus a stress test (`loom`, TSan, race detector, Jepsen) | A checker for that language | A model with no test |
| "Is this cryptographic/security protocol sound?" | ProVerif, Tamarin | Alloy, TLA+ for the state | Fuzzing alone |

A useful default: **the weakest tool that answers the question.** A
property-based test is cheaper than a proof; a proof is worth it when the
property is central, the input space is huge, and the cost of a bug is high.

## 3. Pick the checker your language can actually run

This table is examples, not endorsements; verify current support, versions and
licensing before you commit to one.

| Language / stack | Implementation-level options |
|---|---|
| Rust | Kani (bounded, bit-precise), Prusti/Creusot (contracts), Miri (UB on concrete runs), loom (concurrency), proptest/cargo-fuzz |
| C / C++ | CBMC, ESBMC, Frama-C (ACSL), SPIN, AFL++, libFuzzer |
| Java / Kotlin | JBMC, KeY/JML, jqwik |
| C# / .NET | Coyote (systematic testing and deterministic replay for async/actor code), P (state-machine models), Dafny (a verified core compiled to C#), FsCheck (property-based), SharpFuzz, Microsoft.Z3; Code Contracts is legacy .NET Framework only |
| Go | Gobra, `go test -race`, rapid/gopter, go-fuzz |
| Python | CrossHair, Hypothesis, Nagini (Viper) |
| TypeScript / JavaScript | fast-check (property-based with shrinking), Jazzer.js (coverage-guided fuzzing), Stryker (mutation testing), z3-solver, Alloy/TLA+ for models, coq-of-ts (experimental TypeScript-to-Rocq translation), Dafny-to-JS for a verified core |
| Ada / SPARK | GNATprove |
| Dafny / F* / Why3 | The language itself; can extract or generate code |
| Haskell / OCaml | QuickCheck, LiquidHaskell (Haskell), Gospel/Cameleer (OCaml) |
| Hardware / RTL | Coq/Rocq, Isabelle, ACL2, SMT-based tools |
| Distributed / cloud | TLA+, P, Ivy, Stateright, Jepsen (testing) |

TypeScript's type system is a useful lightweight check, not a sound proof: it
erases at runtime, and `any`/casts escape it. For both C# and TypeScript,
whole-language verifiers are limited; the practical routes are a verified core
(Dafny, or Lean with extraction), a protocol model (TLA+, P, Alloy), and
Coyote/fast-check for the real wiring.

### When Lean is the right proof assistant

Use **Lean** when the claim is universal over an unbounded structure (any `n`,
list, tree, graph) and the proof needs induction, termination, or a precise
invariant — not just SMT arithmetic. It earns its cost when the specification
itself matters, when dependent types encode the invariant, when you are proving
a reference model and then refining it, or when you are doing metatheory,
semantics or compiler correctness. It is also a good fit when you want
executable definitions (`#eval`) or extraction to a verified core.

Lean is the wrong tool when:

- the question is the **compiled code's** machine arithmetic, undefined
  behaviour, FFI or runtime — `Int`/`Nat` is not `i32`/`u64`; use a bounded code
  checker (Kani, CBMC, JBMC...) or model bit-vectors and prove the range
  preconditions separately;
- the question is **concurrency**: use TLA+/Alloy/SPIN/P; Lean can model the
  semantics, but you would be rebuilding a model checker;
- a **finite or SMT-friendly** property is enough: Alloy, Z3, Dafny, F* or Why3
  are cheaper;
- the **spec or code is still moving**: a proof of a throwaway interface is
  debt;
- the only reason is "formal methods": start with property-based tests and
  fuzzing, and promote only the core claim to a proof.

Against the other proof assistants: **Isabelle/HOL** when automation
(Sledgehammer) and classical HOL matter more than dependent types; **Coq/Rocq**
when the ecosystem, extraction, or existing libraries dominate; **Agda** for
dependent types with a smaller ecosystem; **Dafny/F*/Why3** when you want
SMT-backed program contracts with less manual proof. Lean's niche is a modern
dependently typed assistant with a large mathematics library, executable
definitions, and a proof style that reads like ordinary mathematics — at the
cost of proof maintenance, toolchain pinning and elaboration time.

If the language has no credible checker for the property, **move the property
to a model** (TLA+, Alloy) or to a smaller pure core that you can extract and
verify. Do not pretend a checker for another language verified this one.

## 4. Research pass: find the properties before you verify them

Most failed formal-methods work is a correct proof of the wrong thing. Before
choosing a tool, spend a bounded pass learning the system and writing down the
properties worth checking. This is research, not verification; its output is a
ranked property ledger, not a verdict.

**Survey the trust boundaries, not the file tree.** Start at the entry points
and follow attacker-controlled data (`request`, `header`, `cookie`, `token`,
`email`, `assertion`, `filter`, `URL`) until it reaches a security decision
(authorize, redirect, set cookie, look up, hash, sign) or a stored value. Each
place where attacker data meets a decision is a candidate. Shared pure helpers
(`SafeRedirect`, `CanonicalizeDomain`, a permission intersection, PHC parsing)
outrank any single handler: one bug there is a bug at every call site.

**Write the property as harm plus quantifier.** "For every input string,
`SafeRedirect` never returns a URL outside the allowlist"; "for every role and
every permission subset, scopes only narrow"; "for every interleaving, a code
yields at most one token". Record the level (spec / implementation / protocol)
and the domain (all `n`, all inputs in a stated range, all interleavings, a
finite catalogue). A property with no quantifier cannot choose a tool.

**Prefer the exhaustive finite proof.** When the domain is finite and small — a
role × permission lattice, a four-state flow, a policy merge — enumerate it
completely. That is a real proof over the real code, cheaper and stronger than
fuzzing. Reserve SMT and proof assistants for unbounded structure, and model
checkers for genuine concurrency.

**Use a differential oracle when the spec is a library.** For PHC/argon2
parsing, IDNA canonicalization, JWT validation, URL parsing, compare the
implementation against the reference implementation over generated inputs. A
disagreement is either a bug or a documented deviation; both are findings.

**Fan out by trust boundary, not by file count.** For a multi-area audit, one
agent per boundary, each in an isolated worktree, each with the same evidence
rules, a named property list, a time/fuzz budget, permission to write only
`*_fv_test.go`, and a required report (property table, findings with repro,
next-step tool, raw command output). Overlapping agents duplicate fuzzing and
contradict each other's bounds; disjoint boundaries keep the evidence
composable. The lead reconciles: dedupe, re-run anything surprising, and
separate new findings from gaps the code already documents.

**Classify every result.** `exhaustive-pass` (complete over a stated finite
domain), `bounded-pass` (N cases / T seconds / depth d), `counterexample`
(minimised, reproduced in the real language, reachability stated), `unproved`
(tool missing or model too abstract), `model-only` (spec written, not run).
Never let a bounded pass inherit the word "proved".

**The output is a plan and a bug list, not a patch.** Product fixes go through
the normal PR path. Method or skill fixes are a separate PR; keep the two diffs
apart.

**Every confirmed finding earns a native regression test.** The formal harness
is evidence for the auditor and may be tool-specific, bounded, or living in a
scratch worktree. The durable artifact is a test in the project's own language
and test framework, placed beside the code it protects, that fails on the
current code, passes after the fix, and stays in the normal suite. Write it
before the fix (it is the proof the bug is real), make it minimal, and name it
for the harm ("rejects protocol-relative redirect with encoded backslash"), not
for the ticket. Only after that test is green is the bug closed. If the issue
is a documented deliberate gap rather than a bug, encode the decision as a test
or comment at the same place so the next audit does not re-report it.

Minimum checklist before picking a tool:

- entry points and attacker-controlled fields enumerated;
- shared chokepoints identified (one bug reaches every caller);
- property ledger with harm + quantifier + level;
- finite domains found that admit exhaustive checking;
- reference implementations identified for differential checks;
- deliberate gaps in the code and docs read before reporting;
- tool availability verified (do not plan a Lean proof on a box without Lean);
- a bounded replay command recorded for every experiment;
- a native regression test planned for every confirmed finding, written before
  the fix.

## 5. Workflow

1. **Frame the property as a harm or a contract.** "No item gets a zero share",
   "one owner per resource", "restore never loses a record", "this rewrite is
   observationally equivalent". If you cannot name the user-visible
   consequence, stop: the model will be busywork.
2. **Quantify it.** For all `n`? For all inputs in a stated range? For all
   interleavings? For all crash points? Write the quantifier down; it decides
   the tool and the evidence standard.
3. **Choose the abstraction level and tool** from the tables. Prefer the
   weakest tool that answers the question, and the one the project can build
   and rerun.
4. **Build the smallest model or harness.** Put it in a dedicated directory
   (`formal/`, `verification/`, `spec/`) that is not part of the product
   build. Include the real source where the checker allows it; otherwise keep
   the model and the code visibly in sync and name the abstraction in a
   comment. Pin the tool version.
5. **Run it and keep the raw output.** The command, the version, the bound or
   state count, the assumptions. A summary is a claim; the log is evidence.
6. **Treat a counterexample as a hypothesis, not a verdict.** Minimise it,
   reproduce it in the real language, and classify it: a real bug, or an
   abstraction the model made that the code does not. Fix real bugs; document
   model artifacts in the same place as the model. A confirmed bug is not
   closed until a regression test in the project's own language and framework
   fails on the current code and passes after the fix; keep that test in the
   normal suite and keep the formal harness separate.
7. **Layer the evidence before landing.** For a change that ships: the
   contract proof, the implementation check, differential or property-based
   tests for the wiring, the existing suite, and a before/after benchmark if
   the change is motivated by performance. Then record the lot where the next
   person will look.
8. **Re-run after the code moves.** A model is code too, and a result is keyed
   to a commit. If the implementation changed, redo the evidence for what it
   touched.

## 6. Evidence standards

- **Bounded is not unbounded.** A model checker proves "for this bound"; an
  explicit-state checker proves "for this finite model"; a solver may return
  `unknown` or time out. Say which one you have.
- **No `sorry`, `Admitted`, `assume false`, or unchecked axiom in a claim you
  call proved.** A partial proof is useful; label it partial and name the
  missing lemma. A draft branch may carry a gap; a ready PR may not.
- **State the trusted base.** The tool's soundness, the solver, the
  extraction/FFI boundary, the OS/filesystem semantics, and any hand-written
  axioms are part of the proof. If the model assumes the OS cannot crash, the
  proof does not cover a crash.
- **Machine integers are not mathematical integers.** A proof over `Int`,
  `Nat` or `Real` does not prove the `i32`, `u64`, `size_t` or `f64` code.
  Either model machine arithmetic exactly (bit-vectors, wraps, saturation) or
  prove the preconditions that keep the code in range and check those
  separately.
- **A benchmark is not equivalence.** It samples one distribution at one
  moment. Pair it with a proof or a differential corpus, and report both.
- **"I found no bug" is a result.** Report the state count, depth, unwind
  bound, solver time and assumptions so a reader can judge the coverage.
- **A plausible crash is as serious as data loss.** A latent overflow in a
  pure function is worth fixing even if today's caller bounds the input;
  saturating arithmetic is cheap and verifiable.

## 7. When not to use it

- A type, a borrow checker, a `debug_assert` on the hot path, or a test
  already establishes the property, and the cost of a proof buys nothing.
- The property is visual, ergonomic, or preference-driven. Use a screenshot
  review or a user study.
- The code is about to change shape. A proof of a throwaway model is debt;
  wait for the interface to settle.
- The model must abstract away the part that matters to stay tractable.
- The heavy tool would enter the normal build or the always-run CI.
  Proof assistants are hundreds of megabytes; a bounded checker on a large
  codebase can take minutes. Keep it opt-in, a nightly job, or a path-filtered
  job.

## 8. Practical setup

- **Prefer what is already in the repo's dev environment.** A tool nobody can
  install or rerun is a comment. Pin the version in the repo (a script, a
  lockfile, a container) and keep the toolchain out of the source tree.
- **Keep the model out of the product build.** A separate directory, a
  separate manifest, no workspace membership. It must be possible to ship
  without the verification tool installed.
- **Budget the solver.** Model checkers and SMT solvers can explode on
  symbolic sizes, division, floating point, or unbounded loops. Reduce the
  symbolic state (concrete lengths, smaller models, explicit bounds) before
  concluding the property is hard.
- **Name the property.** A harness or theorem named for what it checks is
  reviewable; `test1` and `lemma2` are not.
- **Independent review.** A formal result is evidence for a reviewer, not a
  substitute for one. Re-run the command yourself and read the assumptions.

## 9. Reporting template

Give the reader: the property and its quantifier, the tool and version, the
command, the raw verdict, the counterexample or state/bound count, what the
model abstracts, what is still unproved, and the files. If the change is on a
hot path, add before/after numbers. If it found a bug, name the line and the
class of input, say whether it is reachable today, show the fix, and show the
re-check. Show the regression test in the project's own language, not only the
formal harness: it is the artifact the next maintainer will actually run.

## 10. A worked shape

A layout allocator that divides a total among items with minimums: prove the
contract for all `n` in a proof assistant (same length, sums exactly when the
minimums fit, no zero, honors minimums); check the concrete implementation for
overflow and panic in its own bounded checker; compare old and new
implementations over an exhaustive edge corpus plus random wide shapes; run
the project's own invariant suite; benchmark the hot path.

A single-instance daemon that takes a lock and publishes a socket: model the
lock, the bind, the probe, the release order and a crash as TLA+ actions; check
"at most one owner", "a live socket has a lock holder", and "a released socket
is never named"; add an explicit action for an external actor deleting the lock
file, because that is exactly where the guarantee ends. Then write the test for
the real code, and put the boundary in the module comment.
