"""TDD tests for oracle-awr-fast-triage/scripts/awr_html_to_md.py."""
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "awr_html_to_md.py"
SAMPLES = Path(__file__).resolve().parents[3] / "local-samples"
SAMPLE = next(SAMPLES.glob("awrrpt_*.html"), None)


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_exit_2_when_not_an_awr_report(tmp_path):
    src = tmp_path / "nope.html"
    src.write_text("<html><body>not a report</body></html>", encoding="utf-8")
    r = run(str(src), "-o", str(tmp_path / "out.md"))
    assert r.returncode == 2
    assert "not a classic AWR" in r.stderr


def test_exit_3_when_text_format_awr(tmp_path):
    src = tmp_path / "text.html"
    src.write_text("WORKLOAD REPOSITORY REPORT\nDB Name: X\nplain text, no tables\n", encoding="utf-8")
    r = run(str(src), "-o", str(tmp_path / "out.md"))
    assert r.returncode == 3
    assert "text format" in r.stderr


@pytest.mark.skipif(SAMPLE is None, reason="no local-samples/awrrpt_*.html")
class TestSampleReport:
    def test_derived_block_has_script_computed_metrics(self, tmp_path):
        out = tmp_path / "pass1.md"
        r = run(str(SAMPLE), "-o", str(out))
        assert r.returncode == 0, r.stderr
        md = out.read_text(encoding="utf-8")
        assert "AAS: 12.12" in md
        assert "load ratio 0.36" in md
        assert "Swap-out" in md
        assert "Log switches: 14.26/jam" in md

    def test_load_profile_and_time_model_are_not_truncated(self, tmp_path):
        out = tmp_path / "pass1.md"
        run(str(SAMPLE), "-o", str(out))
        md = out.read_text(encoding="utf-8")
        assert "| Transactions:" in md
        assert "| Hard parses (SQL):" in md
        assert "background elapsed time" in md

    def test_only_filter_emits_just_matching_tables(self, tmp_path):
        out = tmp_path / "pass2.md"
        r = run(str(SAMPLE), "-o", str(out), "--only", "load profile")
        assert r.returncode == 0
        md = out.read_text(encoding="utf-8")
        assert "| Transactions:" in md
        assert "top 10 wait events" not in md
