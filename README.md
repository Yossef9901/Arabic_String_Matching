# Exact String Matching on Arabic Text

Topic 15 compares KMP, Boyer–Moore–Horspool and Aho–Corasick on Arabic Van Dyck and English King James text. The C++17 harness also times a naive matcher, the platform's `std::boyer_moore_horspool_searcher`, and an Aho–Corasick transition-map ablation.

## Team

The instructor approved the six-member team. English spellings and assignments are provisional. All six members review the paper and presentation, and the team confirms actual contributions before submission. Edit the roster in [team.json](team.json) and rerun the draft generator to refresh the editable files and this list.

<!-- team:start -->
- **Youssef Mohamed Abdelaziz Hassan** — KMP, project integration, research question and introduction
- **Hanin Abdallah Ibrahim Hamed** — Boyer–Moore–Horspool, library baselines, algorithm complexity and performance
- **Eman Fathy Abdelfattah Ibrahim** — Arabic and English datasets, UTF-8, bytes versus Unicode code points
- **Hager Wagdy Mahmoud El-Sherbiny** — Correctness and randomized tests, benchmarking and performance measurement
- **Mohamed Walid Farag Farag Mohamed** — Aho–Corasick, multiple-pattern matching and transition-map ablation
- **Zeina Ahmed Mohamed Salem** — Statistical analysis, Wilcoxon tests, charts and interpretation
<!-- team:end -->

## Run

Install CPython 3.13 and a C++17 GCC or Clang toolchain. The recorded run used Python 3.13.13 and MSYS2 UCRT64 GCC 16.2.0 Rev4 on Windows. MSYS2 users can install GCC in the UCRT64 shell with `pacman -S --needed mingw-w64-ucrt-x86_64-gcc`. The runner checks the common UCRT64 path first on Windows. Use `--compiler /absolute/path/to/g++` or set `CXX` for another installation.

```text
python -m pip install -r requirements.txt
python run_all.py
```

`python run_all.py --test-only` builds and tests without downloading. `python run_all.py --analyze-only` regenerates seven figures and the CSV analysis from the currently saved raw measurements. Run fresh timings on an otherwise idle machine. Relative speed and p-values can change across runs.

See [data/README.md](data/README.md) for download links and preprocessing. Timing exclusions, distributions and software versions are in the paper and `results/environment.json`. The raw CSV has one row for each repetition and separates search, pattern setup, text decode and pattern decode. Scan-only timing consumes a match count. Every algorithm first returns and validates complete positions on each case. Empty patterns match nowhere, overlap is allowed and duplicate patterns retain their IDs. All audited starts are comparable in zero-based UTF-8 byte coordinates. The C++ analysis uses character comparisons for the textbook matchers and edge lookups for AC. An empty operation field denotes unavailable instrumentation for the library baseline. These events represent different operations.

## Supplemental AVX2 baseline and case audit

The original experiment retains the textbook oracle and standard-library Horspool. The supplemental byte study compares StringZilla 4.6.2 with custom and libstdc++ BMH on the identical 120 evaluation instances in one separate run. It uses the AVX2 kernel on x86-64-v3, reports all overlaps, and runs repeated literal searches for 16-pattern inputs. The comparison covers bytes and repeated literal workloads. Published timings use different texts, workloads or machines.

On a compatible x86-64-v3 processor, run:

```text
python scripts/byte_baseline.py
python scripts/review_cases.py
```

The optional baseline runner downloads and verifies the pinned header library, compiles all three contenders with the same flags and validates full hit positions before timing. It takes three warm-ups and nine samples per configuration. The raw CSV and run metadata are in the results directory. Use the baseline script with the analyze-only flag to recreate its summary CSV and manuscript table from saved timings. The case audit replays the John shifts and independently recomputes the Arabic 16-pattern ratio and p-values from the original data.

## Paper

Run `latexmk -pdf -outdir=../build manuscript.tex` from `paper/` with a current TeX Live installation. The author kit is Dagstuhl LIPIcs v2021.1.3. The delivered PDF was compiled with Tectonic 0.15.0. To use the same engine, run `tectonic --reruns 2 --outdir ../build manuscript.tex` from `paper/` after creating `build/`. Tectonic may fetch its TeX bundle on first use. Final chart and table inputs are generated from the raw results. Actual contributions and the three case interpretations await team confirmation.

## Publish after team review

Create an empty public repository named `Arabic_String_Matching` under the team's chosen GitHub account. From this project directory, run the following with your owner name substituted. Coordinate the commit and upstream URL with the team.

```text
git init -b main
git add .
git commit -m "Add reproducible Topic 15 experiments and course deliverables"
git remote add origin https://github.com/YOUR_TEAM_OWNER/Arabic_String_Matching.git
git push -u origin main
```

The recorded runs predate the first repository commit. Their source digests identify the timed implementations.

For editable draft regeneration, install python-docx and python-pptx and run python scripts/draft_deliverables.py. Export the revised Word documents to A4 PDFs and recompile the paper after roster edits.

