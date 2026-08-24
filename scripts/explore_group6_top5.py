import json
import random
from collections import Counter
from itertools import combinations
from pathlib import Path

GROUPS = list(combinations(range(10), 3))


def load(name):
    if name == "fc3d":
        return [tuple(row["digits"]) for row in json.load(open("data/digits/fc3d_official_history.json"))]
    rows = {}
    for path in Path("data/digits/raw/pl3").glob("page-*.json"):
        for row in json.load(open(path))["value"]["list"]:
            rows[row["lotteryDrawNum"]] = tuple(map(int, row["lotteryDrawResult"].split()))
    return [rows[issue] for issue in sorted(rows, key=int)]


def top_five(history, window, digit_weight):
    selected = history[-window:] if window else history
    digit_counts = Counter(digit for draw in selected for digit in draw)
    group_counts = Counter(tuple(sorted(draw)) for draw in selected if len(set(draw)) == 3)
    max_digit = max(digit_counts.values()) or 1
    max_group = max(group_counts.values()) or 1
    return set(sorted(
        GROUPS,
        key=lambda group: (
            -(digit_weight * sum(digit_counts[digit] for digit in group) / max_digit
              + (1 - digit_weight) * group_counts[group] / max_group),
            group,
        ),
    )[:5])


def hit(draw, groups):
    return int(len(set(draw)) == 3 and tuple(sorted(draw)) in groups)


for name, window, weight in [("fc3d", 0, 0.75), ("pl3", 20, 0.5)]:
    draws = load(name)
    rng = random.Random(260826)
    rows = []
    for index in range(240, len(draws)):
        candidate = hit(draws[index], top_five(draws[:index], window, weight))
        baseline = hit(draws[index], set(rng.sample(GROUPS, 5)))
        rows.append((candidate, baseline))
    blocks = [rows[:500], rows[500:1000], rows[1000:1500]]
    print(name, [(sum(a for a, _ in block), sum(b for _, b in block)) for block in blocks],
          "all", sum(a for a, _ in rows), sum(b for _, b in rows))
