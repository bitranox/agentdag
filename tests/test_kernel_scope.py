"""Tests for the two ``Scope`` port implementations: a plain child process, a systemd user scope.

:class:`~agentdag.adapters.kernel.scope_none.NoScope` is exercised everywhere
(``os_agnostic``); :class:`~agentdag.adapters.kernel.scope_systemd.SystemdScope` needs a
real Linux host with a live ``systemd --user`` manager, so it is ``os_linux`` and
``local_only`` - CI runs with ``-m "not local_only"`` and never sees it (measured live on
the Linux dev host, S0 probe, ``workflow/design/probes/s0-systemd-scopes.md`` in RESEARCH:
``systemd-run --user --scope --unit=NAME`` names the resulting unit ``NAME.scope``, which
is exactly what :class:`SystemdScope` returns as ``ScopeHandle.unit``).

Also covers (fix round 1): :meth:`NoScope.confirm`'s two outcomes over a REAL child
process (a long-lived one, and one that exits non-zero with a message on stderr), and
:func:`~agentdag.composition.kernel.manager_state_is_live`'s pure decision table (the
scope-selection probe :func:`~agentdag.composition.kernel._choose_scope` keys on).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import pytest

from agentdag.adapters.kernel import scope_none
from agentdag.adapters.kernel.lock_file import pid_exists
from agentdag.adapters.kernel.scope_none import NoScope
from agentdag.adapters.kernel.scope_systemd import SystemdScope
from agentdag.application.kernel.cancel import scope_unit
from agentdag.application.kernel.ports import ScopeHandle
from agentdag.composition.kernel import manager_state_is_live

_SLEEP_ARGV = [sys.executable, "-c", "import time; time.sleep(30)"]
_FAIL_ARGV = [sys.executable, "-c", "import sys; print('boom: bad argv', file=sys.stderr); sys.exit(3)"]
_IGNORE_SIGTERM_ARGV = [
    sys.executable,
    "-c",
    "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(30)",
]
"""Ignores SIGTERM, so ``NoScope.kill`` must escalate to SIGKILL to end it (a real process
cannot ignore that one). Windows has no equivalent - ``terminate()`` there is
``TerminateProcess`` - which is why the test using this is POSIX-only."""
_SPAWNS_A_CHILD_ARGV = [
    sys.executable,
    "-c",
    "import subprocess, sys, time; "
    "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(300)']); "
    "print(child.pid, flush=True); "
    "time.sleep(300)",
]
"""A coordinator stand-in that spawns one long-lived GRANDCHILD and prints its pid.

The pid reaches the test through ``launch.log``, which is where ``NoScope.start``
redirects the child's stdout - so the test learns it the same way an operator would,
without reaching inside the adapter."""

_START_GRACE_S = 2.0
"""How long to wait after ``start`` before asserting the process is actually up."""

_PER_PROCESS = str(os.getpid())
"""Suffix that keeps a real systemd unit name unique to this pytest process.

A ``systemd --user`` unit name is shared by every process of the user, and ``make test-all``
runs one pytest per declared Python version at the same time. With a fixed name, one run's
``kill`` stopped the scope another run had just started, so that run's ``is_alive`` read False."""

_REAP_TIMEOUT_S = 5.0
"""How long to wait for a killed grandchild to be reaped by its new parent."""

_SYSTEMD_RUN_MISSING = shutil.which("systemd-run") is None
"""Computed at collection time, so the ``skipif`` below can reference it directly."""


@pytest.mark.os_agnostic
def test_noscope_starts_reports_alive_and_kills_the_process(tmp_path: Path) -> None:
    """A plain child process: alive after start, gone after kill."""
    scope = NoScope()
    handle = scope.start(unit="agentdag-noscope-test", argv=_SLEEP_ARGV, env={}, cwd=tmp_path)
    time.sleep(_START_GRACE_S)

    assert scope.is_alive(handle)

    assert scope.kill(handle) is True
    assert scope.is_alive(handle) is False
    assert not pid_exists(handle.pid)


