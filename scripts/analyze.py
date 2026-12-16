"""Summarize timed repetitions and test paired changes across distinct books."""
from itertools import combinations
from pathlib import Path
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import wilcoxon
from paper_tables import write_paper_tables

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
TABLES = RESULTS / "tables"
FIGURES = RESULTS / "figures"
MAIN = ["KMP", "BMH", "AC_hash"]
ALL = ["Naive", "KMP", "BMH", "StdBMH", "AC_hash", "AC_tree"]
LABEL = {"AC_hash": "AC (hash)", "AC_tree": "AC (tree)", "StdBMH": "std::BMH"}
COLORS = dict(zip(ALL, ["#858b97", "#31588b", "#079588", "#9a5885", "#cd7642", "#624a9f"]))
LANGUAGES = ["Arabic", "English"]

def holm(values):
    order = np.argsort(values)
    adjusted = np.empty(len(values))
    adjusted[order] = np.minimum(1, np.maximum.accumulate(
        np.asarray(values)[order] * np.arange(len(values), 0, -1)))
    return adjusted

def comparison(rows, name, stratum, log_ratio):
    delta = np.round(np.asarray(log_ratio), 12)
    if len(delta) != 12 or not np.isfinite(delta).all():
        raise ValueError(f"Expected twelve finite book-level pairs: {name}, {stratum}")
    if np.all(delta == 0):
        statistic, p = 0.0, 1.0
    else:
        result = wilcoxon(delta, alternative="two-sided", method="exact")
        statistic, p = result.statistic, result.pvalue
    rows.append(dict(comparison=name, stratum=stratum, pairs=len(delta),
                     ratio=np.exp(np.median(delta)), statistic=statistic, p=p))

