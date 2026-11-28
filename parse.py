"""Parse a WhatsApp chat export into Wordle and Connections results.

Usage: python3 parse.py [data/_chat.txt] [data/results.json]
"""

import json
import re
import sys
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

# Puzzle numbers map to calendar dates, so results are keyed by puzzle
# rather than by when the message was posted (people sometimes post late).
WORDLE_DAY_ZERO = date(2021, 6, 19)
CONNECTIONS_DAY_ZERO = date(2023, 6, 11)

# Players are matched on the first word of their chat display name.
PLAYERS = {"Dan", "Jenny", "Gary"}

MESSAGE_START = re.compile(
    r"^\u200e?\[(\d\d/\d\d/\d{4}, \d\d:\d\d:\d\d)\] ([^:]+): ", re.M
)
WORDLE = re.compile(r"Wordle ([\d,]+)(?: 🎉)? ([1-6X])/6(\*?)")
CONNECTIONS = re.compile(r"Connections\s*\nPuzzle #(\d+)[^\n]*\n((?:[🟨🟩🟦🟪]{4}\s*\n?)+)")


def messages(text):
    """Yield (timestamp, sender, body) for each message in the export."""
    starts = list(MESSAGE_START.finditer(text))
    for i, m in enumerate(starts):
        end = starts[i + 1].start() if i + 1 < len(starts) else len(text)
        when = datetime.strptime(m.group(1), "%d/%m/%Y, %H:%M:%S")
        yield when, m.group(2), text[m.end():end]


def parse(text):
    results = []
    for when, sender, body in messages(text):
        player = sender.split()[0]
        if player not in PLAYERS:
            continue
        for m in WORDLE.finditer(body):
            number = int(m.group(1).replace(",", ""))
            results.append({
                "game": "wordle",
                "player": player,
                "puzzle": number,
                "date": (WORDLE_DAY_ZERO + timedelta(days=number)).isoformat(),
                "guesses": None if m.group(2) == "X" else int(m.group(2)),
                "solved": m.group(2) != "X",
                "hard_mode": m.group(3) == "*",
                "posted": when.isoformat(),
            })
        for m in CONNECTIONS.finditer(body):
            number = int(m.group(1))
            rows = m.group(2).split()
            solid = sum(1 for row in rows if len(set(row)) == 1)
            results.append({
                "game": "connections",
                "player": player,
                "puzzle": number,
                "date": (CONNECTIONS_DAY_ZERO + timedelta(days=number)).isoformat(),
                "mistakes": len(rows) - solid,
                "solved": solid == 4,
                "posted": when.isoformat(),
            })
    return results


def dedupe(results):
    """Keep the first post per player per puzzle; report the repeats."""
    seen, kept, repeats = {}, [], []
    for r in results:
        key = (r["game"], r["player"], r["puzzle"])
        if key in seen:
            repeats.append((seen[key], r))
        else:
            seen[key] = r
            kept.append(r)
    return kept, repeats


def main():
    src = Path(sys.argv[1] if len(sys.argv) > 1 else "data/_chat.txt")
    dst = Path(sys.argv[2] if len(sys.argv) > 2 else "data/results.json")
    results, repeats = dedupe(parse(src.read_text(encoding="utf-8")))
    dst.write_text(json.dumps(results, indent=1), encoding="utf-8")

    counts = Counter((r["game"], r["player"]) for r in results)
    for (game, player), n in sorted(counts.items()):
        print(f"{game:12} {player:6} {n}")
    conflicting = [
        (a, b) for a, b in repeats
        if (a.get("guesses"), a.get("mistakes")) != (b.get("guesses"), b.get("mistakes"))
    ]
    print(f"{len(results)} results written to {dst}")
    print(f"{len(repeats)} repeat posts ignored, {len(conflicting)} with a different score")
    for a, b in conflicting:
        print("  conflict:", a["game"], a["player"], a["puzzle"], a["posted"], b["posted"])


if __name__ == "__main__":
    main()