@pytest.mark.os_posix
@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no process group for subprocess to signal")
def test_noscope_kill_reaps_a_grandchild_not_only_the_process_it_started(tmp_path: Path) -> None:
    """Teardown must reach the coordinator's OWN children, not just the coordinator.

    A real coordinator spawns a gate subprocess, git commands and executors. Signalling
    only the one ``Popen`` leaves every one of them running after a cancel or a deadline,
    holding the worktrees of a run that is supposed to be over.
    """
    scope = NoScope()
    handle = scope.start(unit="agentdag-noscope-grandchild", argv=_SPAWNS_A_CHILD_ARGV, env={}, cwd=tmp_path)
    grandchild = _grandchild_pid(handle.log_path)
    assert pid_exists(grandchild)  # control: it really is running before the kill

    assert scope.kill(handle) is True

    assert not pid_exists(handle.pid)
    assert _waits_until_gone(grandchild)


def _grandchild_pid(log_path: Path) -> int:
    """Read the pid the started process printed into its launch log, waiting for it to appear."""
    deadline = time.monotonic() + _START_GRACE_S * 2
    while time.monotonic() < deadline:
        text = log_path.read_text(encoding="utf-8") if log_path.is_file() else ""
        if text.strip():
            return int(text.split()[0])
        time.sleep(0.05)
    raise AssertionError(f"the started process printed no grandchild pid into {log_path}")


def _waits_until_gone(pid: int) -> bool:
    """Return whether ``pid`` disappears within :data:`_REAP_TIMEOUT_S`.

    Polled rather than checked once: a killed process is briefly a zombie until whatever
    inherited it after its own parent died gets round to reaping it.
    """
    deadline = time.monotonic() + _REAP_TIMEOUT_S
    while time.monotonic() < deadline:
        if not pid_exists(pid):
            return True
        time.sleep(0.05)
    return False


@pytest.mark.os_agnostic
def test_noscope_confirm_reports_alive_for_a_long_lived_process(tmp_path: Path) -> None:
    """``confirm`` reports ``alive`` for a process still running once ``timeout_s`` elapses."""
    scope = NoScope()
    handle = scope.start(unit="agentdag-noscope-confirm-alive", argv=_SLEEP_ARGV, env={}, cwd=tmp_path)

    result = scope.confirm(handle, timeout_s=0.3)

    assert result.alive is True
    assert result.stderr == ""
    assert scope.kill(handle) is True


@pytest.mark.os_agnostic
def test_noscope_confirm_reports_the_captured_stderr_for_an_early_failure(tmp_path: Path) -> None:
    """``confirm`` reports NOT ``alive`` and the launcher's own stderr for an early non-zero exit."""
    scope = NoScope()
    handle = scope.start(unit="agentdag-noscope-confirm-fails", argv=_FAIL_ARGV, env={}, cwd=tmp_path)

    result = scope.confirm(handle, timeout_s=2.0)

    assert result.alive is False
    assert "boom: bad argv" in result.stderr
    assert handle.log_path.is_file()
    assert "boom: bad argv" in handle.log_path.read_text(encoding="utf-8")


_REPORT_ENV_ARGV = [
    sys.executable,
    "-c",
    "import json, os; "
    "print(json.dumps({'names': sorted(os.environ), "
    "'SYSTEMROOT': os.environ.get('SYSTEMROOT'), 'KEPT': os.environ.get('KEPT')}), flush=True)",
]
"""Reports the NAMES of the child's environment and only the two values the tests check.

Never the whole environment: a failing assertion prints what it compared, and a CI log
must not carry the values of whatever the runner has set."""


@dataclass(frozen=True)
class _ChildEnv:
    """What :data:`_REPORT_ENV_ARGV` reported about the child's environment."""

    names: frozenset[str]
    systemroot: str | None
    kept: str | None


def _child_environment(scope: NoScope, *, unit: str, env: dict[str, str], cwd: Path) -> _ChildEnv:
    """Start :data:`_REPORT_ENV_ARGV` under ``scope`` and return what it reported."""
    handle = scope.start(unit=unit, argv=_REPORT_ENV_ARGV, env=env, cwd=cwd)
    result = scope.confirm(handle, timeout_s=10.0)
    assert result.alive is True, result.stderr
    line = handle.log_path.read_text(encoding="utf-8").strip().splitlines()[-1]
    reported = json.loads(line)
    return _ChildEnv(
        names=frozenset(str(name) for name in reported["names"]),
        systemroot=reported["SYSTEMROOT"],
        kept=reported["KEPT"],
    )


