# What broke and how I got out

> **This is a graded submission field.** Write the entry while the bug is fresh — it cannot be
> reconstructed on 4 Sep. One entry per real failure: what broke, what I *thought* was wrong, what
> was *actually* wrong, and how I found it.

---

## 2026-08-23 · Day 1

### `uv sync` failed on a missing README

**What broke.** First `uv sync` died with a wall of hatchling traceback ending in
`OSError: Readme file does not exist: README.md`.

**What I thought was wrong.** The traceback is ~20 lines of hatchling internals, so my first read
was that the build backend or the `[tool.hatch.build.targets.wheel]` packages path was misconfigured
— I'd written a `src/` layout and assumed I'd got the package discovery wrong.

**What was actually wrong.** Nothing to do with packaging. `pyproject.toml` declared
`readme = "README.md"`, and I hadn't written the README yet — it was scheduled for Day 13. Hatchling
validates metadata fields before it builds anything, so a missing README is a hard failure, not a
warning.

**How I got out.** Read the *last* line of the traceback rather than the first. Wrote the README
immediately.

**What it actually changed.** The README moved from Day 13 to Day 1, and that turned out to be the
right order anyway: writing the judge-facing pitch on Day 1 forced me to state the scope limits
(no RTO-scoring API in test mode, simulator-based evaluation) before building anything, rather than
discovering on Day 13 that the honest version of the pitch was weaker than the one I'd been
carrying in my head. A packaging error accidentally enforced good practice.

**Lesson.** In a build where documentation is a deliverable, let the tooling demand it early.
