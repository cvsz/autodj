"""Guard read-only audit workflows and release artifact qualification."""

from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"


def test_automated_audits_do_not_access_credentials_or_write_reviews():
    for filename in ("auto-fix-open-prs.yml", "automated-audit-review-approve.yml"):
        text = (WORKFLOWS / filename).read_text(encoding="utf-8")
        assert "secrets." not in text
        assert "pull-requests: write" not in text
        assert "issues: write" not in text
        assert "commit.gpgsign false" not in text
        assert "post-review-comment.sh" not in text


def test_release_validates_both_signatures_before_artifact_publication():
    text = (WORKFLOWS / "release.yml").read_text(encoding="utf-8")
    before_artifacts = text.split("- name: Generate SHA256 Checksums")[0]
    assert 'Get-AuthenticodeSignature "dist/zAutoDJ.exe"' in before_artifacts
    assert "$sig.Status -ne 'Valid'" in before_artifacts
    assert before_artifacts.count("$sig.Status -ne 'Valid'") >= 2


def test_nsis_uses_preinstalled_tool_not_unverified_download():
    for filename in ("release.yml", "windows-build.yml"):
        text = (WORKFLOWS / filename).read_text(encoding="utf-8")
        block = text.split("- name: Install NSIS")[1].split("- name: Install mpv")[0]
        assert "Get-Command makensis.exe" in block
        assert "Invoke-WebRequest" not in block
        assert "Start-Process" not in block


def test_codeql_keeps_required_python_check_and_adds_actions_analysis():
    text = (WORKFLOWS / "codeql.yml").read_text(encoding="utf-8")
    python_job, actions_job = text.split("  analyze-workflows:", 1)
    assert "name: Analyze GitHub Actions" in python_job
    assert "languages: python" in python_job
    assert "codeql-action/analyze@" in python_job
    assert "languages: actions" in actions_job
    assert "build-mode: none" in actions_job
    assert "codeql-action/analyze@" in actions_job


def test_privileged_audits_checkout_only_trusted_default_branch():
    for filename in ("auto-fix-open-prs.yml", "automated-audit-review-approve.yml"):
        text = (WORKFLOWS / filename).read_text(encoding="utf-8")
        assert "refs/pull/" not in text
        assert "ref: main" in text
        assert "trusted baseline" in text.lower()


def test_nsis_fallback_pins_package_and_payload_before_probe():
    path = WORKFLOWS.parents[1] / "scripts" / "bootstrap_nsis.ps1"
    text = path.read_text(encoding="utf-8")
    assert "c3597a5bbb40521bad9e762b3175b8bcde4768fb8a51376471a3d8293a2e86f2" in text
    assert "ba63dffc4410ee89193e1cb5a41989991bd77c61068da17e3156d136b7b0b3d8" in text
    assert "Get-FileHash" in text
    assert "ExtractToDirectory" in text
    for filename in ("release.yml", "windows-build.yml"):
        workflow = (WORKFLOWS / filename).read_text(encoding="utf-8")
        assert "scripts/bootstrap_nsis.ps1" in workflow
