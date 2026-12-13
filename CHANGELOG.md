# Changelog

All notable changes to this project will be documented in this file following
the [Keep a Changelog](https://keepachangelog.com/) format.


## [Unreleased]

## [0.1.6] - 2026-12-13

### Changed

- `--set` values are read with pydantic-core instead of orjson. A value holding a byte that is not
  valid UTF-8, `NaN`, `Infinity` or a number too large to be finite stays the text given, as
  before.
- Runtime floors raised: `lib_log_rich>=8.3.1` and `lib_layered_config>=9.1.1`, the releases
  without orjson.

### Fixed

- On Windows, a child started by `NoScope` or `SystemdScope` with an environment that lacks
  `SYSTEMROOT` (an allowlist, or an empty mapping) died before doing any work (WinError 10106 on
  importing asyncio). Both scopes now add this process's `SYSTEMROOT` when the given environment
  lacks it, and nothing else; a `SYSTEMROOT` the caller passes still wins.

## [0.1.5] - 2026-11-18

### Changed

- `lib_layered_config>=8.1.0`: `DeployAction` (and `DeployResult`) are imported from the package
  root instead of the `lib_layered_config.examples` shim, which lib_layered_config 9.0.0 removes.

## [0.1.4] - 2026-11-12

### Changed

- lib_log_rich floor raised to 8.2.0, which backs off from an unreachable Graylog instead of
  stalling the logging queue.

### Fixed

- A failure while shutting down logging no longer replaces the command's result: `main()` used to
  end in a `RuntimeError` traceback ("Queue worker failed to stop within the allotted timeout") when a
  log sink such as an unreachable Graylog stalled lib_log_rich's queue, losing the exit code of a
  finished command. It now prints one warning on stderr and keeps the exit code.
- `notebooks/Quickstart.ipynb` installs the checkout it runs in, so CI's "Execute notebooks" job
  tests the commit under test. It used to install `git+https://github.com/...` every time, which is
  the pushed default branch, so a pull request's notebook run tested the code already there.
  Outside a checkout (a downloaded notebook) it still installs from GitHub.

- `logdemo` refuses a `LOG_*` variable lib_log_rich refuses (`LOG_CONSOLE_LEVEL=bogus`) with exit 78
  and lib_log_rich's own line, as `config` does. The demo reads the variables itself, so its
  `ValueError` reached `main()` and exited with the OS errno (22 on POSIX, 87 on Windows).
- The test suite no longer reads the app and host configuration layers of the machine it runs on.
  An autouse fixture points lib_layered_config's three app-root variables (`LIB_LAYERED_CONFIG_ETC`,
  `_MAC_APP_ROOT`, `_PROGRAMDATA`) at an empty directory under `tmp_path`, so a system-wide deploy
  (for example a `/etc/xdg/<slug>/config.d/99-*.toml`) can no longer fail tests locally while CI stays
  green. The subprocess tests in `test_logging_dotenv_isolation.py` dropped every
  `LIB_LAYERED_CONFIG*` variable and so read the real system layers; they now keep the redirect.
- `logdemo` works with lib_log_rich 7.0, which takes a `ConsoleTheme` member rather than a string
  (it failed with `AttributeError: 'str' object has no attribute 'value'`). `--theme` offers
  lib_log_rich's own theme list, so an unknown name is a usage error (exit 2) instead of the
  library's `ValueError` reaching `main()`, whose exit code was the OS errno (22 on POSIX, 87 on
  Windows).
- The test suite no longer reads the developer's own user configuration layer. `user_layer_in_tmp_path`
  is now autouse and points the user layer (`XDG_CONFIG_HOME`, `LIB_LAYERED_CONFIG_MAC_HOME_ROOT`,
  `_APPDATA`, `_LOCALAPPDATA`) at an empty directory under `tmp_path`; `HOME` is no longer redirected,
  because git and uv read it.
- The doctests under `src/` no longer run against the machine's configuration layers: a fixture in
  `tests/conftest.py` never reaches them. The two layer redirects now live in a rootdir `conftest.py`,
  their variable lists in `tests/layer_roots.py`; pyproject sets `testpaths` to include `src` and
  `tests` (which keeps the root `conftest.py` out of doctest collection), adds `tests` to `pythonpath`
  and pyright's `extraPaths`, and gives pyright an execution environment rooted at `tests/`. A test
  checks that every doctest collected from `src/` gets both redirects.
- Three `config` display tests in `tests/test_cli_config.py` compare the shown SMTP hosts exactly
  (the parsed JSON value, or the whole `smtp_hosts = [...]` line) instead of searching the output for
  a host substring, which also matched `xsmtp.test.com:5870`. The substring form was what CodeQL
  flagged as `py/incomplete-url-substring-sanitization`.

## [0.1.3] - 2026-10-24

### Changed
- Raise the btx_lib_mail floor to 4.6.0.

## [0.1.2] - 2026-10-12

### Added
- Python 3.15 is a supported version: declared in the classifiers, so CI and `make test-all` run it.
- `uv.lock` is committed, and `[tool.uv] exclude-newer` sets a cooldown that keeps releases younger
  than it out of the lock. CI installs exactly the locked tree on push and pull request; the nightly
  scheduled run still resolves afresh to catch upstream breakage early.

### Changed
- The install section explains why installing with uv protects against supply-chain attacks and why
  a plain `pip install` from PyPI does not.

## [0.1.1] - 2026-10-12

### Fixed
- **A digit-only `.env` value no longer stops the program at startup.** lib_layered_config 7.1
  reads an unquoted `.env` or environment value that spells a number losslessly as an int, so
  `LIB_LOG_RICH__SERVICE=2026` reached `LoggingConfigModel` as `2026` and failed with
  `Input should be a valid string`; the same held for `EMAIL__LOCAL_HOSTNAME=10`. Both models now
  turn such a number back into the text the operator wrote. Numeric settings still read as
  numbers and invalid values are still refused.

### Changed
- **Synced with bitranox_template_py_cli 2.4.0** (a three-way merge from the template of
  2026-08-27, the version this app last matched before the 2.0/2.1 fixes were ported by hand). The
  hand-ported fixes are replaced by the template's own versions; what only this app has stays: the
  coordinator kernel and graph A, the `graph-a`, `run` and `notify-test` commands, `hello`/`fail`/
  `logdemo`, `config.d/60-kernel.toml`, the policy and schema files and their dependencies.
