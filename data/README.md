# Benchmark corpora

The source is eBible.org's chapter-per-file Read Aloud edition. The editions are Arabic Van Dyck ([Arabic source](https://ebible.org/details.php?id=arb-vd)) and King James 2006 ([English source](https://ebible.org/details.php?id=eng-kjv2006)). eBible identifies both texts as public domain in its [copyright catalog](https://ebible.org/Scriptures/copyright.php). The ZIP excludes source archives.

Run `python run_all.py` to fetch and verify the two archives. If your Python environment cannot access the network, download each archive from its source URL and save it as `data/cache/<edition>.zip`:

- [arb-vd.zip source](https://ebible.org/Scriptures/arb-vd_readaloud.zip)
- [eng-kjv2006.zip source](https://ebible.org/Scriptures/eng-kjv2006_readaloud.zip)

SHA-256 hashes are pinned in `scripts/instances.py`. The generator strips the per-file UTF-8 BOM, orders chapters numerically, joins their original contents with one LF and takes code-point prefixes. Chapter titles, chapter number lines, punctuation, CRLF, original spacing and Arabic diacritics are retained. No case folding, Unicode normalization, diacritic removal, or verse-text rewriting is applied. The editions are matched by book and genre, with book prefixes matched on code-point length rather than aligned verse endpoints. Their editorial differences remain a confound.

The evaluation uses 12 distinct books from each edition and 16,384 code points per book. Each block contains four single-pattern instances (4 and 12 code points crossed with present/absent) and one 16-pattern instance (four strings of each type). Presence and absence are enforced by the generator. Absent strings are edited text fragments using letters from the same script. Genesis is held separately for 2,048, 8,192, 16,384, 65,536 and 131,072 code-point runs, with fixed patterns sampled from the shortest prefix. These nested runs describe scaling only. Exact instance sizes, patterns, and hashes are in `results/instances.json`.

