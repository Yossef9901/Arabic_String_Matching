"""Compile, test, benchmark, and regenerate analysis with one command."""
import argparse
import csv
from hashlib import sha256
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone

from scripts.instances import ROOT, SOURCES, SEED, cases, write_instance

FLAGS = ["-std=c++17", "-O3", "-Wall", "-Wextra", "-pedantic",
         "-finput-charset=UTF-8", "-fexec-charset=UTF-8"]
COLUMNS = "encoding algorithm repetition prep_ns search_ns matches operations bytes points text_decode_ns pattern_decode_ns".split()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", default=os.environ.get("CXX"))
    parser.add_argument("--repetitions", type=int, default=9)
    parser.add_argument("--test-only", action="store_true")
    parser.add_argument("--analyze-only", action="store_true")
    args = parser.parse_args()
    os.chdir(ROOT)
    if args.analyze_only:
        subprocess.run([sys.executable, "scripts/analyze.py"], check=True)
        return
    if args.repetitions < 5:
        parser.error("At least five repetitions are required")
    default = Path("C:/msys64/ucrt64/bin/g++.exe")
    compiler = args.compiler or (str(default) if os.name == "nt" and default.exists() else "g++")
    resolved = shutil.which(compiler)
    if not resolved:
        parser.error(f"Compiler not found: {compiler}")
    env = dict(os.environ)
    env["PATH"] = str(Path(resolved).parent) + os.pathsep + env["PATH"]
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    executable = build / ("matcher.exe" if os.name == "nt" else "matcher")
    subprocess.run([resolved, *FLAGS, "src/main.cpp", "-o", str(executable)], check=True, env=env)
    subprocess.run([str(executable), "--test"], check=True, env=env)
    if args.test_only:
        return

    results = ROOT / "results"
    results.mkdir(exist_ok=True)
    git = subprocess.run(["git", "rev-parse", "HEAD"], text=True, capture_output=True) if shutil.which("git") else None
    commit = git.stdout.strip() if git and git.returncode == 0 else ""
    sources = [*sorted(Path("src").glob("*")), Path("tests/test.hpp"), Path("scripts/instances.py"), Path("run_all.py")]
    digest = sha256(b"".join(p.read_bytes() for p in sources)).hexdigest()
    run = datetime.now(timezone.utc).isoformat(timespec="seconds")
    instance_path = build / "instance.bin"
    pending = results / "raw.csv.part"
    manifest = []
    with pending.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["run_utc", "commit", "source_sha256", "instance", "language", "book",
                         "suite", "workload", "pattern_count", *COLUMNS])
        for case, (lang, book, suite, workload, text, patterns) in enumerate(cases(), start=1):
            write_instance(instance_path, text, patterns)
            output = subprocess.check_output([str(executable), str(instance_path), str(args.repetitions)], env=env, text=True)
            for row in csv.reader(output.splitlines()):
                writer.writerow([run, commit, digest, case, lang, book, suite, workload, len(patterns), *row])
            manifest.append({"instance": case, "language": lang, "book": book, "suite": suite,
                             "workload": workload, "bytes": len(text.encode("utf-8")), "points": len(text),
                             "alphabet_points": len(set(text)), "patterns": patterns,
                             "instance_sha256": sha256(instance_path.read_bytes()).hexdigest()})
    pending.replace(results / "raw.csv")
    (results / "instances.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    compiler_version = subprocess.check_output([resolved, "--version"], text=True, env=env).splitlines()[0]
    metadata = {"run_utc": run, "os": platform.platform(), "cpu": os.environ.get("PROCESSOR_IDENTIFIER") or platform.processor(),
                "machine": platform.machine(), "logical_cpus": os.cpu_count(), "compiler": compiler_version,
                "flags": FLAGS, "commit": commit or None, "source_sha256": digest, "seed": SEED,
                "repetitions": args.repetitions, "warmups": 3, "sources": SOURCES,
                "python": platform.python_version(), "packages": {
                    p: importlib.metadata.version(p) for p in ["numpy", "pandas", "matplotlib", "scipy"]}}
    if os.name == "nt":
        try:
            metadata["cpu"] = subprocess.check_output(
                ["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_Processor).Name"],
                text=True, timeout=10).strip() or metadata["cpu"]
        except (OSError, subprocess.SubprocessError):
            pass
    (results / "environment.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    subprocess.run([sys.executable, "scripts/analyze.py"], check=True)

if __name__ == "__main__":
    main()

