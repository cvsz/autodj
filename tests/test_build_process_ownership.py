"""A local build must never terminate an unrelated application."""

import shutil
import subprocess
from pathlib import Path

import pytest

BUILD = Path(__file__).resolve().parents[1] / "build.ps1"


def test_no_global_process_termination():
    text = BUILD.read_text(encoding="utf-8")
    assert "Stop-Process" not in text
    assert 'Start-Process -FilePath $exeFull -ArgumentList "--version" -PassThru' in text
    assert "$smoke.WaitForExit(" in text
    assert "$smoke.ExitCode -ne 0" in text
    assert 'throw "File $exe remains locked' in text


def test_existing_process_fails_closed_without_termination(tmp_path):
    powershell = shutil.which("powershell.exe") or shutil.which("pwsh")
    if not powershell:
        pytest.skip("PowerShell is not installed")
    copy = tmp_path / "build.ps1"
    shutil.copyfile(BUILD, copy)
    (tmp_path / "autodj").mkdir()
    for path in ("run_autodj.py", "app.ico", "version_info.txt", "autodj/__init__.py"):
        (tmp_path / path).write_text("", encoding="utf-8")
    runner = tmp_path / "mock-build.ps1"
    runner.write_text(
        """
function Get-Process {
    [CmdletBinding()]
    param([string]$Name)
    [pscustomobject]@{ Id = 123; ProcessName = $Name }
}
function Stop-Process {
    [CmdletBinding()]
    param([switch]$Force, [Parameter(ValueFromPipeline=$true)]$InputObject)
    process { throw "TEST_STOP_PROCESS_CALLED" }
}
try {
    & (Join-Path $PSScriptRoot "build.ps1") -NoSign -Name zAutoDJ-test-mock
    exit 10
} catch {
    Write-Output $_.Exception.Message
    exit 11
}
""",
        encoding="utf-8",
    )
    result = subprocess.run(
        [powershell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(runner)],
        check=False,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 11, result.stdout + result.stderr
    assert "TEST_STOP_PROCESS_CALLED" not in result.stdout + result.stderr
    assert "running: close it first" in result.stdout


def test_build_hash_uses_resolved_executable_path():
    from pathlib import Path

    script = (Path(__file__).resolve().parents[1] / "build.ps1").read_text(encoding="utf-8")
    assert "ReadAllBytes($exeFull)" in script
    assert "ReadAllBytes($exe)" not in script
