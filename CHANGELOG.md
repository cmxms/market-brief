# Changelog

Notable changes to market-brief, newest first. Format follows
[Keep a Changelog](https://keepachangelog.com/). This project does not publish
version numbers; entries are dated.

## 2026-12-14

### Changed

- **Macro pulse yields and VIX are CNBC only.** Yahoo is no longer called for them (no cross-check, no fallback); a CNBC quote is live when its own timestamp is within 5 minutes of the pull and is labelled stale otherwise, so a delayed Yahoo quote can no longer blank a live CNBC number as a "disagreement".

## 2026-11-30

### Fixed

- **Compose now names its provider instead of inheriting the Hermes profile's default.** The compose command
  passed a model id but no `--provider`, so when the profile's default provider changed, the same id was sent
  to a provider that does not serve it and the scheduled brief exited 4 with nothing posted. The command now
  always carries `--provider`, read from `[model] provider` and defaulting to `openrouter`.

## 2026-11-23

### Changed

- **The comparison spot is simply the newest print at run time, labelled with its time.** The
  30-minute age limit and the 04:00–20:00 ET session window are gone: the brief runs once, at 07:35
  CT, so the price in force at that moment is the one it uses, chosen from the yfinance one-minute
  pre/post bar and the dated Tradier last trade by later timestamp. A print dated before the current
  session is labelled a **prior close** rather than presented as live, and only an undated print is
  refused. Rationale: the age rule could only ever withhold a real price, and the owner's rule is that
  the run takes what the source has.

### Fixed

- **The gamma comparison is priced off a current print, not Friday's close.** On 2026-11-23 the
  brief compared `spot 689.81` — the 2026-11-20 close — to a flip level at 706 and called the regime
  "amplify mode" while SPY opened at 724.33 and traded 713.53–727.98, so its one structural claim was
  inverted. The comparison print is acquired **during gathering**, selecting the newest valid timestamp
  across Yahoo pre/post bars and Tradier last trades, not preferring Yahoo over a newer Tradier print.
  Both use the same current-session rule (04:00–20:00 ET, premarket included) and 30-minute age limit.
  The selected print is re-validated against session and age at composition and before delivery.
  Retained blocks reused without gathering (`--skip-gather` or `--deliver-only`) are bounded by that
  age check rather than refreshed; a newer print may exist. Composition makes no spot-fetch call.
  Prior-session, undated, future and over-age prints are rejected, and with no valid print the comparison is
  withheld and the warning names it. A prior close and a futures-implied level are never substituted.
  The chain's own spot, source and time stay as labelled diagnostics and the chain arithmetic still
  uses the chain spot. Separately, the retained HAR line keeps its bullet marker, including the
  missing-estimate fallback.
  Verification: `python -m pytest -q` — 640 passed; a live yfinance call at 18:58 ET returned a print
  12.6 seconds old where the earlier rule returned a nine-hour-old one. Only `gex_spot_reason()` was
  added to validation; quarantine behaviour is unchanged.
  Audit follow-up verification: `python -m pytest -q` — 661 passed; synthetic selection regressions
  confirm Tradier at 08:34 beats Yahoo at 08:30, and Yahoo wins when Tradier is older.
- **Cboe's vol curve works again, after two sessions dark.** Cboe moved its CDN: `cdn.cboe.com` answers
  `307` and points at `cdn-api.cboe.com`. The fetch neither followed redirects nor treated the redirect as
  failure in a way that said so, so every leg of the official curve was unavailable on 2026-11-20 and
  2026-11-23. That is what cost the `## 📈` section its content: with `vol_official` unverifiable, the
  quarantine replaced the whole section — yields, oil and the HAR line with it — and published a raw error
  string. The fetch now targets the host that answers, follows redirects so a future move degrades instead
  of vanishing, and raises `SourceUnavailable` on any non-200. Verified live: the last row parses as
  `2026-11-20, 35.89`.
- **The failure message names a destination without being able to leak one.** Interpolating `r.url` was a
  disclosure path: `str(httpx.URL)` does not mask credentials, so a redirect to a signed URL followed by a
  non-200 would have written the token into the data block and the log. The message now reports scheme,
  host and path only, and falls back to "unknown destination" rather than ever printing the original URL.

### Known gaps

- The CSV parser is permissive (header not validated, extra columns ignored, malformed quoting can absorb
  rows). Pre-existing, not introduced here, and still able to accept an incomplete curve where it should
  report one unavailable. Raised by audit; not fixed.

## 2026-11-22

### Fixed

- **A `--dry` preview no longer touches delivered artifacts.** The preview composed into the date's
  canonical paths, so running it replaced `briefs/<date>.md` and the claims ledger with fresh text; on
  2026-11-20 that rewrote the already-delivered brief (31 lines) until it was restored from git.
- **A preview also replaced the delivered brief's inputs.** Gathering wrote the date's canonical data
  block before composition, so a later `--deliver-only` retry refused the real brief because its recorded
  run ID no longer matched the block. The preview now reserves its own namespace before gathering, points
  gather's output and the runner's data paths there, and copies retained legacy inputs before any run-ID
  upgrade, so the legacy upgrade happens on preview-local files.
- **Spend was recorded for compose attempts that never launched a model.** A preview that failed to
  allocate its folder appended the per-run estimate to the usage ledger, which could refuse the next
  legitimate run at the monthly cap. Charging now follows an invocation callback: zero for preparation
  and allocation failures and for an OS launch refusal, one per launched child including timeouts and
  non-zero exits.
  Verification: 590 tests passed in the project venv (18 new cases in `tests/test_preview_inputs.py` plus
  the dry-path cases); four of those fail against the pre-fix source with changed canonical hashes and
  `assert 8 == 0`. Ruff clean. Two fresh-session read-only audits: the first raised the input-isolation
  and spend findings above, the second returned no actionable findings and confirmed the canonical pair,
  delivered brief, claims ledger and retained archives are byte-identical after both successful and
  failed previews. The README's `--dry` wording still says nothing reaches Discord, which was already
  untrue for failure alerts before this change; unchanged here.

## 2026-11-21

### Added

- **NQ session-range volatility estimate in the brief (enabled 2026-11-21).** A pre-session forecast of the
  next full CME session's high-low range in index points: causal 400-observation log-range regression,
  empirical 10–90 bounds from training residuals, either-side extrapolation allowed, deterministic
  nearest-five-point rendering inserted before brief validation, gated on `MARKET_BRIEF_HAR_ENABLED=1` and
  configured by `MARKET_BRIEF_NQ_PARQUET`. No fallback figures: a missing, stale or short history renders
  `omitted — <reason>` and says why.
  Verification: 572 tests passed in the project venv (52 HAR regressions); real-data aggregation matched the
  2,396 frozen research sessions; repeated estimates matched; source checksum unchanged.

### Fixed

- **Clip at the training maximum removed.** It substituted a historical extreme for the model's answer and
  built the band around the substitute — on a record-volatility session it returned 1466.43 where the model
  said 1480.66. Forecasts outside the observed range now stand, marked `outside training range`.
- **`MARKET_BRIEF_HAR_MAX_STALE_SESSIONS` removed.** A positive allowance published a forecast built from
  inputs one session stale as though it were current. No missing eligible session is tolerated; the variable
  now has no effect.
- **Double rounding corrected.** A single half-up step to the nearest five points; 792.5 renders 795, not 790.

### Known gaps

- Two read-only audits; the second ran on a different model and returned no actionable findings. Residuals are
  fitted, not independent calibration data; partial-session extrema and vendor continuous-contract provenance
  remain limitations. The `--dry` run that rewrote an archived brief was fixed on 2026-11-22 (see above).

## 2026-11-20

### Added

- **Run provenance from gather to delivery.** A UUID4 run ID now connects the data
  JSON, compose input, a one-line Discord subtext footer and the run/compose-ok
  logs. Retention uses the ID instead of a minute-resolution key, so same-minute
  gathers are distinguishable. Reuse preserves the ID, legacy archives remain
  readable, and legacy data is retained before an ID is assigned for recomposition.
  Validation and delivery reject mismatches; an old brief is never retroactively
  labelled. The footer counts against the unchanged 5,200-character ceiling.
  Verified with 478 passing tests, including same-minute retention, and a real
  compose/validate/Discord-preview dry run using an existing gathered block;
  the JSON, Markdown input, brief and log carried the same ID. No messages posted.

### Fixed

- **Comment-like diagnostics could suppress failure alerts.** Alerts now use
  bounded literal splitting rather than brief parsing, so an HTTP error body
  that looks like a comment cannot prevent the notification.
- **Run-identity audit findings (2026-11-20):** validation and Discord now share
  strict comment removal and check the visible footer trace; delivery rejects
  untraced legacy briefs unconditionally; fresh execution IDs distinguish retries
  while preserving the authoritative data-block ID and existing brief labels.
- **A single long paragraph could break a post part-way.** Discord caps a message at 2,000
  characters and the splitter only broke between lines, so one oversized paragraph failed after the
  earlier chunks had already been sent. Oversized lines are now split at whitespace (hard-split only
  when a single word is longer than the limit), a carried fenced block is closed and reopened with
  its language tag, and every chunk is checked before anything is sent — an unfit chunk fails the
  destination without posting a prefix. Chunk boundaries are unchanged for all 121 archived briefs.
- **A retry after a partial send duplicated what had already arrived.** Delivery recorded a
  destination as done only when every chunk landed, so a failure on chunk two resent chunk one.
  Acknowledgements are now recorded per chunk, bound to the destination and a fingerprint of the
  exact brief, and a retry resumes from the first outstanding chunk. Rows written before this change
  keep their meaning and are never reinterpreted as chunk acknowledgements. A timeout with no
  acknowledgement is treated as unacknowledged — a remote accept whose response was lost can still
  duplicate rather than omit, which is the deliberate direction.
- **A failed run can no longer publish an unfinished brief.** The first attempt at this fix
  (recovering a brief when the writer ran out of turns) checked only that the brief and ledger were
  recent, so an audit reproduced an unfinished draft plus a malformed ledger reaching delivery with
  the run exiting 0. Replaced by an ownership contract: each attempt writes into its own
  `state/compose-attempts/attempt-*/` directory that is never reused; the brief must end with an
  attempt-specific marker; the ledger must parse as an array of objects with non-empty `claim`,
  `source` (an HTTP(S) URL) and `retrieved` (YYYY-MM-DD); `validate.check` now rejects an empty
  section body or a missing footer. Only after all of that passes does the run write
  `complete.json` (attempt, child exit, artifact paths and SHA-256) and promote the checked bytes to
  `briefs/<date>.md` and `state/claims-<date>.json`. A non-zero child exit is recoverable only then;
  an exit-zero child is subject to the same checks, and timeouts stay fail-closed. The log
  distinguishes "hermes exit 0", "recovered after a failed child (complete attempt)" and "failed".
- **The completion marker no longer counts against the 5,200-character ceiling.** Metadata is
  stripped before the length and content checks; a brief of exactly 5,200 characters passes, 5,201
  does not. The marker never reaches a delivered message (pinned by a test).

### Changed

- **A late brief posts with a warning instead of being refused.** The delivery gate used to refuse
  whenever a release window or the opening bell fell between the pull time and the send time — which
  also refused a perfectly good morning brief because the machine woke late. It now posts, with a
  one-line banner at the top naming the pull and send times and what passed in between, and records
  that fact in the delivery ledger. Broken provenance — stamp unreadable, not the block's own stamp,
  prior day, or future — still refuses.
- **A failed run announces itself.** Any non-zero exit posts a short notice to the same production
  channels naming the stage, the reason and the exit code. It bypasses the freshness gate, is never
  suppressed by `--dry`, and cannot change the run's exit code; if the notice cannot be sent, that is
  logged. Weekends and holidays stay silent. Previously a failed run existed only as a log line and a
  scheduler exit code — a miss on 2026-11-19 went unnoticed for a day.
- **Bad data costs its section, not the brief.** A metric that fails its cross-check, or a source that
  errors, is marked unpublishable in the data block; if the brief publishes it anyway, that section's
  body is replaced with "Unavailable: <metric> — <reason>" and the post goes out. A claim copied
  outside its section is removed one line at a time, and an emptied TL;DR becomes "Unavailable: see
  sections." Every removal — the exact text, its offsets, the replacement and the reason — is written
  to the run log and to a `validation` row in the delivery ledger, and the original brief can be
  reconstructed from that record. The brief file on disk is never rewritten.
- **The freshness stamp is checked, not decorated.** `validate` now parses `*Data pulled … ET*` and
  requires it to match the gathered block's `as_of_et` verbatim; a missing, unparsable or mismatched
  stamp stops validation (exit 5). `deliver_production` and `deliver_test` re-check freshness
  immediately before sending, reusing the standalone stale-check's release/market-open boundary
  policy, and refuse a prior-day or future stamp. "Could not determine freshness" is its own
  refusal, never a pass, and `--force` does not override it. Verified against live artifacts: a
  matched 9:59 AM block passed the stamp check and was then refused at 10:25 for crossing the 10:00
  release window.
- **An unavailable gamma read can no longer be published as a regime call.** A GEX failure of any
  shape — symbol-level error, missing chain, nested warning — is normalized by `run_brief` and
  carried into validation, which requires the disclosure inside the Regime read section and rejects
  a gamma regime/direction/flip claim anywhere in the brief. An unrelated "unavailable" sentence no
  longer satisfies the check.
- **The writer is told to write once, not to whittle.** The compose prompt previously gave only
  the 5,200-character ceiling, so a long draft was trimmed with 20+ `patch` edits — 23 of them on
  11-19, against 11-12 on a normal day. It now aims at `brief.target_chars` (4,800, a new setting)
  and is told to write each file in one `write_file` call and leave it.
- **The title-line date is the playbook's, unpadded.** `run_brief` and `compose` built the expected
  date with `%d`, so the machine expected `Sat December 05, 2026` while the playbook writes
  `Sat December 5, 2026` — every brief dated the 1st to the 9th would have been rejected. One shared
  helper now builds the unpadded date, and a zero-padded title is tolerated rather than fatal.
- **The prompt states the title-line format.** The 11-19 brief opened `Thu Nov 19, 2026`; the
  playbook requires the full month, and validation rejects the abbreviation. The writer now gets
  the exact shape instead of having to infer it from `playbook.md`.

## 2026-11-18

### Changed

- **The repository now reads as a product, not a working copy.** `CURRENT-BEHAVIOUR.md`
  became `DATA-SOURCES.md` and lost its internal framing (it opened as a pre-rewrite
  contract for a migration an outside reader has never heard of); the retired-card section
  keeps its lesson and loses the module history; "MFFU", "CMTMS", "Discount Bloomberg" and
  the old dashboard are gone from the prose, the comments and the calendar header.
- **README gained a real setup path**: Python version, dependencies, the Hermes requirement
  for the compose step, a table of the four credentials and which two are required, the
  runtime-folder resolution order, and a `--dry` command that proves the chain works.
- **`settings.example.toml` added** — every setting with its default, since the whole file
  was previously undocumented.
- **A plain clone now runs without configuration.** The runtime root falls back to
  `<repo>/runtime` (gitignored) when there is no sibling workspace runtime, instead of
  resolving outside the repository. `scheduled/run-brief.ps1` asks `config` for the path
  rather than assuming a layout.
- **`AGENTS.md` cut from 55 lines to a pointer.** It was a near-verbatim copy of `README.md` —
  pipeline, rules, storage, exit codes — so two copies of the same contract were free to drift.
  What remains is what a coding agent actually needs and cannot get elsewhere: `README.md` is
  authoritative, the compose step never posts, never invent a number, and a failed validation is
  not published. Workspace-wide rules stay outside this repository.
- **README documents the missing-calendar behavior.** A missing `market_holidays.yaml` warns
  and continues rather than refusing to run; that fact used to live only in `AGENTS.md`.

### Removed

- **`BACKLOG.md` deleted.** The file existed only to announce that it was empty, and pointed at
  a to-do list outside this repository, which no reader here can see. Its content was internal
  housekeeping in a public repo. The retirement rationale is in the 2026-11-17 entry below; the
  file itself remains in git history.

## 2026-11-17

### Fixed

- **A market holiday could make fresh Treasury data read as STALE.** Staleness counted weekdays, so
  the morning after a holiday the previous session's closing file looked a day old. It now counts
  **market sessions**, excluding weekends and the ten US market holidays (including Good Friday, and
  observed-date shifts when a holiday lands on a weekend). A false alarm on the data-quality flag is
  worse than no flag: it teaches the reader to ignore the one warning that matters.
- **A degraded options chain said something had failed without saying what.** The warning now names
  the affected view (`near_term` or `full_chain`) and the expiries whose fetch failed, so a clean
  view can no longer read as a symbol-wide problem.
- **Two headlines were fetched and never printed.** `finnhub_news` kept 14 general headlines and the
  renderer printed 12. All collected headlines now reach the brief; a cap, if ever needed, must say
  how many were withheld.
- **The source cross-check validated a re-download instead of the published number.** A feed could be
  correct at 06:01 and wrong at 06:00 and still pass. The check now compares the samples the brief
  actually used; a re-download happens only with nothing to compare, and says so.

### Removed

- **`BACKLOG.md` retired: 170 lines down to 26.** Every remaining entry was fixed, moot, or too
  small to keep tracking, and two sections already had a better owner — the ISM / Fed-speaker
  sweep is a run-time procedure documented in `playbook.md` step 2, and the calendar entries are
  in `t1_calendar.yaml`. Open work for this project now goes on the operator's single workspace
  to-do list, which is the one list that gets read. The four still-real imperfections
  were carried over there rather than dropped; the full reasoning for every closed item stays in
  git history.

### Fixed

- Two documents described `brief-live` as a live consumer of `gather.py` ("so playbook.md and
  brief-live keep working"). That dashboard was retired with CMTMS and no longer exists; the
  statements now say what is actually true and record that it is gone.

### Added

- `briefs/2026-11-17.md` — the scheduled brief, archived.

## 2026-11-16

### Changed

- **Live on a schedule.** The first scheduled run fired at 07:35 Chicago and exited 0:
  compose produced 5,189 bytes, validation passed, 22 sourced claims were recorded,
  and 4 messages went to each of the two production webhooks. Both ledger entries
  are present, so the duplicate guard is working on the real path.
- `.gitignore`: `briefs/2026-11-15.md` is excluded. It was a Sunday dry run of
  compose/validate that was generated but never posted, so it is not part of the
  archive — that folder holds posted briefs only. The file is left on disk.

## 2026-11-14

### Added

- `run_brief.py`: one entry point that runs gather, compose, validate and deliver
  as separate steps, each with its own exit code so a failure is visible to Task
  Scheduler.
- `compose.py`: narrative generation through Hermes headless, restricted to the
  `web` and `file` toolsets, so the writer has no terminal and no Discord access.
- `validate.py`: structural checks before delivery — length ceiling, canonical
  section order, freshness stamp, no links, date match.
- `deliver.py`: Discord delivery with a ledger that refuses to post the same
  brief twice. Production fans out to every configured webhook; test mode posts
  to a single channel through the bot.
- `market_holidays.yaml`: NYSE full-day closures for 2026 and 2027 plus early
  closes, taken from the exchange's published calendar.
- A claims ledger per run: each hard factual claim with the URL it came from,
  kept out of the brief itself.
- GEX coverage reporting: expirations requested and failed, contracts, open
  interest used, and the share of open interest the flip repriced.
- `AGENTS.md`: the project's operating contract for agents.
- Delivery ledger records each destination separately, keyed by a SHA-256
  fingerprint of its webhook URL. A retry after a partial failure re-sends only
  the destinations still missing.
- `post_discord.sanitize()` scrubs webhook URLs, request paths and bare
  token-shaped strings from any text before it is logged or recorded.
- `tests/test_delivery.py` and `tests/test_compose_env.py`: first tests covering
  the delivery path and the compose environment.

### Changed

- Operational files moved out of the repository. Gathered data, logs and
  credentials now live under `runtime/market-brief/`; the repository holds code,
  tests, docs and the brief archive.
- Paths resolve from the project root and the runtime root, never the working
  directory.
- The compose step is instructed to write the brief in one pass and make at most
  two edits.
- The playbook gained a two-source rule for hard specifics (counts, names, deal
  sizes) and now names `GAMMA READ UNAVAILABLE` alongside `CHAIN INCOMPLETE`.
- The compose subprocess no longer inherits the parent environment. Keys declared
  in the runtime `config/.env` — webhooks, Finnhub, FRED, Tradier — and anything
  matching `DISCORD_WEBHOOK*` are removed before launch. `config.env_keys()`
  reports which keys came from that file, so the filter cannot go stale when a new
  secret is added.

### Fixed

- A failed expiration request returned an empty chain, was indistinguishable from
  an empty one, still counted toward `n_expirations`, and never entered the
  open-interest denominator — so the drop alarm could not see it. It now marks
  the view `degraded` and withholds regime, flip and walls rather than publishing
  an understated number.
- The flip is withheld when its repriced contracts cover less than 98% of usable
  open interest.
- The stale-block check read data blocks from beside the script, so it silently
  stopped finding calendar releases once data moved to the runtime root. It now
  reads the runtime location and falls back to the legacy path.
- Spot source (`last` or `close`) and its timestamp are recorded instead of
  discarded.
- A webhook failure could write a working token to the log: only the interpolated
  URL was redacted, while `{e}` carried requests' `HTTPError` text containing the
  full token-bearing URL. Failure text is now sanitized everywhere it can reach a
  log or the ledger, and non-2xx responses raise a status code plus fingerprint
  instead of `raise_for_status()`.
- Partial delivery was recorded as complete: with two webhooks, one success and one
  failure wrote `status: ok`, exited 0, and the retry skipped the failed
  destination while `--force` duplicated the successful one. Now any outstanding
  destination returns failure (exit 7).
- `pytest` could not run at all — three script-style test files called `sys.exit()`
  at import, aborting collection with `INTERNALERROR`. Guarded behind `__main__`;
  the suite now collects and passes.

### Known gaps

- The options provider supplies no greeks timestamp; their age is reported as
  unknown rather than estimated.
- Open interest is end-of-day, so walls describe the prior session's positioning.
- The dealer side of each contract is inferred by convention, never reported.
- A failure part-way through a single destination's chunk sequence re-sends that
  whole destination on retry, so its earlier chunks can appear twice. The ledger
  tracks destinations, not individual messages.
- The sanitizer redacts any 60+ character token-shaped string, so a long
  identifier in a ledger detail can be over-redacted. Erring toward redaction is
  deliberate.
- The compose `file` tool's readable-path boundary has not been probed. The
  environment filter is verified; what the file tool can reach is not.
- Holiday coverage stops at 2027. Extend `market_holidays.yaml` before then.
