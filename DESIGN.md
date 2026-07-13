# session-mirror — Design

Status: v3.1, reviewer rounds 1-4 complete — round 4 verdict: CONVERGED, only MINOR remain（2026-07-13）

## Round-1 disposition ledger（round-2 MAJOR 1 fix）

| # | Round-1 finding | Disposition |
|---|---|---|
| B1 | Redaction only on sample writer | **Fixed** — universal `redact()` on every content-bearing output (§Privacy model, §redact()) |
| B2 | "Local-only" misleading under hosted models | **Fixed** — two-boundary Privacy model + informed-consent gate (§Privacy model) |
| M1 | Schema assumed; only first text block | **Fixed** — all text blocks extracted; unknown-record counters (§transcripts, §Robust JSONL) |
| M2 | Leading-`<` heuristic brittle | **Fixed** — structural checks first; explicit audited deny-list (§transcripts) |
| M3 | Codex first-50KB regex brittle | **Fixed** — full-file stream parse of recognized paths (§codex) |
| M4 | Secret masking too narrow; PEM header-only | **Fixed** — full PEM blocks, JWT, URL creds, assignment-style, etc. (§redact()) |
| M5 | Third-party names unenforced | **Waived (documented)** — no stdlib NER; latent-layer pre-write privacy review instead (§Non-goals, §Privacy model) |
| M6 | Windows scope incomplete | **Narrowed** — excavate best-effort on Windows; distill untested-on-Windows; install.sh macOS/Linux only (§excavate) |
| M7 | Tests happy-path only | **Fixed** — malformed/BOM/unknown/multi-block/PEM fixtures; loops/races explicitly out of scope (§Tests) |
| M8 | Installer collision/uninstall unsafe | **Fixed** — refuse collisions; uninstall only own links (§Install) |
| M9 | Provenance/licensing risk | **Fixed** — original prose; concept attribution; one short quoted epigraph exception (§Provenance) |
| m1 | Sampling determinism unspecified | **Fixed** — (mtime, path) sort, window formulas, dedup (§transcripts) |
| m2 | Output/budget contract conflict | **Fixed** — exact filename table; truncation markers (§distill.py) |
| m3 | Archive detection silent exclusion | **Fixed** — signature notes + skipped/unknown section (§excavate) |
| m4 | "Zero dependencies" vs pytest | **Fixed** — runtime-zero-dep vs dev-dep labels (§Architecture) |
| m5 | Release hygiene missing | **Fixed** — .gitignore/CHANGELOG; README "Reporting" paragraph in lieu of separate files (§Install) |

## Purpose

Turn the anonymous six-phase "mirror" prompt (shared on Twitter, author unknown) into a
reusable, cross-agent skill. The skill excavates every AI-agent session archive on the local
machine, distills it into dated evidence, interviews the user against that evidence, delivers
a "mirror" (who the record says you are), a leverage analysis (where hours die vs multiply),
and residue artifacts (mirror.md, roadmap.md, proposed config diffs).

Core thesis preserved from the original: "People lie in journals. They perform in therapy.
Nobody performs for a coding agent." Session logs are the most honest record of a mind.

## Non-goals

- Not a general log-analysis library; targets known agent archive formats only.
- No automatic config mutation. Diffs are proposed; the user approves each one.
- No psychological diagnosis. The skill describes patterns in logs; the user decides meaning.
- No deterministic detection of third-party personal names (stdlib NER is out of scope);
  handled as a latent-layer gate, see Privacy model.

## Privacy model（round-1 BLOCKER 2 fix）

Two distinct boundaries, never conflated:

1. **Script boundary (deterministic):** `excavate.py` and `distill.py` make zero network
   calls, read only local files, write only local files. This is testable and guaranteed.
2. **Model-context boundary (latent):** anything the *agent* reads (samples, stats, quotes)
   enters model context and — on hosted models — leaves the machine to the model provider
   under that provider's data terms. "Local-only" therefore applies to the scripts, NOT to
   the analysis as a whole unless the user runs a local model.

SKILL.md Phase 1 gate must present this distinction explicitly before any content is read:
the mining-plan approval doubles as **informed consent that sampled content will enter model
context**. Wording ships in SKILL.md; a `--local-model` note tells users how to keep even
that boundary on-machine (e.g. Hermes local profiles).