- `EmailConfig` is a subclass of btx_lib_mail's `ConfMail` (`btx_lib_mail>=4.0.0`). The Python
  field names follow ConfMail (`smtphosts`, `smtp_use_starttls`, `smtp_timeout`); the keys in the
  configuration files stay the same.
- An unknown key in `[email]` or `[email.attachments]` is refused (exit 78), with one `Error:` line
  per problem that names the file key (`email.timeout`, not `email`); `notify-test` and the `run`
  subcommands that send mail report an invalid `[email]` section the same way.
- New `[email]` keys: `starttls_verify`, `local_hostname`, `delivery_deadline`,
  `recipient_max_count`, and `attachments.max_count`.
- A delivery error keeps the library's message; it is no longer replaced when it contains a word
  such as "password".
- `config --profile` checks the logging configuration with `lib_log_rich.validate_config` and
  refuses what `config` without a profile refuses.
- A `--set` value appears in the `config` output with the source `cli`.
- `send-notification` no longer offers `--raise-on-missing-attachments`; it takes no attachments.

### Fixed
- The `graylog_endpoint` and `rate_limit` notes in `.env.example` and `90-logging.toml` said a
  `host:port` or `100:60` string makes every command exit 22. It does not: `info` still runs
  (exit 0) and the commands that read the configuration exit 78. The notes now say that only the
  native `LOG_GRAYLOG_ENDPOINT` and `LOG_RATE_LIMIT` variables take that form.

## [0.1.0] - 2026-10-08

### Fixed
- **A refused `LOG_*` variable no longer disables every command (exit code change).** A value
  lib_log_rich refuses in a `LOG_*` environment variable (`LOG_CONSOLE_LEVEL=bogus`) made every
  command, `info`, `hello` and `config-deploy` included, exit 22 with `ValueError: Unknown log
  level: 'bogus'`, while the same line in the `--env-file` never reached logging and every command
  ran with exit 0. Logging now reads `LOG_*` from the `.env` too (see the next entry) and falls
  back to its defaults, hiding every `LOG_*` variable for that start (and putting each back
  afterwards) only when the defaults are refused with them. A refused `LOG_*` value, in the
  environment or the `--env-file`, now makes only the commands that read the configuration
  (`config`, `send-email`, `send-notification`, `notify-test` and the `run` subcommands) exit 78,
  and the others run with exit 0. So for a script the change is 22 to 0 or 78 for the environment,
  and 0 to 78 for the configuration-reading commands with the `--env-file`. The 78 carries
  lib_log_rich's own message, `Error: lib_log_rich: Unknown log level: 'bogus'`, which may name
  neither the variable nor where it was set. A refused `[lib_log_rich]` value leaves every valid
  `LOG_*` variable in force for the fallback: only a refused variable hides them.
