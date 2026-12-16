"""Run the optional, pinned StringZilla AVX2 comparison on an x86-64-v3 CPU."""
import argparse
import csv
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from urllib.request import urlretrieve
from zipfile import ZipFile

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

from analyze import holm
from instances import ROOT, SEED, cases, write_instance

VERSION = "4.6.2"
DIGEST = "2d9e8b1a3cc75ac315c8feab9eeb95982ba97db8e4a6918c057960cd7e037373"
URL = f"https://codeload.github.com/ashvardanian/StringZilla/zip/refs/tags/v{VERSION}"
ALGORITHMS = ("BMH", "StdBMH", "StringZilla")
REPETITIONS = 9
RESULTS = ROOT / "results"

def library(build):
    archive = build / f"stringzilla-{VERSION}.zip"
    if not archive.exists():
        pending = archive.with_suffix(".part")
        urlretrieve(URL, pending)
        if sha256(pending.read_bytes()).hexdigest() != DIGEST:
            raise ValueError("Downloaded StringZilla archive hash mismatch")
        pending.replace(archive)
    if sha256(archive.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Cached StringZilla archive hash mismatch")
    destination = build / "stringzilla"
    prefix = f"StringZilla-{VERSION}/include/stringzilla/"
    with ZipFile(archive) as source:
        headers = destination / prefix
        headers.mkdir(parents=True, exist_ok=True)
        for name in source.namelist():
            if name.startswith(prefix) and Path(name).suffix == ".h":
                (headers / Path(name).name).write_bytes(source.read(name))
    return headers.parent

def summarize():
    raw = pd.read_csv(RESULTS / "byte_baseline_raw.csv")
    grouped = raw.groupby(["instance", "book", "language", "work", "algorithm"])
    if (len(raw) != 120 * len(ALGORITHMS) * REPETITIONS or
        not (grouped.size() == REPETITIONS).all() or
        not (grouped.repetition.nunique() == REPETITIONS).all() or
        not (raw.groupby("instance").matches.nunique() == 1).all() or (raw.search_ns <= 0).any()):
        raise ValueError("Incomplete supplemental run or inconsistent match counts")
    med = grouped.search_ns.agg(median_ns="median",
        iqr_ns=lambda t: t.quantile(.75)-t.quantile(.25)).reset_index()
    rows = []
    for (language, work), block in med.groupby(["language", "work"]):
        log = block.assign(log_ns=np.log(block.median_ns)).groupby(["book", "algorithm"]).log_ns.mean().unstack()
        for prior in ("BMH", "StdBMH"):
            delta = (log[prior] - log.StringZilla).round(12)
            assert len(delta) == 12
            p = 1.0 if np.all(delta == 0) else wilcoxon(delta, method="exact").pvalue
            def summary(algorithm, field):
                return block[block.algorithm == algorithm][field].median() / 1000
            rows.append({"language": language, "work": work, "pairs": len(delta), "comparison": prior,
                "baseline_median_us": summary(prior, "median_ns"), "baseline_iqr_us": summary(prior, "iqr_ns"),
                "stringzilla_median_us": summary("StringZilla", "median_ns"),
                "stringzilla_iqr_us": summary("StringZilla", "iqr_ns"), "paired_ratio": np.exp(np.median(delta)),
                "p": p})
    summary = pd.DataFrame(rows)
    summary["p_holm"] = holm(summary.p)
    summary.to_csv(RESULTS / "tables/byte_baseline.csv", index=False)
    lines = [
        r"\begin{table}[htbp]\centering",
        r"\caption{Supplemental byte search times on the same 120 evaluation instances. Values show medians of instance medians in microseconds, with median within-instance IQR in parentheses. All contenders were timed in the separate AVX2-targeted build.}",
        r"\label{tab:byte-simd}\begin{tabular}{llrrr}\toprule",
        r"Language & Patterns & Custom BMH & libstdc++ BMH & StringZilla AVX2\\\midrule",
    ]
    for language in ("Arabic", "English"):
        for work, count in (("single",1),("multi",16)):
            subset = summary[(summary.language == language) & (summary.work == work)].set_index("comparison")
            bmh, std = subset.loc["BMH"], subset.loc["StdBMH"]
            def cell(value, iqr):
                return f"{value:.2f} ({iqr:.2f})"
            lines.append(f"{language} & {count} & " + cell(bmh.baseline_median_us, bmh.baseline_iqr_us)
                        + " & " + cell(std.baseline_median_us, std.baseline_iqr_us)
                        + r" & \textbf{" + cell(bmh.stringzilla_median_us, bmh.stringzilla_iqr_us) + r"}\\")
    lines.append(r"\bottomrule\end{tabular}\end{table}")
    (RESULTS / "tables/byte_baseline.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(summary.to_string(index=False))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", default=os.environ.get("CXX"))
    parser.add_argument("--analyze-only", action="store_true")
    args = parser.parse_args()
    if args.analyze_only:
        summarize()
        return

    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    from run_all import FLAGS
    default = Path("C:/msys64/ucrt64/bin/g++.exe")
    compiler = shutil.which(args.compiler or (str(default) if os.name == "nt" and default.exists() else "g++"))
    if not compiler:
        parser.error("GCC or Clang is required")
    env = dict(os.environ, PATH=str(Path(compiler).parent) + os.pathsep + os.environ["PATH"])
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    executable = build / ("byte_baseline.exe" if os.name == "nt" else "byte_baseline")
    include = library(build)
    flags = [*FLAGS, "-march=x86-64-v3"]
    subprocess.run([compiler, *flags, "-isystem", str(include), "scripts/byte_baseline.cpp",
                    "-o", str(executable)], env=env, check=True)
    subprocess.run([str(executable), "--test"], env=env, check=True)
    manifest = {row["instance"]: row for row in json.loads((RESULTS / "instances.json").read_text(encoding="utf-8"))}
    temp = build / "byte_baseline_instance.bin"
    pending = RESULTS / "byte_baseline_raw.csv.part"
    with pending.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow("instance language book workload work bytes algorithm repetition search_ns matches".split())
        for i, (lang, book, suite, workload, text, patterns) in enumerate(cases(), start=1):
            if suite != "evaluation":
                continue
            write_instance(temp, text, patterns)
            if sha256(temp.read_bytes()).hexdigest() != manifest[i]["instance_sha256"]:
                raise ValueError(f"Instance {i} differs from original manifest")
            output = subprocess.check_output([str(executable), str(temp)], env=env, text=True)
            for row in csv.reader(output.splitlines()):
                writer.writerow([i, lang, book, workload, "single" if len(patterns) == 1 else "multi",
                                 len(text.encode("utf-8")), *row])
    pending.replace(RESULTS / "byte_baseline_raw.csv")
    source_paths = [ROOT/"scripts/byte_baseline.cpp", ROOT/"scripts/byte_baseline.py",
                    ROOT/"src/match.hpp", ROOT/"tests/test.hpp"]
    metadata = {"library": f"StringZilla {VERSION}", "library_url": URL, "library_archive_sha256": DIGEST,
                "run_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "os": platform.platform(), "cpu": os.environ.get("PROCESSOR_IDENTIFIER") or platform.processor(),
                "compiler": subprocess.check_output([compiler, "--version"], env=env, text=True).splitlines()[0],
                "source_sha256": {p.relative_to(ROOT).as_posix(): sha256(p.read_bytes()).hexdigest() for p in source_paths},
                "flags": flags, "encoding": "bytes", "kernel": "sz_find_haswell (AVX2)",
                "seed": SEED, "warmups": 3, "repetitions": REPETITIONS}
    (RESULTS / "byte_baseline_environment.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    summarize()

if __name__ == "__main__":
    main()