Additional privacy rules:

- **Universal redaction（round-1 BLOCKER 1 fix）:** every content-bearing output artifact
  (voice samples, correction samples, repeated-prompt lists, JSON and markdown alike) is
  routed through one shared `redact()` function before write. Tests cover each artifact type.
- Third-party names / identity scrubbing has **no deterministic enforcement** (documented
  residual risk); SKILL.md Phase 6 includes a mandatory pre-write privacy review checklist
  item for latent artifacts (mirror.md / roadmap.md / evidence.md).
- Artifacts land in a user-visible workdir (`./mirror-workdir/` by default) so the user can
  audit exactly what was extracted.

## Architecture: deterministic vs latent split

| Piece | Kind | Home |
|---|---|---|
| Phase 1 Excavate (archive inventory) | deterministic | `scripts/excavate.py` |
| Phase 2 Distill — bulk statistics & sampling | deterministic | `scripts/distill.py` |
| Phase 2 Distill — synthesis into evidence.md | latent | SKILL.md prose |
| Phase 3 Interview / 4 Mirror / 5 Leverage / 6 Residue | latent | SKILL.md prose |

Scripts are Python ≥3.9, **runtime-zero-dependency (stdlib only)**; `pytest` is a
development-only dependency（round-1 MINOR fix: labels corrected）. They must run inside any
of the four agents' environments: Claude Code, Codex CLI, Pi, Hermes.

## scripts/excavate.py

- Scans known archive locations, **metadata only — never opens file contents** (os.stat /
  os.walk only):
  - Claude Code: `~/.claude/projects/` (root-level session JSONLs vs subagent subdirs counted
    separately), `~/.claude/history.jsonl`
  - Codex CLI: `~/.codex/sessions/`
  - opencode: `~/.config/opencode/`, `~/.local/share/opencode/storage/`
  - Pi: `~/.pi/agent/sessions/`
  - Hermes: `~/.hermes/` (reports `state.db` size + `profiles/*/sessions`; flags that
    transcripts live in SQLite, not files)
  - Best-effort extras: `~/.gemini/tmp`, `~/.cursor`, `~/.aider*`, `~/.grok`, `~/.omp`,
    `~/.openclaw`
  - On Windows (`os.name == "nt"`): the same dot-directories resolved under
    `%USERPROFILE%` (`Path.home()`), which is where these CLIs actually write on Windows.
    **Claim narrowed（round-1 MAJOR 6 fix）**: excavate is cross-platform best-effort;
    `distill.py` is developed/tested on macOS/Linux and expected-but-untested on Windows;
    `install.sh` is macOS/Linux only (documented).
- Detection is **signature-based and transparent**（round-1 MINOR fix）: each known source
  carries a short signature note (e.g. "dir of `*.jsonl` rollout files"); paths that exist
  but match no signature are listed in a `skipped/unknown` section instead of silently
  dropped.
- `--deep`: additionally sweep `~/.config` and `~/.local/share` (Unix) for directories
  containing ≥3 `*.jsonl` files, still metadata-only.
- Output: one-screen markdown inventory table (tool, path, file count, total size, mtime
  range oldest→newest) + `--json` machine format. Exit 0 with an explicit "no sources found"
  table when empty.

## scripts/distill.py

argparse subcommands; all write to `--out DIR` (default `./mirror-workdir/`).
**Exact output contract（round-1 MINOR fix）:**

| Subcommand | Files written |
|---|---|
| `history` | `history-stats.json`, `history-stats.md` |
| `transcripts` | `transcripts-stats.json`, `user-voice-sample.txt` |
| `codex` | `codex-stats.json`, `codex-stats.md` |

Every truncation is marked with `…[truncated]`; every skipped/unparseable line increments a
visible counter in the stats output (no silent drops).

### Robust JSONL reading (shared helper; round-1 MAJOR 1/3/8 fix)