def save(fig, name):
    fig.savefig(FIGURES / f"{name}.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

def run():
    for d in (TABLES, FIGURES):
        d.mkdir(parents=True, exist_ok=True)
    raw = pd.read_csv(RESULTS / "raw.csv")
    keys = ["instance", "language", "book", "suite", "workload", "pattern_count",
            "encoding", "algorithm", "bytes", "points"]
    group = raw.groupby(keys, sort=False, dropna=False)
    sizes = group.size()
    reps = int(json.loads((RESULTS / "environment.json").read_text())["repetitions"])
    if (len(raw) != 140 * 2 * len(ALL) * reps or not (sizes == reps).all() or
        not (group.repetition.nunique() == reps).all() or
        not (raw.groupby("instance").matches.nunique() == 1).all() or (raw.search_ns <= 0).any()):
        raise ValueError("Incomplete run, inconsistent hit counts, or nonpositive runtime")
    summary = group.agg(search_ns=("search_ns", "median"), q1_ns=("search_ns", lambda x: x.quantile(.25)),
                        q3_ns=("search_ns", lambda x: x.quantile(.75)), prep_ns=("prep_ns", "median"),
                        text_decode_ns=("text_decode_ns", "median"), pattern_decode_ns=("pattern_decode_ns", "median"),
                        matches=("matches", "first"), operations=("operations", "first")).reset_index()
    summary.to_csv(TABLES / "instance_medians.csv", index=False)
    evaluation = summary[summary.suite == "evaluation"].copy()
    evaluation["work"] = np.where(evaluation.pattern_count == 1, "single", "multi")
    overview = evaluation.groupby(["language", "encoding", "work", "algorithm"], as_index=False).agg(
        search_ns=("search_ns", "median"), prep_ns=("prep_ns", "median"),
        text_decode_ns=("text_decode_ns", "median"), pattern_decode_ns=("pattern_decode_ns", "median"),
        operations=("operations", "median"), within_iqr_ns=("q3_ns", "median"))
    spread = evaluation.assign(iqr_ns=evaluation.q3_ns-evaluation.q1_ns).groupby(
        ["language","encoding","work","algorithm"]).iqr_ns.median()
    overview = overview.drop(columns="within_iqr_ns").join(
        spread.rename("median_within_iqr_ns"), on=["language","encoding","work","algorithm"])
    overview.to_csv(TABLES / "overall.csv", index=False)
    evaluation["log_runtime"] = np.log(evaluation.search_ns)
    blocks = evaluation.groupby(["language","work","book","encoding","algorithm"]).log_runtime.mean()
    tidy = blocks.unstack(["encoding","algorithm"])
    rows = []
    for lang in LANGUAGES:
        for work in ["single","multi"]:
            block = tidy.loc[(lang, work)]
            for enc in ["bytes","points"]:
                for a, b in combinations(MAIN, 2):
                    comparison(rows, f"{a}/{b}", f"{lang}/{work}/{enc}", block[enc,a]-block[enc,b])
                comparison(rows, "AC_tree/AC_hash", f"{lang}/{work}/{enc}", block[enc,"AC_tree"]-block[enc,"AC_hash"])
            for a in MAIN:
                comparison(rows, f"points/bytes {a}", f"{lang}/{work}", block["points",a]-block["bytes",a])
    for work in ["single","multi"]:
        ar, en = tidy.loc[("Arabic",work)], tidy.loc[("English",work)]
        for enc in ["bytes","points"]:
            for a,b in combinations(MAIN,2):
                comparison(rows, f"Arabic/English relative {a}/{b}", f"{work}/{enc}",
                           (ar[enc,a]-ar[enc,b])-(en[enc,a]-en[enc,b]))
    stats = pd.DataFrame(rows)
    stats["p_holm"] = holm(stats.p)
    stats["significance"] = np.where(stats.p_holm < .05, "*", "")
    stats.to_csv(TABLES / "wilcoxon.csv", index=False)
    write_paper_tables(TABLES / "paper_tables.tex", overview, stats)

    scaling = summary[(summary.suite == "scaling") & summary.algorithm.isin(MAIN)].copy()
    slopes = []
    for key, frame in scaling.groupby(["language","encoding","workload","algorithm"]):
        slope = np.polyfit(np.log(frame.points), np.log(frame.search_ns), 1)[0]
        slopes.append(dict(zip(["language","encoding","workload","algorithm","slope"], [*key, slope])))
    pd.DataFrame(slopes).to_csv(TABLES / "scaling_slopes.csv", index=False)
    evaluation[evaluation.book.isin(["EXO","MAT","JHN"])].to_csv(TABLES / "cases.csv", index=False)

    plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False,
                         "axes.titlecolor": "#142844", "font.size": 10,
                         "figure.facecolor": "white", "axes.axisbelow": True})
    def subset(language, encoding, work, algorithms):
        frame = overview[(overview.language == language) & (overview.encoding == encoding) & (overview.work == work)]
        return frame.set_index("algorithm").loc[algorithms]
    for work, filename in [("single","01_single_runtime"), ("multi","05_multi_runtime")]:
        fig, axes = plt.subplots(1, 2, figsize=(9, 3.5), layout="constrained", sharey=True)
        for ax, lang in zip(axes, LANGUAGES):
            x = np.arange(5)
            for j, enc in enumerate(["bytes","points"]):
                vals = subset(lang, enc, work, ALL[:5]).search_ns / 1000
                ax.bar(x + (j-.5)*.34, vals, .34, label=enc, color=["#31588b","#079588"][j])
            ax.set_xticks(x, [LABEL.get(a,a) for a in ALL[:5]], rotation=15)
            ax.set_title(lang)
            ax.grid(axis="y", alpha=.22)
        axes[0].set_ylabel("Median search time (µs)")
        axes[1].legend(frameon=False)
        save(fig, filename)

    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4), layout="constrained", sharey=True)
    for ax, work in zip(axes, ["single","multi"]):
        for enc, marker in [("bytes","o"),("points","s")]:
            ratio = np.exp(tidy.loc[("Arabic",work)][enc][MAIN] - tidy.loc[("English",work)][enc][MAIN])
            ax.plot([LABEL.get(a,a) for a in MAIN], ratio.median(), marker=marker, label=enc)
        ax.axhline(1,color="#737f8e",linewidth=.9)
        ax.set_title(work.title())
    axes[0].set_ylabel("Arabic / English search time")
    axes[1].legend(frameon=False)
    save(fig,"02_language_ratio")

    def ratio_chart(filename, names, selections, axis):
        fig, axes = plt.subplots(1, 2, figsize=(9, 3.5), layout="constrained", sharey=True)
        for ax, lang in zip(axes, LANGUAGES):
            for name, stratum, label, marker in selections:
                frame = stats[(stats.comparison == name) & (stats.stratum == stratum.format(lang=lang))]
                row = frame.iloc[0]
                ax.scatter(label, row.ratio, marker=marker, color="#079588" if marker == "s" else "#31588b")
                if row.significance:
                    ax.annotate("*", (label,row.ratio), xytext=(1,5), textcoords="offset points")
            ax.axhline(1, color="#737f8e", linewidth=.9)
            ax.set_title(lang)
            ax.tick_params(axis="x", rotation=20)
        axes[0].set_ylabel(axis)
        save(fig,filename)

    ratio_chart("03_representation", MAIN, [
        (f"points/bytes {a}", f"{{lang}}/{work}", f"{LABEL.get(a,a)}\n{work}", marker)
        for work, marker in [("single","o"),("multi","s")] for a in MAIN],
        "Code points / bytes")
    ratio_chart("06_ablation", ["AC_tree/AC_hash"], [
        ("AC_tree/AC_hash", f"{{lang}}/{work}/{enc}", f"{work}\n{enc}", marker)
        for work, marker in [("single","o"),("multi","s")] for enc in ["bytes","points"]],
        "AC tree / hash search time")

    fig, axes = plt.subplots(2, 2, figsize=(8, 6), layout="constrained")
    for i, lang in enumerate(LANGUAGES):
        for j, workload in enumerate(["present_12","multi_16"]):
            ax = axes[i,j]
            for a in MAIN:
                frame = scaling[(scaling.language == lang) & (scaling.workload == workload) &
                                (scaling.encoding == "points") & (scaling.algorithm == a)].sort_values("points")
                ax.loglog(frame.points, frame.search_ns/1000, marker="o", color=COLORS[a], label=LABEL.get(a,a))
            ax.set_title(f"{lang}, {'single' if j == 0 else '16 patterns'}")
            ax.grid(alpha=.18)
    for ax in axes[1]: ax.set_xlabel("Text length (code points)")
    for ax in axes[:,0]: ax.set_ylabel("Median search time (µs)")
    axes[0,0].legend(frameon=False)
    save(fig,"04_scaling")

    fig, axes = plt.subplots(1, 2, figsize=(9, 3.5), layout="constrained", sharey=True)
    for ax, lang in zip(axes, LANGUAGES):
        for work, marker in [("single","o"),("multi","s")]:
            for enc, colors in [("bytes","#31588b"),("points","#079588")]:
                counts = subset(lang,enc,work,MAIN).operations
                ax.plot([LABEL.get(a,a) for a in MAIN], counts, marker=marker, color=colors, label=f"{work}, {enc}")
        ax.set_yscale("log")
        ax.set_title(lang)
    axes[0].set_ylabel("Comparisons or transition probes")
    axes[1].legend(frameon=False)
    save(fig,"07_operations")
    print(f"Analyzed {len(raw):,} timed rows, {len(summary):,} configurations and {len(stats)} paired contrasts.")

if __name__ == "__main__":
    run()


