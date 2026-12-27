#!/usr/bin/env python3
"""oracle-awr-fast-triage: compact AWR HTML -> markdown for staged LLM triage.

The agent never reads the raw HTML. Exit codes follow the repo convention:
2 = not a classic AWR HTML report, 3 = AWR in text format. The output starts
with a '## Derived' block (AAS, load ratio, swap-out rate, log switches)
computed here, so the reader uses script numbers instead of deriving by hand.
"""
import argparse
import re
import sys

from bs4 import BeautifulSoup

# Tables the triage checklist reads row-by-row; cap raised so nothing needed
# by the skill's Pass 1 gets truncated at the default --max-rows.
ROW_CAPS = {"load profile": 40, "time model": 30}


def _cells(tr):
    return [re.sub(r"\s+", " ", c.get_text(" ", strip=True)).strip()
            for c in tr.find_all(["td", "th"])]


def _f(s):
    try:
        return float(str(s).replace(",", ""))
    except (TypeError, ValueError):
        return None


def _mins(row_text):
    m = re.search(r"([\d,.]+)\s*\(mins\)", row_text)
    return _f(m.group(1)) if m else None


def derived(soup):
    """Script-computed metrics from header-ish tables; never fabricated."""
    lines, elapsed, cpus = [], None, None
    for t in soup.find_all("table"):
        summ = (t.get("summary") or "").lower()
        rows = [_cells(tr) for tr in t.find_all("tr")]
        if "snapshot information" in summ:
            for cells in rows:
                if cells and cells[0].startswith("Elapsed"):
                    elapsed = _mins(" ".join(cells))
                elif cells and cells[0].startswith("DB Time"):
                    dbtime = _mins(" ".join(cells))
        elif "host information" in summ:
            for cells in rows:
                if cells and cells[0] != "Host Name" and len(cells) > 2 and _f(cells[2]):
                    cpus = int(_f(cells[2]))
                    break
        elif "operating systems statistics" in summ and "for each statistic" in summ:
            for cells in rows:
                if cells and cells[0] == "SWAP_FREE_BYTES" and len(cells) > 2:
                    delta = (_f(cells[1]) or 0) - (_f(cells[2]) or 0)
                    if delta > 0 and elapsed:
                        mbh = delta / (elapsed / 60.0) / 1e6
                        lines.append(f"- Swap-out: {mbh:.2f} MB/jam "
                                     f"(SWAP_FREE turun {int(delta):,} B / {elapsed / 60.0:.1f} jam)")
        elif "thread activity" in summ:
            for cells in rows:
                if cells and cells[0].startswith("log switches") and len(cells) > 2:
                    per_h = _f(cells[2])
                    if per_h is None and elapsed and _f(cells[1]):
                        per_h = _f(cells[1]) / (elapsed / 60.0)
                    if per_h is not None:
                        lines.append(f"- Log switches: {per_h:.2f}/jam")
                    break
    if elapsed and dbtime:
        aas = dbtime / elapsed
        head = f"- AAS: {aas:.2f} (DB Time {dbtime:,.2f} mnt / Elapsed {elapsed:,.2f} mnt)"
        if cpus:
            head += f" - CPUs {cpus} -> load ratio {aas / cpus:.2f}"
        lines.insert(0, head)
    if not lines:
        return ""
    return "## Derived (script-computed; do not re-derive)\n" + "\n".join(lines) + "\n\n"


def main():
    ap = argparse.ArgumentParser(description="compact AWR HTML -> markdown")
    ap.add_argument("input")
    ap.add_argument("-o", "--out", default="/tmp/awr_pass1.md")
    ap.add_argument("--max-rows", type=int, default=10)
    ap.add_argument("--max-cell-chars", type=int, default=180)
    ap.add_argument("--only", help="emit only tables whose summary contains this substring")
    a = ap.parse_args()
    try:
        html = open(a.input, encoding="utf-8", errors="replace").read()
    except OSError as e:
        print(e, file=sys.stderr)
        return 1
    if "WORKLOAD REPOSITORY" not in html:
        print("not a classic AWR report (no WORKLOAD REPOSITORY title)", file=sys.stderr)
        return 2
    soup = BeautifulSoup(html, "lxml")
    tables = soup.find_all("table")
    if not tables:
        print("AWR in text format (no HTML tables); HTML report required", file=sys.stderr)
        return 3
    only = a.only.lower() if a.only else None
    out, n = [derived(soup)], 0
    for t in tables:
        summ = (t.get("summary") or "").strip()
        if only and only not in summ.lower():
            continue
        n += 1
        cap = a.max_rows
        for key, c in ROW_CAPS.items():
            if key in summ.lower():
                cap = max(cap, c)
        out.append(f"## {summ or f'(no summary, table #{n})'}")
        for tr in t.find_all("tr")[:cap]:
            cells = [c[:a.max_cell_chars] for c in _cells(tr)]
            if any(cells):
                out.append("| " + " | ".join(cells) + " |")
    open(a.out, "w", encoding="utf-8").write("\n".join(out) + "\n")
    print(f"tables={n} lines={len(out)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