- One `iter_jsonl(path)` helper: streams line by line, tolerates BOM, counts and skips
  malformed/truncated lines (reported as `parse_errors` in stats), never loads whole files.
  Opens with `encoding="utf-8", errors="replace"` (undecodable bytes become U+FFFD and the
  line still goes through JSON parsing → failures land in `parse_errors`); file-level
  `OSError` on open/read is caught and counted as `io_errors` with the path listed
  （round-2 MINOR 2 fix）.
- Schema tolerance: unknown record shapes increment `unknown_records` counters rather than
  crashing; parsers are written against **observed 2026-07 schemas** (documented inline with
  sample shapes) and degrade gracefully.

### `distill.py history <history.jsonl>`

- Monthly prompt counts; hour-of-day and weekday histograms (local time).
- Slash-command top-N; prompt length percentiles (median/p90/max).
- Correction-phrase counts with up to 3 dated verbatim samples each (samples pass through
  `redact()`). Default phrase list ships zh+en（不要/不是/不對/重來/停/算了/等等/你又/錯了/
  no, I meant/that's not what/again/stop/wrong）; overridable via `--phrases FILE`.
- Repeated identical prompts (≥ threshold, default 5), excluding slash commands (redacted).
- Theme×month matrix via `--themes themes.json` (`{"label": ["keyword", ...]}`); a documented
  `examples/themes.example.json` ships — themes are personal, no silent default.
- `--exclude-project SUBSTR` (repeatable) to drop automated probes (e.g. CodexBar).

### `distill.py transcripts <projects-dir>`

- Walks **root-level** session JSONLs only (subagent UUID subdirs are machine-to-machine
  traffic; excluded from voice mining, counted in stats).
- User-message extraction, **structural checks first, heuristics as labeled fallback**
  （round-1 MAJOR 2 fix）:
  1. structural: `type == "user"`, `isMeta` absent/false;
  2. structural: content is a string, OR a list — then **all** `type=="text"` blocks are
     extracted and joined (not just the first;（round-1 MAJOR 1 fix）), tool_result blocks
     structurally excluded;
  3. explicit wrapper deny-list (documented, user-extendable via `--deny-prefixes FILE`):
     `Caveat:`, `<command-name>`, `<local-command`, `<system-reminder`, `[Request interrupted`
     — matched against the extracted text, counted per pattern in stats (auditable, not
     silent).
- **Deterministic sampling, no randomness（round-1 MINOR + round-2 MAJOR 5 fix）**: files
  sorted by (mtime, path) ascending into list `F`, `n = len(F)`. Selected **indices**:
  `oldest = {0..K-1}`, `newest = {n-N..n-1}`,
  `middle = {floor(n/2)-floor(M/2) .. floor(n/2)-floor(M/2)+M-1}`, each clamped to `[0, n)`.
  Final selection = **set union of indices, iterated in ascending index order** (a file
  sampled once even when windows overlap). If `n ≤ K+M+N`, all files are selected. Defaults
  K/M/N = 10/15/15. Within a file, first ≤20 extracted messages in file order; each truncated
  to 150 chars with marker. Same tree in, same sample out.
- Counts `[Request interrupted by user]` occurrences (steering metric).
- All sample text passes through `redact()` before write.

### `distill.py codex <sessions-dir>`

（round-1 MAJOR 3 fix — no more first-50KB regex; round-2 MAJOR 2 fix — exact paths）

- Streams each rollout file with `iter_jsonl`. **Exact accepted JSON paths** (one fixture per
  envelope shape in tests):
  - role: records where `record["payload"]["type"] == "message"` and
    `record["payload"]["role"] in ("user", "system")` → scan each
    `payload["content"][i]["text"]` for
    `orchestrator-delegated (worker|reviewer|verifier|synthesizer)`;
  - cwd, first match wins, checked in order:
    1. `record["type"] == "turn_context"` → `record["payload"]["cwd"]`
    2. `record["payload"]["type"] == "turn_context"` → `record["payload"]["cwd"]`
    3. top-level `record["cwd"]` (older rollouts)
  - files yielding neither role nor cwd increment `unknown_schema`.
- Monthly file counts; role distribution; cwd distribution home-relativized, top-N.

### `redact()` — shared redaction（round-1 BLOCKER 1 + MAJOR 4 fix）