- **A `.env` reaches logging and nothing else.** The logging setup called lib_log_rich's
  `enable_dotenv()`, which copied every line of the nearest `.env` into the process environment,
  so a later configuration load (`config --profile`, the deploy's permission read) took an
  app-prefixed `.env` line for the environment layer: a prefixed
  `AGENTDAG___LIB_LAYERED_CONFIG__DEFAULT_PERMISSIONS__USER_FILE=400` in the working directory
  refused `config-deploy` even under `--env-file`, and every other line (a token included) sat in
  the coordinator's own environment. Logging now copies only the `LOG_*` lines, never over a
  variable that is already set, and reads them from the `--env-file` when one is given; otherwise
  from the nearest `.env` up to the project root, without changing directory and passing over a
  directory it cannot read. A `.env` that is not UTF-8 no longer stops logging from starting.
  Other `.env` lines (`DEVELOPMENT_MODE=1` included) no longer reach the environment; set such a
  variable in the environment itself.
- **An invalid `[lib_log_rich]` value no longer disables every command.** A value lib_log_rich
  refuses (`rate_limit = "100:60"`, `queue_maxsize = 0`, an unknown `console_level`) exited 22
  with pydantic's multi-line report from every command, `config-deploy --force` included. It is
  now a configuration failure like a broken file: logging starts with its defaults, `config`,
  `send-email`, `send-notification`, `notify-test` and the `run` subcommands refuse with exit 78
  and one line per problem (`lib_log_rich.rate_limit: Input should be a valid tuple`), and the
  other commands run. `InvalidLoggingConfigError` (a `ConfigurationError`) is what the logging
  setup raises for it.
- **The documented `.env` and environment syntax for logging tables and SMTP hosts works.**
  `.env.example`, `defaultconfig.d/90-logging.toml` and the README still showed `LEVEL=style` /
  `field=regex` pairs and a comma-separated `SMTP_HOSTS`, but a comma-separated value arrives as
  ONE string in both layers: a logging table that was refused, or one bogus SMTP host. They now
  show a JSON object or array (unquoted in `.env`, shell-quoted in the environment) or one key
  per entry (`LIB_LOG_RICH__SCRUB_PATTERNS__API_KEY=.+`), and say how an unquoted value converts
  under lib_layered_config 7: `true`/`false` arrive as booleans, `null`/`none` as None (not for a
  secret key such as a password), a JSON array or object parsed, a number that converts back to
  the same text as a number, anything else as text; quote a value to keep it text.
- **An invalid `[email]` section is a configuration error.** `send-email` and `send-notification`
  let the `ValidationError` escape to `main()`'s catch-all, which exited 22 with pydantic's
  multi-line report and documentation URL; `notify-test` and a run whose `kernel.notify` is
  `mail` did the same through the mail sink. They now exit 78 with one line per problem,
  `Error: Invalid configuration: email.<key>: <reason>` (an `[email.attachments]` setting is
  named by its nested key), never showing the refused value. An invalid option value
  (`--timeout -5`) still exits 22, now in the same one-line form (`Error: Invalid option value:
  ...`). `adapters.email.config.describe_validation_error` renders those lines.
- **`[lib_layered_config.default_permissions]` now takes effect, and only the configuration
  files decide it.** The per-layer modes were read, but only `enabled` was ever used, so
  `--set lib_layered_config.default_permissions.user_directory='"0o750"'` still produced a `0o700`
  directory. `config-deploy` now hands its options and any `--set` of the section to
  lib_layered_config, which deploys each target with its configured directory and file mode
  (`--dir-mode`/`--file-mode` still win) and reads the section itself: from the bundled defaults,
  the configuration files the deploy does not overwrite and the environment, never from `.env`
  (nor `--env-file`). So a `.env` in the working directory can neither change a deployed mode nor
  block a deploy, `config-deploy` no longer needs the configuration the root loaded (it runs
  without a warning when that did not load), and `config-deploy --force` replaces a deployed file
  that does not parse or holds a bad value without further options. A malformed or out-of-range
  mode, a bare integer (TOML `user_file = 400` is decimal 400, i.e. `0o620`), an unsafe mode, a
  non-boolean `enabled`, a section that is not a table or an unknown key stops the command with
  exit 78 before anything is written: one `Error:` line per problem naming the key and where it
  was set (`(source: override)` for a `--set`), then, for a configured value, a hint that both
  `--dir-mode` and `--file-mode` deploy anyway. It used to fall back to the default silently.
  "Deployed configuration" is logged after the deploy, not before it.
- **A broken configuration file no longer disables every command.** The root group loaded the
  configuration before any subcommand option was parsed and let a load error escape, so a
  malformed `config.toml` made every command, `--help` and `config-deploy` (the command that
  replaces the file) exit 1 with empty stdout. The root now records the failure
  (`adapters/cli/config_load.py`); `config`, `send-email`, `send-notification`, `notify-test` and
  every `run` subcommand refuse with exit 78 and one line naming it, while `info`, `hello`,
  `config-generate-examples`, `graph-a` and help still run. `config-deploy` runs too: it reads
  nothing from that configuration (see the `default_permissions` entry), so `config-deploy --force`
  replaces the broken file. An unreadable
  file takes the same path, and so does an `--env-file` that is not UTF-8 (the line names the
  file). `--traceback` prints the loader's chained traceback before the line. What the command
  line gets wrong is checked BEFORE loading, so a broken file cannot hide it: a malformed `--set`
  or an invalid `--profile` name is a usage error (exit 2) for every command (see Changed). So are
  two `--set` values that give one key a value and put a key under it (`--set a.b=1 --set
  a.b.c=2`), which escaped as a `TypeError` in one order and silently dropped the earlier value in
  the other; give a whole table in one `--set`. Any other exception from the loader is a bug and
  propagates as one instead of being reported as a configuration error. `config --profile X`
  reloads with the root's `--env-file` instead of searching for another `.env`.
- **`click` is a declared dependency.** The package imports it directly (`adapters/cli/main.py`,
  `commands/config.py`) but only had it through rich-click. A new test fails when a runtime import
  is missing from `[project].dependencies`.
- **A non-UTF-8 path no longer crashes output, and the console fallback degrades only what it
  must.** `safe_console.encode_safe` skipped its check for utf-8/16/32, but a lone surrogate (a
  filesystem byte decoded with `surrogateescape`) encodes in none of them, so
  `config-generate-examples` into such a directory wrote its files and then exited 1 on the path
  echo. Once any character failed, the fallback also rewrote every known glyph in the text,
  including ones the stream could print. The fallback is now a registered codec error handler: the
  codec calls it for exactly the characters it rejects, which become their ASCII form or, when
  the table has none, whatever the stream's own error handler writes: under Python's UTF-8 mode
  or a C/POSIX locale stdout uses `surrogateescape`, so a non-UTF-8 path prints byte-exact and
  still names the directory on disk, and stderr (`backslashreplace`) spells such a character
  out. Only a `strict` stream gets `?`.
- **No more `SystemExit: N` on stderr.** Every command that exits deliberately with a code (the
  config and email commands, and `run`, `graph-a` and `notify-test`) raised a bare `SystemExit`,
  which `main()`'s catch-all branch printed as `SystemExit: 22` (or `78`, `69` ...) after the real
  message, text that reads as a crash. The config and email commands now exit through click's
  context (`ctx.exit`), and `main()` returns the exit code rich_click's `main()` hands back instead
  of discarding it; the kernel and Graph A commands keep raising `SystemExit` with their exit code,
  which `main()` now returns without printing it. The exit codes themselves are unchanged.
  `typed_click` gains a typed `get_current_context` wrapper. A send result is handled in the
  delivery `try`'s `else` and `config-deploy` re-raises click's `Exit` before its catch-all, since
  `Exit` subclasses `RuntimeError` and would otherwise be reported a second time as "SMTP delivery
  failed" or relabelled a deploy failure.
- **`build_testing()` can run a command.** The in-memory logging initializer was a no-op while every
  command binds job context onto the lib_log_rich runtime, so any command under the testing
  composition raised `RuntimeError('lib_log_rich.init() must be called before using the logging
  API')`. It now starts a quiet runtime (no journald, event log, Graylog or queue; console at ERROR;
  no `.env` loading), and the test fixtures that build services use it rather than production
  `init_logging`, whose queued INFO lines raced into a test's captured stderr.
- **`build_testing()` reads `[email.attachments]`.** The in-memory email config loader validated
  the `[email]` section without flattening its `attachments` table, so every attachment setting
  stayed at its default under the testing composition and a test of warn mode
  (`raise_on_security_violation = false`) ran in strict mode. It now uses the production loader,
  which is pure, and a port contract test pins that both read the table alike.
- **Tests no longer pass or fail by order or by machine.** An autouse fixture shuts the
  lib_log_rich runtime down and restores the root logger's handlers, level and propagate flag after
  every test; production `init_logging` attaches a stdlib handler and raises the root level, which
  `runtime.shutdown()` does not undo. A second autouse fixture resets rich-click's colour and width
  globals, which it reads once at import (from `GITHUB_ACTIONS` and the terminal), so CI and a
  79-column Windows runner render CLI errors the same as a developer machine.
- **`[email.attachments] max_size_bytes = 0` disables the size check, as documented.** EmailConfig
  read 0 as "no limit" (None), but the send passed None to btx_lib_mail, which reads None as "use
  the settings", and its settings default to 25 MiB: a larger attachment was still refused. The
  send now hands btx_lib_mail settings that carry this repo's limit, so 0 means no limit.
- **`email.smtp_hosts` and `email.recipients` set to nothing mean not configured.** A bare YAML
  key or an environment `null` was refused as "Input should be a valid list" for both settings.
  Both now read `None` as an empty list.

### Removed
- `adapters.config.permissions` as a whole: `parse_mode` (whose silent fall-back to the default
  was the bug), `get_permission_defaults`, `get_modes_for_target` and the `PermissionDefaults`
  model. lib_layered_config reads and validates the section now; a caller that wants the
  settings uses its `deploy_permissions_from_config`.

### Security
- **`config-deploy` refuses unsafe and malformed modes.** `--dir-mode -1` passed the unbounded
  octal parser, and a decimal integer in the configuration was read as a mode (`user_file = 444`
  deployed `config.toml`, the file holding the SMTP password, at `0o674`). `--dir-mode`,
  `--file-mode` and every configured mode now accept only a plain octal literal in `0`..`0o7777`,
  and refuse the setuid/setgid/sticky bits, group and world write, an execute bit on a file, a
  directory without owner `rwx` and a file without owner `rw`, naming each offending bit; nothing
  is written. The rule is lib_layered_config's. Migration: quote configured modes
  (`user_file = "640"`) and use the `0o` prefix in environment variables and `--set`.
- An email attachment allow or block list given in a form it cannot be read in is now refused
  instead of silently ignored. A comma-separated value (`.pdf,.txt` in an environment variable or
  `.env`) arrives as one string, and the validators turned any value that was not a list into
  "not configured", so btx_lib_mail's default lists applied in place of the configured ones. A
  list or tuple is read as its items (an empty one still means not configured), a set is kept as
  given, an empty value means not configured, and anything else fails validation naming the
  setting and the accepted form (a JSON array such as `[".pdf", ".txt"]`). `smtp_hosts` and
  `recipients` no longer turn a tuple or another non-list value into an empty list. The shipped
  `50-mail.toml` and `.env.example` documented the comma form for all six list settings; they now
  show the JSON-array and per-index forms.

### Added
- `[kernel] tools` and `[kernel] permission_mode`: the tool surface a run hands its nodes. `tools`
  is the set passed as the SDK's `allowed_tools`, the six a node needs to read a repo, change it
  and run something by shipped default; `permission_mode` is what the provider's CLI does with a
  call no hook denied, `dontAsk` by shipped default or `bypassPermissions` - whether the provider
  CLI actually honours `bypassPermissions` in this headless configuration, rather than silently
  downgrading it to `default`, was not established. Both are run settings like the denylists -
  resolved once at `run start`, written into `state.json`, and read back by the background child,
  a `resume`, an `approve` and a `retry` - so a value given by `--set`, an environment variable or
  a profile binds the whole run. Neither closes anything: `allowed_tools` auto-approves rather than
  bounds, and the CLI consults a `PreToolUse` hook's decision before it evaluates permission rules
  at all, so `deny_bash`, `deny_tools` and the write-set and read-confinement hooks refuse exactly
  the same calls under either mode, which is read at source in the bundled CLI and stated by the
  SDK's own docs rather than measured live. Widening `tools` removes no prompt either, since
  neither offered mode prompts: naming a tool auto-approves it, and omitting one closes nothing,
  under either mode. Only the two modes an unattended run can dispatch under are offered: `plan`
  executes no tool, `default` and `acceptEdits` fall back to asking and a headless call with no
  approval surface auto-denies rather than stalling (read at source, not measured live), and
  `auto` hands the decision to a model classifier. `tools = []` is refused by name, unlike an
  empty denylist, and not because it would leave a node toolless - the SDK writes the flag only
  for a non-empty list, so `[]` passes no `--allowedTools` at all and is at least as permissive
  as naming one. A blank value is refused for both keys.
- `plan-goal --arg workspace=DIR`: a second isolation root. The plan works in an operator-supplied
  directory instead of a worktree the run owns, so the tree it changes outlives the run and sits
  where the operator can see it, while the run directory still holds every node's bookkeeping. A
  dispatch is bounded by both roots and by nothing else: the write hook contains against each and
  grants the workspace whole, a working directory under it is named by its absolute path in the
  dispatch key and in the node's artefact refs, and a directory under neither root is still refused
  before anything is dispatched. The path is resolved where the argument is accepted, because a
  containment check against an unresolved relative path inspects the process's own directory and
  passes; that is also what makes the value persisted in `state.json` absolute, so a background
  child or a resume re-validates the same directory rather than re-resolving against its own
  working directory. A blank value is refused rather than read as "no workspace", and a path that
  is missing or is not a directory is refused before the first node spends anything, never created.
  What it costs is recorded rather than implied: the isolation scan compares the run directory
  alone, so a workspace is a region no scan judges, and every scan states the roots it did not
  cover in its own `unwatched_roots` key fact - on the journal's result line, where a verdict is
  read, and empty on a run with no workspace so a fold never has to read an absent key as "covered
  everything". The dispatch key carries it too, so a scan of a workspace run can never be
  replay-served from one without. A workspace inside the run directory is refused, since the scan
  would watch it and every write the plan made there would read as a stray write.
- `[kernel] gate_command`: the argv every gate node runs, `["make", "test"]` by shipped default.
  It is a run setting like the denylists - resolved once at `run start`, written into
  `state.json`, and read back by the background child, a `resume`, an `approve` and a `retry`, so
  a command given by `--set`, an environment variable or a profile binds the whole run rather
  than only the process that typed it. A plan cannot choose it: the gate is the step the agent
  that wrote the change has no say over. Its blank-versus-empty rule is the opposite of the
  denylists': an explicit `[]` is refused by name before any run directory exists, because there
  is no argv to run and the result would be a run with no gate, while a blank value falls back to
  the packaged command. `PYTHONPATH` joins `GATE_ENV_ALLOWLIST`, which a gate command that is an
  interpreter rather than `make` needs to reach a package not installed into it.
- `description` on every registered op, rendered into the planner prompt as a `does:` line beside
  its args and output contract. `gate:make-test` builds its own from the command this run wired,
  so a planner is told which gate will actually run instead of inferring one from the op name.
- `[kernel] deny_tools`: tool names every node is refused outright by a `PreToolUse` hook,
  `WebFetch`, `WebSearch` and `Task` by shipped default - the tools that reach the network or
  spawn a sub-agent. `allowed_tools` on the SDK is an auto-approval list, not a bound, so a deny
  hook is the only thing that closes a tool. The kernel's enforced boundary is now stated in one
  place in the README: tool writes contained to the write set, planner reads confined, Bash
  denylisted, network and sub-agent tools closed, and Bash named as the hole that remains.
- A stored record is served only to the node it belongs to (M3 Task 25). The journal key still
  carries no node id, so two nodes whose spec identity, brief, input and dependency prefix all
  match still share one; the replay index is now keyed by `(node id, key)`, so a second node
  hitting an existing key runs and gets its own record under its own name instead of being handed
  the first node's. Keying the index rather than only checking `node_id` at the serve site is what
  keeps replay pure: two records under one key means a lookup by key alone returns the last, and
  the first node would re-run work it had already done. The cost, stated: the shape this used to
  serve as dedup, a map listing the same item twice, now dispatches twice.
- `key_collisions` on the run summary line: every journal key that more than one NODE landed on,
  as `{key, node_ids}`. Several records from one node under one key (a retry, a crash-window
  redispatch) is the ordinary shape and is not reported. The property is OPTIONAL in
  `journal-line.schema.json`, so a run_summary line written before the signal existed stays valid.
- Graph A (fleet migration) baseline: `agentdag graph-a scratch` mirrors a list of real
  repositories into a scratch fleet, and `agentdag graph-a run` migrates every mirror in its
  own worktree, runs the project gate, tallies the outcome and pushes what passed after one
  console approval.
- `domain/graph_a.py` (records and pure decisions), `application/graph_a_ports.py` (the five
  ports plus the wiring record), `application/graph_a.py` (the graph as a deterministic
  program), `adapters/graph_a/` (git CLI, make gate, filesystem run store, Claude Agent SDK
  work node, console approve) and `composition/graph_a.py` (production wiring).
- `WireGraphA` port on `AppServices`, so the CLI receives the graph A wiring by injection
  instead of importing the composition root.
- `typed_click.argument`, completing the strictly-typed rich-click decorator facade.
- Per-node credential isolation: each work node runs against its own `CLAUDE_CONFIG_DIR`
  under the run store, holding its own copy of the login created owner-only in one step, so a
  node's token refresh lands in that copy and never in the operator's file, and parallel nodes
  never share one credential file.
- `agentdag graph-a scratch --refresh`, which deletes an existing scratch mirror and re-reads
  the real repository instead of silently reusing a stale one, through `GitPort.remove_mirror`
  so the read-only object files git writes are removed on Windows too.
- Neither scratch clone keeps a remote: the mirror does not point back at the real repository
  and a run's worktree does not point at the mirror, so a work node's reflex `git push` has no
  route into the fleet. A node with unrestricted Bash is not contained by that; containment is
  a sandbox, which the baseline does not have.
- Every push target is validated before the first node is dispatched, so a fleet naming a real
  repository is refused without spending a run and without asking anybody to approve a push
  that cannot happen. The apply step keeps the same check as its invariant.
- The coordinator kernel and its CLI, `agentdag run` (`start`, `status`, `records`, `resume`,
  `approve`): a journal (`journal.jsonl` plus an audit copy), a resumable run directory, a
  tier policy table resolving specs to model rows and executors, and a Claude Agent SDK
  executor with an allowlisted per-node environment and a per-node credential (an OAuth-token
  keyfile, or a private owner-only copy of the operator's own login). The kernel's primitives -
  work, gate, scan, map, reduce, stage, approve, apply - run the SAME `graph-a` workflow the
  M1 baseline runs, replay-pure across a crash or a suspend: a relaunch re-dispatches only what
  the journal shows never finished, and serves everything else from its recorded result.
- `agentdag run start` launches detached by default, under a real `systemd --user --scope`
  unit on Linux (measured live) or a plain child process elsewhere, so the command returns
  immediately; `--foreground` drives the same coordinator in-process, the path every test
  exercises. `agentdag graph-a ...` stays in the repo unchanged as the M1 baseline - the
  control this kernel is measured against until M5 compares the two.
- A `Sandbox` port (`application/kernel/sandbox.py`) and its `none` adapter
  (`adapters/kernel/sandbox_none.py`, wired by default): definition only - a container
  adapter is a later, deliberately parked task. `SandboxGuarantees` is stamped onto every
  dispatched node's record (`ResultRecord.sandbox`) at the point the record is built, work
  and code nodes alike, and persisted with it - `record.json` and the journal's `result`
  line both carry it, so `agentdag run records --json` shows it too (the default plain-text
  output does not) - instead of only the README's prose; `NoSandbox` declares `filesystem`,
  `network_egress` and `separate_uid`
  all `false` - the honest, unchanged-in-kind truth about today's kernel. A record served
  from the journal on replay keeps the declaration it was originally dispatched under,
  even when a later launch is wired with a different `Sandbox` adapter.
- A per-node deadline. `deadline_s` is clamped to the policy's `deadline_ceiling_s` by
  `Coordinator.work` before it reaches the executor, and the executor checks it at the same
  per-turn seam the token cap uses, against a different quantity entirely: wall-clock seconds
  since dispatch start, read from an injected clock, never a token count. A node stopped that
  way is recorded `cancelled`/`deadline`, `transient=False`, with no artefact refs, because an
  interrupted dispatch's own terminal message never says it was interrupted in either
  direction, so the record is stamped on the path that called `interrupt()`. There is no
  deadline for the run as a whole.
- `agentdag run cancel`, and the startup sweep for a scope a dead coordinator left behind.
  `request_cancel` writes a `CancelIntent` under `decisions/`, marks the run `cancelling` and
  returns at once; `resolve_cancel` kills the run's scope and, only once its lock can be taken,
  folds the intent and the VERIFIED outcome into the journal, never trusting the stop verb's
  own return where the scope cannot confirm a cross-process kill at all, and never re-journaling
  a cancel two callers raced to resolve. Two new journal lines, `cancel_requested` and `cancel`.
  `sweep_stale_scope` is the unconditional housekeeping half, called before every relaunch, so a
  scope still draining from a dead coordinator is stopped before a new one dispatches into the
  same worktrees. `agentdag run resume` now refuses a cancelling or cancelled run rather than
  silently working past a cancel.
- An owner for the approve deadline, and `agentdag run apply-deadlines` to drive it. A suspended
  approve node's coordinator has EXITED, so nothing was applying the payload's default at
  `decide_by`; the pass is external by necessity, runs over every run in a runs directory and
  takes each run's lock. `decide_by` is READ from the payload and never recomputed, because the
  payload's content hash is the approve node's dispatch identity and a deadline read from the
  clock would move on every launch. A human and the pass racing for one (node id, payload hash)
  resolve on the filesystem's own atomic link: exactly one wins, the loser is refused, and the
  journal carries one decision. The applied decision carries `by=system`, `reason=deadline` and a
  `token_id` naming the timer, which moved the run summary's "was a human involved" question off
  `token_id` and onto `by`. A `systemd --user` timer and service sit in the repository under
  `deploy/` for an operator to install; nothing here installs anything, and the wheel ships only
  `src/agentdag`, so an installed user does not receive those unit files.
- A notification sink, so a run tells an absent operator what it did. Four states are notifiable:
  `suspended` (carrying the payload's question and its `decide_by`), `done` and `failed`, which
  the coordinator emits as it takes them, and `crashed`, which it cannot emit because a crash is
  the process leaving without writing anything. `crashed` is observed from outside by the same
  periodic pass that applies approve deadlines, and only when three facts agree: the state says
  running, the lock is takeable, and the journal is non-empty. That gives `RunStatus.CRASHED` its
  first producer. A sink cannot fail a run - whatever it raises is contained, because a mail
  server being down is not a run failure - and the cost of that is silence. Two sinks behind one
  port: the no-op default, and mail through the `btx_lib_mail` adapter the email commands already
  use; an explicit `mail` with no SMTP host refuses rather than falling back to silence.
- `agentdag notify-test`, the one place a broken sink is loud. It resolves the sink through the
  same function a run does, so it cannot report healthy what `run start` would refuse, then emits
  a probe event and turns the result into a message and an exit code. With no sink configured it
  says so and exits 0. Its limit is worth knowing: it proves the sink worked once, now.
- A retry path for a failed CODE node, in two halves. The coordinator re-dispatches automatically
  when the record says the failure was infrastructure rather than an answer: the error must be
  transient, the kind must be one the coordinator runs as code, and the attempt number must be
  under `thresholds.max_attempts` (shipped as 2, so one retry; 1 disables it). A red gate is
  `failed` with no error at all because it ran and reported a real answer, so it is never retried
  automatically, and design 2.3 rule 5 owns a model node's retry by escalating a rank instead.
- `agentdag run retry RUN_ID NODE_ID`, the operator verb for the case the automatic rule cannot
  reach: somebody who fixes the repo by hand changes nothing a journal key can see, so that
  failure is otherwise served back on every later launch. The grant is a journal line folded from
  an inbox file the way an approve decision is, bound to the (node id, journal key) pair of the
  failed attempt, and self-limiting by construction because the attempt it authorises runs under
  `attempt + 1`, an identity field, so it lands on a different key and can never match twice. It
  is its own verb rather than a flag on `resume`, because a red gate does not fail the run and
  `resume` refuses a done run by design. The verb walks the node's attempt chain first and refuses
  a grant naming a key the relaunch could never walk to, naming the attempt the relaunch reaches.
  No journal event is added for either half: `attempt` is an identity field, so every try already
  appends its own `started` and `result` under its own key.
- The context ceiling of design 3.8, first half: a node whose SINGLE turn's context passes its
  row's `handover_at_tokens` is interrupted and ends `needs_continuation` instead of running on.
  It is a third quantity at the same turn seam and deliberately not the token cap's: a spend cap
  asks how much a dispatch has used in total, which only a sum can answer, while a context ceiling
  asks how full the window is right now, which only a single turn's own figure can answer. It is
  checked last and only when neither hard stop fired, so a node out of budget or out of time is not
  offered a successor that would outlive the bound that stopped it.
- That record KEEPS its artefact ref and carries no error. The cap and deadline paths empty
  `artefact_refs` so a half-finished worktree is never presented as complete, which is right when a
  node stops for good; a handover is the opposite case, because that tree is what the successor
  continues from. `ResolvedRow` now carries `handover_at_tokens`, so the figure reaches the
  executor from the model row that owns it rather than from a node or a run limit.
- The context ceiling of design 3.8, second half: a node that ends `needs_continuation` is now
  CONTINUED by a successor rather than returned as-is. The successor is dispatched with
  `continuation + 1` - an identity field, so a different journal key and a genuine re-run, exactly
  as `attempt + 1` works for a retry - and its attempt counter starts over, because a successor is a
  fresh dispatch whose own transient failures deserve the allowance any node gets.
- `max_continuations` bounds the chain and is the only thing that does, since a handover is not a
  failure and no retry rule or budget refusal is reached by handing over. Reaching it dispatches a
  body that refuses with `continuation_limit` rather than returning a record built on the spot, so
  the refusal is journaled and hashed like any other outcome and a replay reaches the same end.
- `ResultRecord.continuation` records which link of a chain produced a record, defaulted so a
  journal line written before this still validates; the shipped result-record schema carries it.
- A node crossing its context ceiling is ASKED to hand over before it is stopped, because a node
  interrupted at the moment of asking cannot write the record its successor is meant to read. The
  wording is measured rather than chosen: over 40 dispatches a notice claiming the node was near
  its context ceiling was refused 4 of 4, since the node reads its own remaining budget and finds
  the claim false, while a notice asserting only that the coordinator is ending the turn, against a
  prompt that pre-authorises it, was obeyed 4 of 4. So the duty travels in the node's own prompt,
  where it has standing, and the notice through the executor's `PreToolUse` hook, which is not a
  channel that can confer any. The grace is bounded, counted in API requests keyed by `message_id`
  rather than in stream events, and `interrupt()` at its expiry is the shipped backstop.
- The coordinator stamps a handover record's identity where it persists the record. The shipped
  schema requires `node_id`, `attempt` and `continuation`, the duty asks a node for none of them,
  and a node could not answer honestly anyway, so every compliant record failed the full schema on
  exactly those three keys. The stamp uses the CURRENT spec and happens only on a REAL dispatch, so
  a replayed handover keeps the identity it was written with. The node's own bytes are kept beside
  it as `handover.as-written.json`, written BEFORE the stamp, because stamping reformats and
  reorders and that wording is the evidence every faithfulness question is answered from. An absent
  or unparseable record is left exactly as found.
- `grace_expired` on the record, declared TYPED, so a node that wrote its handover and stopped can
  be told from one that was cut off when the grace ran out. Both ended `needs_continuation`
  carrying the same three ceiling figures and nothing on the record separated them.

- Per-node write-set enforcement at the hook, not only in the post-hoc scan. A node's writes are
  judged against ITS OWN declared `write_set` globs plus its own `nodes/<node_id>/<hash8>/`, and an
  EMPTY declaration denies every write rather than allowing any. Before this the request carried
  `write_set` to the executor and no adapter read it, so the PreToolUse hook bounded writes only by
  the whole run directory - one node could write another's tree and the run would not notice until
  the isolation scan, which sees a content diff and cannot say whose write it saw. `domain.scan.is_covered`
  is the matcher both the hook and the scan use; their lists differ deliberately for that reason.
  Still unenforced either way: neither hook sees a write made by shell redirection.
- The design-2.4 spec validator: nine refuse rules over a frozen context value object in
  `domain/validate.py`, plus `validate_dispatchable`, which adds the one rule needing real
  filesystem resolution (a `brief_ref` that resolves inside the run store) behind a port so the
  traversal-defeating `realpath` stays inside the validator instead of becoming the caller's job.
  **It is unreachable from any real path in `src/`, and that is deliberate rather than an
  oversight.** Design 2.4 governs PLANNER-emitted specs; graph A's `apply` node is hand-authored and
  legitimate and these rules refuse it correctly, so wiring the chain into the dispatch path would
  refuse a graph that runs today. It gates a planner's output, and there is no planner yet. Two of
  the three `RunLimits` fields it reads - `planner_kinds` and `per_kind_ceiling` - therefore bound
  nothing until that milestone lands, and the third, `top_role_budget_floor`, has no reader at all.

### Changed
- **A refused attachment exits 77, not 1 with a traceback (exit code change).** An attachment
  btx_lib_mail's security checks refuse (a blocked extension such as `.exe`, a file under a
  blocked directory, a symlink, a file over the size limit) made `send-email` exit 1 with
  `Error: Unexpected error - Attachment security violation (...)` and log the refusal with a
  traceback, as if the program had crashed. Since btx_lib_mail 4.0.0 every blocked extension is
  refused on every platform, so this is an ordinary outcome on Linux and macOS too. It now exits
  77 (`ExitCode.ATTACHMENT_REFUSED`, sysexits `EX_NOPERM`: not permitted by policy) with one
  line, `Error: Attachment refused by security policy - <the library's reason>`, logs no
  traceback, and delivers nothing. A script that checks for 1 after a refused attachment must
  check for 77. With `email.attachments.raise_on_security_violation = false` the attachment is
  still skipped with a warning and the message sent, as before; a violation that names no
  attachment left to drop is refused in warn mode too, and now exits 77 where it exited 1.
  `send-notification`, `notify-test` and a run's `kernel.notify = mail` send no attachment, so
  their exit codes are unchanged.
- **Requires btx_lib_mail 4.0.0.** With no `blocked_extensions` configured, an attachment is now
  checked against btx_lib_mail's POSIX and Windows lists together on every platform, so an `.exe`,
  `.bat` or `.ps1` is refused on Linux and macOS too (it passed there before). One send accepts at
  most 1000 recipients and 100 attachments; more is refused before any host is tried, like any
  invalid argument (exit 22). The `blocked_extensions` and `blocked_directories` comments in
  `50-mail.toml` list the library's actual defaults.
- **Requires python-dotenv and lib_log_rich 6.3.9; `InitLogging` takes `dotenv_path`.** The
  logging setup reads the `LOG_*` lines of a `.env` itself, so python-dotenv (already installed
  through lib_log_rich) is declared. The port is `init_logging(config, *, dotenv_path=None)`. An
  invalid `[lib_log_rich]` value exits 78 from the commands that read the configuration, no
  longer 22 from every command (exit code change).
- **Exit code change: an invalid `[email]` section exits 78, no longer 22** (see Fixed). A script
  that checks for 22 after `send-email`, `send-notification` or `notify-test` must check for 78
  (EX_CONFIG); an invalid option value such as `--timeout -5` still exits 22. The log record for a
  refused setting names its problems in a `problems` field instead of the pydantic dump.
- **Exit code change: `config-deploy` refuses what it used to accept.** An invalid
  `[lib_layered_config.default_permissions]` setting exits 78 (it fell back to the default and
  exited 0); `--no-permissions` together with `--dir-mode` or `--file-mode`, and a malformed or
  unsafe `--dir-mode`/`--file-mode`, exit 2. The deploy port (`DeployConfiguration`) takes
  `set_permissions: bool | None` (None, the default, follows the configured `enabled`) and
  `permission_overrides`. Refusals of `--dir-mode`/`--file-mode` use lib_layered_config's wording
  ("unsafe directory mode 0o777: group write (0o020); world write (0o002)"), and a zero-padded
  mode such as `0000750` is accepted as `0o750`.
- **Requires lib_layered_config 7.0.1.** An unquoted `.env` value now converts like the
  environment layer: `true`/`false` arrive as booleans, `null`/`none` as None (not for a secret
  key such as a password), a JSON array or object parsed, a number that converts back to the same
  text as a number, anything else as text; quote a value to keep it text. So `ENABLED=false`
  arrives as the boolean `false`. A `.env` setting still never reaches a `config-deploy`.
- **Exit code change: a configuration that does not load exits 78, an invalid `--profile` name
  exits 2.** A broken or unreadable configuration file exited 1 from every command; it now exits
  78 (EX_CONFIG) from the commands that read the configuration and does not stop the others. An
  invalid `--profile` name such as `../x` exited 22 from every command (and `config-deploy
  --profile ../x` failed inside the deploy); it is now a usage error, exit 2, for the root's
  `--profile`, `config --profile` and `config-deploy --profile`. A script that tells these cases
  apart by exit code has to test for 78 and 2. Conflicting `--set` values exit 2 as well.
- A config string written as JSON is refused by name rather than read as one word. An unquoted
  JSON array is parsed into a list in every text layer (a `.env` line, an `AGENTDAG___` variable,
  a `--set`; see the lib_layered_config 7.0.1 entry), but a value QUOTED in a `.env`
  (`KERNEL__DENY_BASH="[\"git push\"]"`), one given to `--set` as a JSON string
  (`--set kernel.deny_bash='"[\"git push\"]"'`), or one that is not valid JSON, stays text. Split
  on commas, such a value used to become a denylist matching that literal and NOT `git push`, a
  boundary that reads as closed in the file and is open in the run, and the gate command's
  version became a program named `[]`, walking around the empty-command refusal. Both readers now
  share one shape-reader that refuses a text value beginning with `[` or `{`, says it arrived as a
  string (quoted in a `.env`, given to `--set` as a JSON string, or not valid JSON), and offers
  the unquoted array; the unquoted form is
  already a list and is unaffected. A member of the list that is not a string is refused too
  (`["make", null]` would have run `make None`).
- The gate records the command it RAN. `Coordinator.gate` reads the wired gate port's own argv
  instead of being handed one, so the node's `input.json`, its brief and its journal key all name
  what the machine executed. They could disagree before: every caller passed the literal
  `("make", "test")` while the port ran whatever it had been built with.
- A run carries the settings it was started with. `run start` resolves `[kernel] parallel`,
  `max_turns`, `default_node_tokens`, `deny_bash`, `deny_tools` and `notify`, the `--policy` path
  and the `[credentials]` keyfile choice once, from its own config and options, and writes them to
  `state.json` as a `settings` block; the background `_coordinate` child, `resume`, `approve` and
  `retry` build their wiring from that block, the run's own journal lines name its `owner`, and
  `apply-deadlines` announces a crashed run through the sink that run was started with rather
  than the sweep's own (a run that persisted no settings, or whose mail sink cannot be built on
  the sweep's host, is announced through the sweep's sink, and the pass says so).
  Before this, a background launch (the default) re-read `[kernel]` from the config files alone,
  so a value supplied only by environment variable, `--set` or `--profile` bound the launching
  command and not the run, and a resume under a changed config silently changed it. The
  `_coordinate` argv no longer carries `--parallel`/`--policy`. A `state.json` written before the
  block existed is relaunched from the current config, and the relaunch says so. A run started on
  a credential keyfile that has since gone is refused by name at its next launch rather than
  switched to the credential copy. The mail sink's `[email]` settings are the one thing a run
  does not carry, because they hold a password: a background child whose files lack them fails
  by name rather than sending nothing.
- Both denylists fail closed on a blank value. `[kernel] deny_bash` set to nothing through an env
  var used to reach every node as an empty list, which is no denylist at all; a blank value, and
  a blank entry (which as a substring would match every command), are now refused by name before
  any run directory exists. An explicit `[]` is an operator's statement and is honoured.
- The actor a run records - `owner` in `state.json`, and `by` on every journal line that names
  who did something (`run_started`, a resume, a retry grant, an approve decision, a cancel) - is
  the configured `[kernel] operator` label, never the operating account's name. The packaged
  default is the constant `operator`; a name appears in a run directory only where an operator set
  one, knowing it travels with every copy of that directory. A blank label, and the reserved value
  `system` the run summary reads as "no human involved", are refused by name before any run
  directory exists. A test now fails if any production module reads the OS user again.

### Fixed
- Four statements said the OAuth keyfile was the default credential source and the credential
  copy the non-default; the resolver picks the keyfile only when config names an existing file,
  and that key ships empty, so the copy is the shipped default and every node home holds the
  operator's live credential. One more said the post-node isolation scan backstops a Bash write
  outside the run directory; the scan walks the run directory only. All five now say what the
  code does.
- A rate limit killed a run permanently and reported it as a login failure. The Claude CLI
  describes an exhausted quota and a rejected credential identically - the same
  "Not logged in - Please run /login" text, `authentication_failed`, a null
  `api_error_status` - so nothing in the stream separates them: measured 2026-08-24 on SDK
  0.2.144, three dispatches failed that way while the same credential returned HTTP 429 from
  the API in the same minute. A `CredentialProbe` now asks the Messages API directly and
  reads the status code the CLI discarded, and a quota refusal ends the launch `suspended`
  and resumable instead of `failed`, keeping every node the run had finished. The re-label
  is an upgrade on positive evidence only: a probe that could not ask leaves the
  classification untouched, and what it observed (`http 404`, an unreachable endpoint, a
  missing token) is appended to the node's error message so `record.json` carries it - an
  unrecognised status means the probe itself is broken, and by verdict alone that is
  indistinguishable from a healthy timeout.
- `escalation.on_auth_failure` decided nothing. It was declared, validated, shipped in
  `tier-policy.yaml` and read by no Python at all, so a run died from `transient=False`
  alone and the setting was documentation. It is now typed `FailureAction` and actually
  compared, alongside a new `escalation.on_rate_limit` (shipped `suspend_run`). Note that
  marking such an error transient would not have helped either: `_auto_retries` requires
  `spec.kind in CODE_KINDS`, which excludes `work` by design (2.3 rule 5), and the retry
  path has no backoff.
- `Suspended` raised from inside a node body became a failed record. It is a plain
  `Exception` and `_run_body`'s broad catch swallowed it, which is worse than mislabelling
  it: `build_replay_index` serves every recorded result whatever its status, so the record
  would have been read back by the very resume the suspend exists to enable.
- The result-record schema's `error.type` enum was missing `continuation_limit`, which the
  `ErrorType` enum has, so a producer could emit a record the validator would reject. Both
  are now pinned to each other by a set-equality test.
- The per-node token cap counted each API request once per content block, so it fired at
  roughly 1.5x to 1.8x a dispatch's real usage. The CLI emits one `AssistantMessage` stream
  event per content block and every one repeats that request's `message_id` and `usage`,
  while the running sum added on every event. Measured across the stored dispatches under
  the run store: 19 events over 12 distinct message ids, and 10/6, 24/16, 41/23, 26/17, with
  the distinct-id count equal to `num_turns` in four of the five. The sum is now accumulated
  per `message_id`, so a request is counted once however many blocks it arrives in. This is
  why a node holding about 250000 tokens was interrupted against a 400000 cap and its
  finished, correct work was discarded unexamined.

### Notes
- The baseline deliberately has no journal, no token cap and no unattended approve; those are
  later milestones and their absence is what makes their cost measurable.
- Codex (a second executor arm) and a per-turn token spend cap are not in this version of the
  coordinator kernel either.

### What the kernel does not enforce
- The per-node credential and the environment allowlists stop ACCIDENTAL leakage through
  inherited environment variables. Nodes are not isolated by operating-system user or by a
  sandbox in this version: a node runs as the same user as the coordinator, so its own Bash
  tool can read files elsewhere on the machine and make outbound network requests.
- The Bash denylist blocks only the exact command shapes the policy lists. Measured against
  the shipped policy, `curl -XPOST`, `curl -d`, a GET carrying its data in the URL,
  `git -C some/path push` and `python3 -c ...` all pass.
- Per-node write-set enforcement is a live block on the matched write tools plus a post-hoc
  scan, and NEITHER sees a write made through shell redirection rather than a matched tool.
  Under `--parallel` greater than 1 the scan works from a content diff, so a stray write
  landing inside a SIBLING's declared region is not attributable to one node; the scan reports
  that rather than naming one.
- `by` and `token_id` on a decision are not an authentication mechanism: any process running
  as the same operating-system user can record one.
- Cancel and deadline teardown reaps grandchildren only under the systemd scope. Under
  `NoScope` (off Linux, or with no live `systemd --user` manager) the coordinator's process
  group is killed on POSIX and only the one launched process on Windows.
- Once a failed CODE node's attempts are spent, nothing AUTOMATIC mints a further one: the
  record is served on every resume until a person grants an attempt with `agentdag run retry`.
  Nothing withdraws a grant, and nothing lists a run's grants short of reading its journal.

## [0.0.1] - 2026-08-17

Beta name claim on PyPI: the package scaffold only, no coordinator yet.

### Added
- Project scaffold generated from `bitranox_template_py_cli` (bmk-managed, Clean Architecture
  layers: `domain/`, `application/`, `adapters/`, `composition/`).