@pytest.mark.os_agnostic
def test_noscope_adds_only_the_callers_systemroot_to_the_given_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A child given an environment without ``SYSTEMROOT`` gets this process's, and nothing else.

    Without it a Windows child dies before it does any work; with anything more, the
    caller's allowlist (``run start``'s background env) would stop being a boundary.
    """
    if "SYSTEMROOT" not in os.environ:
        monkeypatch.setenv("SYSTEMROOT", "/opt/example-systemroot")
    monkeypatch.setenv("AGENTDAG_TEST_NOT_ALLOWED", "must-not-reach-the-child")

    reported = _child_environment(NoScope(), unit="agentdag-noscope-env-topup", env={"KEPT": "yes"}, cwd=tmp_path)

    assert reported.systemroot == os.environ["SYSTEMROOT"]
    assert reported.kept == "yes"
    assert "AGENTDAG_TEST_NOT_ALLOWED" not in reported.names


@pytest.mark.os_posix
@pytest.mark.skipif(sys.platform == "win32", reason="a substitute SYSTEMROOT stops a Windows child from starting")
def test_noscope_keeps_the_callers_own_systemroot_value(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A ``SYSTEMROOT`` the caller put into ``env`` wins over this process's."""
    monkeypatch.setenv("SYSTEMROOT", "/opt/example-systemroot")

    reported = _child_environment(
        NoScope(), unit="agentdag-noscope-env-own", env={"SYSTEMROOT": "/opt/caller-systemroot"}, cwd=tmp_path
    )

    assert reported.systemroot == "/opt/caller-systemroot"


@pytest.mark.os_posix
@pytest.mark.skipif(sys.platform == "win32", reason="Windows terminate() is TerminateProcess and cannot be ignored")
def test_noscope_kill_escalates_to_sigkill_for_a_child_that_ignores_sigterm(tmp_path: Path) -> None:
    """A LIVE process that survives the polite signal is really escalated to SIGKILL.

    The realistic half of the escalation ladder, and the one thing its portable sibling
    (``..._outlives_the_final_signal``) cannot show: there the ``Popen`` is patched to
    report "still running", so the ladder is only ever walked against a child that is
    already dead. Here nothing is patched - the child genuinely ignores ``SIGTERM``, so
    ``kill`` can only return ``True`` by escalating for real. Kept POSIX-only rather than
    made portable, because Windows offers no ignorable terminate to survive.
    """
    scope = NoScope()
    handle = scope.start(unit="agentdag-noscope-ignores-sigterm", argv=_IGNORE_SIGTERM_ARGV, env={}, cwd=tmp_path)
    time.sleep(_START_GRACE_S)
    assert pid_exists(handle.pid)  # control: it really is running, and really ignoring SIGTERM

    assert scope.kill(handle) is True

    assert not pid_exists(handle.pid)


