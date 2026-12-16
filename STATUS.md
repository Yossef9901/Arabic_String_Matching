# Final compliance review

## Public repository

Published on the [team's public GitHub repository](https://github.com/Yossef9901/Arabic_String_Matching). GitHub's unauthenticated API returned HTTP 200 and confirmed public visibility. The default branch is main.

The instructor approved a six-member team. The six provisional English names and proposed assignments are consistent across the proposal, progress report, paper, presentation and README. Each member has two slides and 100 seconds of planned speaking time. Actual contributions and the three case interpretations await team confirmation.

## Eleven technical requirements

| Requirement | Review |
| --- | --- |
| 1. Research question | Stated in the introduction and answered in the conclusion by representation, workload and edition. |
| 2. Strong, fair baselines | Naive, libstdc++ Horspool and a separate StringZilla 4.6.2 AVX2 comparison with shared flags, input hashes and overlap semantics. The modern baseline covers byte literals and repeated literal scans on 16-pattern inputs. Published results used different instances or systems. |
| 3. Real benchmark instances | Pinned public-domain Arabic Van Dyck and English King James eBible editions, 12 paired evaluation books and a separate Genesis scaling set. |
| 4. Measurement | Compiled C++17 at -O3, three warm-ups, nine measurements, medians and IQR, plus separate phase timing and operation counts in the main experiment. |
| 5. Correctness first | Eight fixed checks, seven malformed inputs and 1,000 random trials in the main suite. Supplemental StringZilla fixed and randomized checks plus full position checks on each measured input. |
| 6. Tuning | Prespecified workloads and shared compiler flags, with no data-dependent tuning. |
| 7. Significance | Fifty-six main Wilcoxon contrasts with Holm correction and eight supplemental contrasts in a separate family. Arabic code-point BMH/hash AC was 2.52853844× with adjusted p = 0.02734375. |
| 8. Scaling and theory | Five input sizes, log–log fits and interpretation of nested Genesis prefixes. |
| 9. Ablation | Hash and ordered-tree AC differ in transition storage and have equal transition-probe counts. |
| 10. Instance analysis | John byte BMH, Exodus point KMP and Matthew point AC distinguish measured timings, structural replay and proposed explanations. Speaker notes include oral-defense explanations. |
| 11. Reproducibility | Pinned inputs, dependencies and seeds, one-command pipeline, raw results, source hashes, and optional baseline and case-audit commands. |

## Five graded deliverables

| Deliverable | Review |
| --- | --- |
| Proposal | Editable Word and two-page A4 PDF with six proposed assignments and six academic references. |
| Progress report | Editable Word and two-page A4 PDF covering tests, measured results, published baseline context and remaining work. |
| Final paper | Official LIPIcs source and compiled PDF with 11 main pages, references and appendix. The code availability section links to GitHub. |
| Code repository | Published publicly on GitHub and verified without signing in. |
| Presentation | Editable 16:9 PowerPoint with 12 slides, two native charts and notes for six speakers. Slide 12 links to the repository. |

The archive includes the 15,120 original timing rows and the 3,240 supplemental byte timings. The publication update preserves both datasets and their corresponding results.
