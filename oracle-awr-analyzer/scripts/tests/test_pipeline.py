import json

import pipeline


def synthetic_awr(tmp_path):
    html = """<html><head><title>PRODDB - WORKLOAD REPOSITORY</title></head><body>
<table summary="This table displays database instance information">
<tr><th>DB Name</th><th>DB Id</th><th>Unique Name</th><th>Release</th><th>RAC</th><th>CDB</th>
<th>Instance</th><th>Inst Num</th><th>Startup Time</th></tr>
<tr><td>PRODDB</td><td>1234</td><td>PRODDB</td><td>19.0.0.0.0</td><td>NO</td><td>NO</td>
<td>PRODDB</td><td>1</td><td>20-Jul-26 09:00:00</td></tr></table>
<table summary="This table displays host information">
<tr><th>Host Name</th><th>Platform</th><th>CPUs</th><th>Cores</th><th>Sockets</th><th>Memory (GB)</th></tr>
<tr><td>dbhost1</td><td>Linux x86 64-bit</td><td>8</td><td>4</td><td>1</td><td>31.39</td></tr></table>
<table summary="This table displays snapshot information">
<tr><td>Begin Snap:</td><td>4120</td><td>20-Jul-26 10:00:00</td><td>52</td></tr>
<tr><td>End Snap:</td><td>4121</td><td>20-Jul-26 11:00:00</td><td>55</td></tr>
<tr><td>Elapsed:</td><td></td><td>60.0 (mins)</td><td></td></tr>
<tr><td>DB time:</td><td></td><td>10.0 (mins)</td><td></td></tr></table>
</body></html>"""
    p = tmp_path / "awr.html"
    p.write_text(html)
    return p


def test_exit_codes_match_parse_awr(tmp_path):
    bad = tmp_path / "x.html"
    bad.write_text("<html><body><table><tr><td>hello</td></tr></table></body></html>")
    assert pipeline.main([str(bad), "--out", str(tmp_path)]) == 2
    txt = tmp_path / "x.txt"
    txt.write_text("WORKLOAD REPOSITORY report for\nplain text")
    assert pipeline.main([str(txt), "--out", str(tmp_path)]) == 3


def test_downstream_failure_is_not_a_parse_error(tmp_path):
    """A bad --config must not look like 'not an AWR report' (exit 2) to the agent."""
    p = synthetic_awr(tmp_path)
    rc = pipeline.main([str(p), "--out", str(tmp_path / "out"), "--config", str(tmp_path / "nope.yaml")])
    assert rc == 1


def test_pipeline_chains_all_three_steps(tmp_path, capsys):
    p = synthetic_awr(tmp_path)
    rc = pipeline.main([str(p), "--out", str(tmp_path)])
    out = capsys.readouterr().out.strip()
    assert rc == 0 and out.endswith("awr-report-PRODDB-1-4120_4121")
    run = tmp_path / "awr-report-PRODDB-1-4120_4121"
    awr = json.loads((run / "awr.json").read_text())
    assert awr["meta"]["db_name"] == "PRODDB" and awr["meta"]["elapsed_min"] == 60.0
    fj = json.loads((run / "findings.json").read_text())
    assert "load" in fj and isinstance(fj["findings"], list)
    assert (run / "interp_brief.json").exists()