Applied to **every** string that leaves the parsers toward any output file. Patterns
(conservative, documented in module docstring):

- API-key shapes: `sk-…`, `ghp_…`, `github_pat_…`, `gsk_…`, `AKIA[0-9A-Z]{16}`, `xox[bap]-…`
- Full PEM blocks: `-----BEGIN … KEY----- … -----END … KEY-----` (multiline, DOTALL — whole
  block replaced, not just the header)
- JWTs: `eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}`
- `Bearer <token>`, `Authorization: …`
- URL userinfo credentials: `scheme://user:pass@host`
- Assignment-style: `(api_key|token|secret|password|passwd)\s*[=:]\s*\S{8,}` (value replaced)
- Long hex/base64 runs ≥ 32 chars
- Replacement token: `【REDACTED】`. Residual risk documented: this is defense-in-depth, not
  a guarantee; SKILL.md still forbids quoting secrets and mandates the Phase 6 privacy review.

## SKILL.md (latent layer)

- Frontmatter: `name: session-mirror`, `version: 0.1.0`, description containing real trigger
  phrases in prose:「照鏡子」「session 考古」「挖掘我的 session」「用我的 logs 分析我」
  "mirror me", "audit my agent history", "what do my session logs say about me".
- Contract — the six phases with hard gates, faithful to the original concept:
  1. **Excavate**: run `excavate.py`; show inventory + mining plan + **the model-context
     disclosure** (Privacy model above); wait for approval before reading any content.
  2. **Distill**: run `distill.py`; build `evidence.md` (six sections: recurring themes,
     abandonment graveyard, correction patterns, repetition tax, rhythm, blind spots); every
     claim carries a dated receipt; 3+ occurrences = pattern; "insufficient data" over
     padding. Gate: all sections populated **before** interpreting.
     **Privacy-at-write rule（round-2 MAJOR 3 fix）**: the privacy review is not a Phase 6
     event — it applies to **every latent write, including each evidence.md flush**: verbatim
     quotes may only be taken from `redact()`-processed script outputs (sample file, stats
     samples), never from raw archive lines, and each flush re-checks the third-party-name /
     identifier checklist. Phase 6 repeats the review once more over the final artifacts.
  3. **Interview**: 5 hypotheses, never stated directly; one question at a time;
     contradictions between answer and evidence get the receipt shown.
  4. **Mirror**: beliefs-from-hours, thinking shape, strengths, avoidances and what they
     protect, one unsaid thing; receipts on every observation; hardest truth last, once.
  5. **Leverage**: WASTE / DELEGATE / FOCUS / DROP / KEEP / RHYTHM, each with receipts and a
     concrete first action.
  6. **Residue**: write mirror.md + roadmap.md (30-day); propose config diffs — show every
     diff, apply only on approval; **pre-write privacy review checklist** (third-party names,
     employer/client identifiers, anything the user wouldn't commit to a repo).
- Budget discipline: scripts do the bulk; LLM reads ≤150 lines/file, ≤200 files; flush
  findings to evidence.md every 25 files.
- Voice: plain, weighted, short sentences; questions over statements; aphorisms only after
  receipts; never diagnose. Includes an original-flavored Bad/Good contrast example.
- Small-history rule: <20 sessions → say so, run anyway, lower confidence.
- Language: user-facing narrative follows the user's working language.
- Attribution block: see Provenance below.
- Output declaration: writes `mirror-workdir/` (stats, samples, evidence.md, mirror.md,
  roadmap.md).

## Provenance & licensing（round-1 MAJOR 9 fix）

- All code and all SKILL.md/README prose in this repo are **original writing**. The six-phase
  concept (excavate→distill→interview→mirror→leverage→residue), the honesty thesis, and the
  evidence-discipline rules are **adapted from a prompt by an unknown author** seen on
  Twitter via a friend's share; the original prompt text is **not reproduced verbatim**, with
  **one exception（round-2 MAJOR 4 fix）**: the three-sentence epigraph ("People lie in
  journals…") is quoted verbatim and explicitly attributed to the unknown original author,
  identified consistently as such in DESIGN.md, SKILL.md, and README.
- LICENSE: MIT for this repo's contents. README + SKILL.md carry an attribution section:
  we tried and failed to locate the original author; gratitude + standing invitation to open
  an issue and claim credit (we will add attribution or relicense the concept credit as they
  prefer).

## Tests (pytest, fixtures under `tests/fixtures/`)

Round-1 MAJOR 7 fix — beyond happy path:

- Synthetic `history.jsonl`: two months, two projects, slash commands, corrections,
  duplicates, one probe project to exclude, one fake `sk-…` secret, **one malformed line,
  one BOM-prefixed line**.
- Synthetic project transcript JSONL: user string message, isMeta entry, tool_result entry,
  **multi-text-block list message**, interruption marker, `<command-name>` wrapper, one
  unknown-shape record.
- Synthetic codex rollout JSONL: role message fixture + **one fixture per accepted cwd
  envelope（round-3 MINOR fix）** — (a) top-level `type=="turn_context"` with
  `payload.cwd`, (b) `payload.type=="turn_context"` with `payload.cwd`, (c) legacy top-level
  `cwd` — + one unknown-schema file.
- Redaction fixtures: every pattern class incl. **multiline PEM block**; assert full block
  masked; assert each output artifact type (md, json, sample txt) is masked.
- excavate: tmp fixture tree inventory (counts/sizes, no content reads); empty tree → "no
  sources found" path; unknown-dir → skipped/unknown section.
- Determinism: same fixture tree twice → byte-identical sample file.
- Explicitly out of scope (documented): symlink-loop and permission-race filesystem tests.

## Install / distribution

- Truth source: `~/dev/session-mirror` (this repo).
- `install.sh` (macOS/Linux), **ownership-safe（round-1 MAJOR 8 + round-3 MAJOR fix）**:
  - **one target-set function** `compute_targets()`, used identically by install and
    uninstall, returns: 4 fixed targets —
    `~/.claude/skills/session-mirror`, `~/.codex/skills/session-mirror`,
    `~/.pi/agent/skills/session-mirror`, `~/.hermes/skills/research/session-mirror` —
    plus every glob match of `~/.hermes/profiles/*/skills/research/` suffixed with
    `session-mirror` (0..n machine-dependent targets; on this machine: qwopus35, qwopus27;
    pattern verified against bookmate 2026-07-13). Install prints the computed set before
    acting;
  - **refuses collisions**: if a target exists and is a real dir/file or a symlink resolving
    elsewhere → warn and skip (never overwrite, never delete);
  - `--uninstall` recomputes `compute_targets()` and removes a target **only when** it is a
    symlink whose canonical destination equals this repo's canonical root — the install and
    uninstall sets are the same function, so nothing outside the computed set is ever
    touched, and a profile deleted between install and uninstall simply drops out of the set
    (its dangling link would be inside the deleted profile dir, i.e. already gone);
  - skips + warns when a target's parent dir is missing (agent not installed).
- README.md: bilingual (English first, 繁體中文 second), quickstart, privacy model summary
  (both boundaries), attribution, compatibility notes (macOS/Linux; Windows best-effort for
  excavate), dev-dependency note (pytest).
- `.gitignore`: `mirror-workdir/`, `__pycache__/`, `.pytest_cache/`, `.codex-dispatch/`.
- CHANGELOG.md started at 0.1.0. (CONTRIBUTING/SECURITY: single "Reporting" paragraph in
  README instead of separate files — right-sized for a personal OSS repo.)

## Publish

`gh repo create fredchu/session-mirror --public` + push. No release tag for the initial
0.1.0 push (release flow reserved for later "release 新版" cycles).

## E2E acceptance (main session, real data)

1. `excavate.py` on this machine finds the Claude + Codex sources with counts matching a
   manual `find` cross-check.
2. `distill.py history` reproduces the prototype's hand-computed numbers on the same input
   (total 7,962; 7,580 after `--exclude-project ClaudeProbe`; 「驗」438 via themes file) —
   對拍, not just "ran without error".
3. `distill.py transcripts` sample contains only user text; spot-check: no tool output, no
   secrets, deny-list counters look sane.
4. `pytest` green; `install.sh` produces six working symlinks on this machine; CC resolves
   `/session-mirror` after `/reload-plugins`.
