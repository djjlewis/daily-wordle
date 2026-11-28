"""Build the leaderboard page and CSV from parsed results.

Usage: python3 build.py [data/results.json] [docs/index.html]
"""

import csv
import io
import json
import sys
from collections import defaultdict
from pathlib import Path

WORDLE_FAIL_SCORE = 7  # a failed Wordle (X/6) counts as 7

CSV_COLUMNS = [
    "date", "player",
    "wordle_puzzle", "wordle_guesses", "wordle_solved", "wordle_hard_mode", "wordle_score",
    "connections_puzzle", "connections_mistakes", "connections_solved",
    "combined_score",
]


def daily(results):
    """One entry per date: {date, scores: {player: {w, c}}}; w/c absent if not posted."""
    days = defaultdict(dict)
    for r in results:
        entry = days[r["date"]].setdefault(r["player"], {})
        if r["game"] == "wordle":
            entry["w"] = r["guesses"] if r["solved"] else WORDLE_FAIL_SCORE
        else:
            entry["c"] = r["mistakes"]
    return [{"date": d, "scores": days[d]} for d in sorted(days)]


def to_csv(results):
    """One row per player per day, with both games side by side."""
    rows = defaultdict(dict)
    for r in results:
        row = rows[(r["date"], r["player"])]
        if r["game"] == "wordle":
            row["wordle_puzzle"] = r["puzzle"]
            row["wordle_guesses"] = r["guesses"] if r["solved"] else "X"
            row["wordle_solved"] = r["solved"]
            row["wordle_hard_mode"] = r["hard_mode"]
            row["wordle_score"] = r["guesses"] if r["solved"] else WORDLE_FAIL_SCORE
        else:
            row["connections_puzzle"] = r["puzzle"]
            row["connections_mistakes"] = r["mistakes"]
            row["connections_solved"] = r["solved"]
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=CSV_COLUMNS, lineterminator="\n")
    writer.writeheader()
    for (day, player), row in sorted(rows.items()):
        if "wordle_score" in row and "connections_mistakes" in row:
            row["combined_score"] = row["wordle_score"] + row["connections_mistakes"]
        writer.writerow({"date": day, "player": player, **row})
    return out.getvalue()


def main():
    src = Path(sys.argv[1] if len(sys.argv) > 1 else "data/results.json")
    dst = Path(sys.argv[2] if len(sys.argv) > 2 else "docs/index.html")
    results = json.loads(src.read_text(encoding="utf-8"))
    days = daily(results)
    csv_text = to_csv(results)

    template = (Path(__file__).parent / "template.html").read_text(encoding="utf-8")
    page = template.replace("/*DATA*/[]", json.dumps(days, separators=(",", ":")))
    # Embedded so the download button works wherever the page is hosted.
    page = page.replace('/*CSV*/""', json.dumps(csv_text).replace("</", "<\\/"))

    dst.parent.mkdir(exist_ok=True)
    dst.write_text(page, encoding="utf-8")
    (dst.parent / "results.csv").write_text(csv_text, encoding="utf-8")
    print(f"{len(days)} days written to {dst}")
    print(f"{csv_text.count(chr(10)) - 1} rows written to {dst.parent / 'results.csv'}")


if __name__ == "__main__":
    main()
