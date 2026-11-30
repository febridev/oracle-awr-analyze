"""Chain parse_awr, classify_sql and analyze in one process: one command instead of three agent turns."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import analyze
import classify_sql
import parse_awr


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Parse, classify and analyze an AWR HTML report")
    ap.add_argument("awr_html")
    ap.add_argument("--out", default=".", help="parent folder for the run directory")
    ap.add_argument("--config")
    ap.add_argument("--comparison-mentioned", action="store_true")
    a = ap.parse_args(argv)
    try:
        run = parse_awr.run(Path(a.awr_html), Path(a.out))
    except OSError as e:
        print("error: cannot read %s: %s" % (a.awr_html, e.strerror or e), file=sys.stderr)
        return 1
    except parse_awr.NotAwrError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    except parse_awr.UnsupportedFormatError as e:
        print("error: %s" % e, file=sys.stderr)
        return 3
    print(run)  # printed before the later steps so the folder is known even if they fail
    common = [str(run)] + (["--config", a.config] if a.config else [])
    # exit 1 (not 2/3): 2 and 3 mean "not an AWR report" / "text AWR" to the agent (SKILL.md step 1)
    if classify_sql.main(common) != 0 or analyze.main(
            common + (["--comparison-mentioned"] if a.comparison_mentioned else [])) != 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
