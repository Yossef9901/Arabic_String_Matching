"""Audit the three oral-defense cases against saved timings and the pinned corpus."""
from collections import Counter
from hashlib import sha256
import json
from statistics import mean
from tempfile import TemporaryDirectory
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

from analyze import holm
from instances import ROOT, cases, write_instance

def bmh_shifts(text, pattern):
    """Replay the original Horspool shift rule and tally the resulting steps."""
    width = len(pattern)
    shifts = {symbol: width - i - 1 for i, symbol in enumerate(pattern[:-1])}
    position = comparisons = matches = 0
    steps = Counter()
    while position + width <= len(text):
        j = width - 1
        while j >= 0:
            comparisons += 1
            if text[position + j] != pattern[j]:
                break
            j -= 1
        matches += j < 0
        step = shifts.get(text[position + width - 1], width)
        steps[step] += 1
        position += step
    return steps, comparisons, matches

def main():
    results = ROOT / "results"
    raw = pd.read_csv(results / "raw.csv")
    manifest = {r["instance"]: r for r in json.loads((results / "instances.json").read_text(encoding="utf-8"))}
    fields = ["search_ns", "prep_ns", "text_decode_ns", "pattern_decode_ns", "operations", "matches"]
    with TemporaryDirectory() as tmp:
        binary = Path(tmp) / "case.bin"
        for i, (lang, book, suite, workload, text, patterns) in enumerate(cases(), start=1):
            if i not in (1, 45, 59):
                continue
            write_instance(binary, text, patterns)
            assert sha256(binary.read_bytes()).hexdigest() == manifest[i]["instance_sha256"]
            print(f"\n{i}: {lang} {book}, {suite}/{workload}, {len(text.encode('utf-8'))} bytes and {len(text)} points")
            rows = raw[raw.instance == i].groupby(["encoding", "algorithm"])[fields].median()
            print(rows.to_string())
            if i == 1:
                pattern = patterns[0]
                assert not any(pattern[:n] == pattern[-n:] for n in range(1, len(pattern)))
                assert all(not any(pattern[:n] == pattern[:end][-n:] for n in range(1, end))
                           for end in range(1, len(pattern)+1))
                print("Code-point KMP prefix table: [0, 0, 0, 0]")
            if i == 59:
                for name, source, query in [("bytes", text.encode(), patterns[0].encode()),
                                             ("points", text, patterns[0])]:
                    steps, comparisons, matches = bmh_shifts(source, query)
                    row = rows.loc[name,"BMH"]
                    assert comparisons == row.operations and matches == row.matches
                    print(f"{name}: pattern length={len(query)}, visited windows={sum(steps.values())}, "
                          f"mean advance={mean(steps.elements()):.4f}, histogram={dict(sorted(steps.items()))}")
    selected = raw[(raw.language == "Arabic") & (raw.encoding == "points") &
                   (raw.suite == "evaluation") & (raw.workload == "multi_16")]
    paired = selected.groupby(["book", "algorithm"]).search_ns.median().unstack()
    log_ratio = (np.log(paired.BMH) - np.log(paired.AC_hash)).round(12)
    ratio, p = np.exp(np.median(log_ratio)), wilcoxon(log_ratio, method="exact").pvalue
    stats = pd.read_csv(results / "tables/wilcoxon.csv")
    mask = stats.comparison.eq("BMH/AC_hash") & stats.stratum.eq("Arabic/multi/points")
    row = stats[mask].iloc[0]
    assert len(paired) == 12 and np.isclose(ratio, row.ratio) and np.isclose(p, row.p)
    p_holm = holm(stats.p.mask(mask,p))[mask.to_numpy()][0]
    assert np.isclose(p_holm, row.p_holm)
    print(f"\nPaired BMH/AC hash: {ratio:.8f}x, raw p={p:.8f}, Holm p={p_holm:.8f} (56 tests)")

if __name__ == "__main__":
    main()