@pytest.mark.os_posix
@pytest.mark.skipif(sys.platform == "win32", reason="no process group, so no killpg to refuse")
def test_noscope_kill_survives_a_process_group_that_can_no_longer_be_signalled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An unsignalable process group leaves ``kill`` returning ``bool``, never raising.

    ``os.killpg`` answers EPERM - not ESRCH - for a group holding only a zombie on macOS
    and the BSDs, and that reached CI as a ``PermissionError`` out of a method documented
    to return a ``bool``. Injected here at the true external edge (the ``os`` call itself)
    so the case is provable on every POSIX host, not only the one whose kernel picks EPERM.
    The grace window is shortened for the same reason it exists - the child really is alive
    throughout, because the signals never reach it.
    """
    monkeypatch.setattr(scope_none, "_TERM_GRACE_S", 0.2)

    def _refuses(pgid: int, sig: int) -> None:
        raise PermissionError(1, "Operation not permitted")

    scope = NoScope()
    handle = scope.start(unit="agentdag-noscope-eperm", argv=_SLEEP_ARGV, env={}, cwd=tmp_path)
    time.sleep(_START_GRACE_S)
    monkeypatch.setattr(scope_none.os, "killpg", _refuses)

    assert scope.kill(handle) is False  # bool, not a PermissionError

    monkeypatch.undo()
    assert scope.kill(handle) is True  # control: with killpg restored the same child dies
    assert not pid_exists(handle.pid)


@pytest.mark.os_agnostic
def test_noscope_kill_returns_false_when_the_process_outlives_the_final_signal(tmp_path: Path) -> None:
    """``kill`` catches ``Popen.wait``'s ``TimeoutExpired`` and returns ``False`` (fix round 1).

    A real process cannot outlive a genuine ``SIGKILL`` (nor a ``TerminateProcess``), so this
    proves the EXCEPTION-HANDLING contract, not a truly unkillable process. The signals are
    sent for real against a real child, and two methods are patched on this ONE instance - a
    true external edge, because subprocess reaping is kernel timing no test can otherwise
    force: ``poll`` reports "still running" so ``kill`` cannot take its early exits, and
    ``wait`` raises ``TimeoutExpired`` so it reaches the branch under test. Patching both is
    what makes this deterministic on EVERY platform: it used to lean on a child that ignores
    ``SIGTERM``, which Windows has no equivalent for - ``terminate()`` there is
    ``TerminateProcess`` and cannot be ignored, so the child died inside the grace window and
    ``kill`` returned ``True`` long before the branch this test is named for. Before the fix,
    the exception propagated uncaught instead of ``kill`` returning its documented ``bool``.
    """
    scope = NoScope()
    handle = scope.start(unit="agentdag-noscope-outlives-signal", argv=_SLEEP_ARGV, env={}, cwd=tmp_path)
    time.sleep(_START_GRACE_S)
    # White-box: NoScope exposes no public accessor for the Popen it tracks, and forcing
    # kill()'s TimeoutExpired branch needs the REAL object to patch on (see above) -
    # remove this ignore if a public accessor is ever added for another reason.
    proc = scope._processes[handle.unit]  # pyright: ignore[reportPrivateUsage]
    real_poll, real_wait = proc.poll, proc.wait

    def _still_running() -> int | None:
        return None

    def _wait_still_expired(timeout: float | None = None) -> int:
        raise subprocess.TimeoutExpired(cmd=_SLEEP_ARGV, timeout=timeout or 0.0)

    proc.poll = _still_running  # type: ignore[method-assign]
    proc.wait = _wait_still_expired  # type: ignore[method-assign]
    try:
        assert scope.kill(handle) is False
    finally:
        proc.poll, proc.wait = real_poll, real_wait  # type: ignore[method-assign]
        real_wait()  # actually reap the (genuinely dead) process so no zombie is left behind

    assert not pid_exists(handle.pid)  # the signals really were delivered, patches aside


@pytest.mark.parametrize(
    ("stdout", "expected"),
    [
        ("running\n", True),
        ("degraded\n", True),
        ("", False),
        ("", False),
    ],
    ids=["running-0", "degraded-1", "empty-1", "empty-0"],
)
@pytest.mark.os_agnostic
def test_manager_state_is_live_keys_on_stdout_not_returncode(stdout: str, expected: bool) -> None:
    """The scope-selection probe decides from STDOUT alone; the (unused) exit code names the case."""
    assert manager_state_is_live(stdout) is expected


@pytest.mark.os_linux
@pytest.mark.local_only
@pytest.mark.skipif(_SYSTEMD_RUN_MISSING, reason="systemd-run not on PATH")
def test_systemdscope_starts_an_active_unit_and_kill_verifies_the_cgroup_empty(tmp_path: Path) -> None:
    """A real ``systemd --user --scope`` unit: active after start, cgroup empty after kill.

    ``systemd-run`` itself (not just the scoped child) refuses to run with an env that
    carries neither ``XDG_RUNTIME_DIR`` nor ``DBUS_SESSION_BUS_ADDRESS`` ("Failed to
    connect to user scope bus via local transport", measured live while building this
    module), so this test passes the current process's own environment rather than an
    empty one - proving the SCOPE mechanism, not the CLI's env allowlist (that is
    ``commands/run.py``'s ``_ENV_ALLOWLIST``, which does carry both).
    """
    scope = SystemdScope()
    handle = scope.start(
        unit=f"agentdag-systemdscope-test-{_PER_PROCESS}", argv=_SLEEP_ARGV, env=dict(os.environ), cwd=tmp_path
    )
    time.sleep(_START_GRACE_S)

    assert handle.unit.endswith(".scope")
    assert scope.is_alive(handle)

    assert scope.kill(handle) is True
    cgroup_procs = _cgroup_procs_path(handle.unit)
    assert not cgroup_procs.is_file() or cgroup_procs.read_text(encoding="utf-8").strip() == ""
    assert scope.is_alive(handle) is False


@pytest.mark.os_linux
@pytest.mark.local_only
@pytest.mark.skipif(_SYSTEMD_RUN_MISSING, reason="systemd-run not on PATH")
def test_systemdscope_is_alive_and_kill_work_on_a_handle_reconstructed_from_the_bare_unit_name(
    tmp_path: Path,
) -> None:
    """The bug this guards: ``run cancel``/the startup sweep never see the ``.scope``
    suffix :meth:`SystemdScope.start` appends - a FRESH process (which never called
    ``start`` itself) reconstructs a handle from the bare unit BASE name alone
    (``application.kernel.cancel._handle_for``, built from :func:`scope_unit`). Before
    the adapter normalised ``handle.unit`` back onto the suffixed form,
    ``is_alive``/``kill`` on that reconstructed handle queried ``systemctl --user
    is-active <base-name>``, which systemd resolves as a ``.service`` that was never
    created and always answers ``inactive`` - so a scope that is very much still running
    read as already gone, and neither ``run cancel`` nor the startup sweep ever actually
    stopped it.
    """
    scope = SystemdScope()
    base_unit = scope_unit(f"scope-reconstruct-test-{_PER_PROCESS}")
    started = scope.start(unit=base_unit, argv=_SLEEP_ARGV, env=dict(os.environ), cwd=tmp_path)
    time.sleep(_START_GRACE_S)
    assert started.unit == f"{base_unit}.scope"  # control: start() really did suffix it

    reconstructed = ScopeHandle(unit=base_unit, pid=0, log_path=tmp_path / "launch.log")

    assert scope.is_alive(reconstructed) is True  # the bug: this read False before the fix

    assert scope.kill(reconstructed) is True
    cgroup_procs = _cgroup_procs_path(started.unit)
    assert not cgroup_procs.is_file() or cgroup_procs.read_text(encoding="utf-8").strip() == ""
    assert scope.is_alive(reconstructed) is False


@pytest.mark.os_linux
@pytest.mark.local_only
@pytest.mark.skipif(_SYSTEMD_RUN_MISSING, reason="systemd-run not on PATH")
def test_systemdscope_confirm_reports_the_captured_stderr_for_an_early_failure(tmp_path: Path) -> None:
    """A ``--unit=`` containing ``@`` fails outright (the template-instance separator); ``confirm``
    reports it as a failed launch with ``systemd-run``'s own diagnostic, not a hung wait."""
    scope = SystemdScope()
    handle = scope.start(unit="agentdag-systemdscope-confirm@bad", argv=_SLEEP_ARGV, env=dict(os.environ), cwd=tmp_path)

    result = scope.confirm(handle, timeout_s=2.0)

    assert result.alive is False
    assert result.stderr.strip() != ""


def _cgroup_procs_path(unit: str) -> Path:
    """Return the ``cgroup.procs`` path :class:`SystemdScope` itself polls for ``unit``.

    Raises:
        RuntimeError: not on a POSIX host - this test is ``os_linux``, so it never
            runs where ``os.getuid`` would not exist, but the guard keeps this module
            type-checking under every platform pyright analyses.
    """
    if sys.platform == "win32":
        raise RuntimeError("os_linux-only helper called off Linux")
    uid = os.getuid()
    app_slice = Path("/sys/fs/cgroup/user.slice") / f"user-{uid}.slice" / f"user@{uid}.service" / "app.slice"
    return app_slice / unit / "cgroup.procs"
