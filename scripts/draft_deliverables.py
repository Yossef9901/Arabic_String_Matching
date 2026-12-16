"""Create the editable course drafts from the checked-in measurements."""
import csv
import json
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor as SlideColor
from pptx.enum.chart import XL_CHART_TYPE
from pptx.util import Inches, Pt as SlidePt

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "deliverables"
DEST.mkdir(exist_ok=True)
TITLE = "Exact String Matching on Arabic Text"
SUBTITLE = "An Experimental Comparison of KMP, Boyer–Moore–Horspool, and Aho–Corasick"
QUESTION = ("Do KMP, Boyer–Moore–Horspool, and Aho–Corasick rank differently on Arabic UTF-8 text "
            "than on English text, and does matching bytes versus Unicode code points affect performance?")
NAVY, TEAL, GRAY, WHITE = "142844", "087E74", "526379", "FFFFFF"
TEAM = json.loads((ROOT / "team.json").read_text(encoding="utf-8"))
REFS = [
    "Knuth, Morris and Pratt (1977). Fast Pattern Matching in Strings. doi:10.1137/0206024.",
    "Boyer and Moore (1977). A Fast String Searching Algorithm. doi:10.1145/359842.359859.",
    "Horspool (1980). Practical Fast Searching in Strings. doi:10.1002/spe.4380100608.",
    "Aho and Corasick (1975). Efficient String Matching: An Aid to Bibliographic Search. doi:10.1145/360825.360855.",
    "Hume and Sunday (1991). Fast String Searching. doi:10.1002/spe.4380211105.",
    "Lecroq (1995). Experimental Results on String Matching Algorithms. doi:10.1002/spe.4380250703.",
]
with (ROOT / "results/tables/overall.csv").open(newline="") as stream:
    OVERALL = {(r["language"],r["encoding"],r["work"],r["algorithm"]): r for r in csv.DictReader(stream)}
with (ROOT / "results/tables/wilcoxon.csv").open(newline="") as stream:
    STATS = {(r["comparison"],r["stratum"]): r for r in csv.DictReader(stream)}

with (ROOT / "results/tables/byte_baseline.csv").open(newline="") as stream:
    BYTE = {(r["language"], r["work"], r["comparison"]): r for r in csv.DictReader(stream)}

def refresh_roster_sources():
    # The experimental roles are an allocation for review and presentation.
    parts = ["% Generated from team.json by scripts/draft_deliverables.py",
             "% The class expects an affiliation argument. Render it empty until an affiliation is supplied."]
    parts.extend(r"\author{" + member["name"] + r"}{\mbox{}}{}{}{}" for member in TEAM)
    parts.append(r"\newcommand{\proposedcontributions}{%")
    for member in TEAM:
        role = member["role"].replace("–", "--").replace("Correctness", "correctness").replace("Statistical", "statistical")
        parts.append(f"\\textbf{{{member['name']}}} covers {role}.")
    parts.append("}")
    (ROOT / "paper/team.tex").write_text("\n".join(parts) + "\n", encoding="utf-8")
    path = ROOT / "README.md"
    original = path.read_text(encoding="utf-8")
    before, marker, rest = original.partition("<!-- team:start -->")
    if not marker:
        raise ValueError("README roster marker missing")
    _, marker, after = rest.partition("<!-- team:end -->")
    if not marker:
        raise ValueError("README end-of-roster marker missing")
    roster = "\n".join(f"- **{m['name']}** — {m['role']}" for m in TEAM)
    path.write_text(before + "<!-- team:start -->\n" + roster + "\n<!-- team:end -->" + after,
                    encoding="utf-8")

def runtime(lang, enc, work, alg, field="search_ns"):
    return float(OVERALL[lang,enc,work,alg][field]) / 1000

def field(paragraph, kind):
    element = OxmlElement("w:fldSimple")
    element.set(qn("w:instr"), kind)
    paragraph._p.append(element)

def base(label):
    d = Document()
    s = d.sections[0]
    s.page_width, s.page_height = Cm(21), Cm(29.7)
    s.left_margin = s.right_margin = Cm(2)
    s.top_margin, s.bottom_margin = Cm(1.75), Cm(1.65)
    s.footer_distance = Cm(.7)
    for name, size, color in [("Normal",11.5,"202732"),("Title",21,NAVY),
                               ("Heading 1",14,NAVY),("Heading 2",12,TEAL)]:
        style = d.styles[name]
        style.font.name, style.font.size = "Times New Roman", Pt(size)
        style.font.color.rgb = RGBColor.from_string(color)
        fonts = style.element.get_or_add_rPr().rFonts
        for attr in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
            fonts.attrib.pop(qn(f"w:{attr}"), None)
        style.paragraph_format.space_after = Pt(7)
        style.paragraph_format.line_spacing = 1.12
    for border in d.styles["Title"].element.xpath("./w:pPr/w:pBdr/w:bottom"):
        border.set(qn("w:val"),"nil")
    foot = s.footer.paragraphs[0]
    foot.alignment = WD_ALIGN_PARAGRAPH.CENTER
    field(foot,"PAGE")
    d.add_paragraph(label, style="Heading 2")
    d.add_paragraph(TITLE, style="Title")
    d.add_paragraph(SUBTITLE)
    return d

def section(d, title, *body):
    d.add_heading(title, 1)
    for p in body:
        d.add_paragraph(p)

def table(d, header, rows, widths):
    t = d.add_table(rows=1, cols=len(header))
    t.style = "Light Shading Accent 1"
    t.autofit = False
    for col, width in zip(t.columns, widths): col.width = Cm(width)
    t.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    for index, values in enumerate([header, *rows]):
        cells = t.rows[0].cells if index == 0 else t.add_row().cells
        for cell, value, width in zip(cells, values, widths):
            cell.width = Cm(width)
            cell.text = str(value)
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.space_before = Pt(3)
            if index == 0: p.paragraph_format.keep_with_next = True
    return t

def proposal():
    d = base("Topic 15 | Project proposal")
    section(d, "Research question", QUESTION)
    section(d, "Motivation and hypotheses",
        "Exact matching supports search and text processing without changing spelling or diacritics. Arabic UTF-8 generally represents letters and combining marks with multiple bytes. The representation changes both the number and distribution of symbols encountered by a searcher.",
        "We expect byte-based BMH to benefit from cheap skip lookups for single patterns. We expect code points to reduce the scanning work of KMP and AC on Arabic and expect AC to benefit from sharing one pass over the text as the pattern set grows. We will evaluate preprocessing and conversion separately.")
    section(d, "Algorithms and baselines",
        "Implement KMP, BMH and AC in C++17. Use brute force as a textbook baseline and the C++ standard library Horspool searcher for a portable, same-family comparison. Evaluate StringZilla’s AVX2 exact byte search on matching workloads in a separate comparison.")
    section(d, "Data and experimental design",
        "Use the public-domain eBible Arabic Van Dyck and English King James editions. Compare 12 corresponding book prefixes at 16,384 code points. Cross 4- and 12-code-point patterns with presence and absence and test a 16-pattern mixed workload. Use five Genesis prefix sizes for scaling. Preserve diacritics, case and text punctuation.",
        "Check all matches against brute force before timing. Compile with GCC optimization, warm each configuration three times and record at least five measurements. Measure scan time, preprocessing, UTF-8 conversion, matches and operation counts. Report medians with IQR and run paired Wilcoxon tests over the distinct book blocks.")
    d.add_page_break()
    section(d, "Expected contributions",
        "An exact-matching harness with shared semantics for UTF-8 bytes and code points, a pinned and reproducible benchmark, and an account of when representation or pattern count changes the ranking. A one-component AC transition-map ablation will help interpret runtime differences.")
    roster_table(d)
    section(d, "Related work", *REFS)
    d.save(DEST / "Proposal.docx")

def roster_table(d):
    d.add_heading("Proposed team responsibilities", 1)
    d.add_paragraph("The instructor approved the six-member team. The proposed roles await confirmation of actual contributions. All members will review the paper and presentation.")
    table(d, ["Team member", "Assigned scope"], [(m["name"], m["role"]) for m in TEAM], [7.1, 9.9])

def progress():
    d = base("Topic 15 | Progress report | 16 December 2026")
    section(d, "Implementation and correctness",
        "The C++17 harness implements KMP, BMH, naive exact matching, the standard-library BMH baseline and hash- and tree-transition AC. Both representations passed eight fixed checks, seven malformed UTF-8 checks and 1,000 seeded trials. Complete positions are checked against the naive oracle before timing. StringZilla passed fixed and randomized wrapper tests and position checks on all 120 supplemental inputs.")
    section(d, "Completed benchmark",
        "The main Windows 11 run used an AMD Ryzen 5 PRO 6650U and MSYS2 GCC 16.2.0 with -O3. It covered 140 inputs, 1,680 configurations and 15,120 timings. Search, pattern setup and UTF-8 decoding were measured separately. The saved timings were retained for this review.")
    d.add_heading("Arabic search medians",1)
    table(d, ["Workload", "Byte BMH", "Point KMP", "Point hash AC"],
          [(label, f"{runtime('Arabic','bytes',work,'BMH'):.2f}",
            f"{runtime('Arabic','points',work,'KMP'):.2f}",
            f"{runtime('Arabic','points',work,'AC_hash'):.2f}")
           for label,work in [("Single pattern","single"),("16 patterns","multi")]], [4.7,4.1,4.1,4.1])
    d.add_paragraph("Values are medians of case medians in microseconds. The main run excludes decoding from search time.")
    row = BYTE["Arabic","single","BMH"]
    section(d, "Supplemental comparison with an optimized library",
        f"In a separate byte-only run, StringZilla 4.6.2 AVX2 took {float(row['stringzilla_median_us']):.2f} µs for Arabic single patterns, versus {float(row['baseline_median_us']):.2f} µs for custom BMH. Each contender used the same compiler flags and reported all overlaps. The paired BMH/StringZilla ratio was {float(row['paired_ratio']):.2f}× (Holm-adjusted p = {float(row['p_holm']):.4f}). The library comparison also covered repeated searches over 16 patterns.",
        "Horspool (1980) and Lecroq (1995) provide published algorithm and workload context. Their texts and systems differ from this run, so the same-instance numeric comparison uses the two independently timed library implementations.")
    d.add_page_break()
    roster_table(d)
    section(d, "Case interpretations for team review",
        "John, absent pattern. Byte BMH took 27.5 µs with 5,386 comparisons. A deterministic replay found a mean advance of 6.41 bytes. Shift lookup cost is a plausible contributor.",
        "Exodus, present pattern. Code-point KMP took 18.8 µs with seven matches. Decoding the text took 96.6 µs separately, which matters when searching raw UTF-8 once.",
        "Matthew, 16 patterns. Code-point hash AC took 314.3 µs versus 773.3 µs for repeated BMH. Across the 12 Arabic books the paired ratio was 2.53× (Holm-adjusted p = 0.0273).")
    section(d, "Remaining review and publication",
        "Confirm the provisional English spellings, individual contributions and the case explanations. Rehearse six speaking segments and verify the public repository on the team’s GitHub account. The results cover one genre and one CPU. The supplemental AVX2 library comparison covers bytes and repeated literal searches.")
    d.save(DEST / "Progress_Report.docx")


def slide_text(slide, name, x, y, w, h, value, size=22, color=NAVY, bold=False):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    box.name = name
    tf = box.text_frame
    tf.word_wrap = True
    for i,line in enumerate(value.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = line
        p.font.name = "Aptos"
        p.font.size = SlidePt(size)
        p.font.bold = bold
        p.font.color.rgb = SlideColor.from_string(color)
    return box

def chart(slide, work):
    data = CategoryChartData()
    algs = ["KMP","BMH","AC_hash"]
    data.categories = ["KMP","BMH","AC (hash)"]
    for lang in ["Arabic","English"]:
        for enc in ["bytes","points"]:
            data.add_series(f"{lang}, {enc}", [runtime(lang,enc,work,a) for a in algs])
    out = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(.72), Inches(1.54),
                                 Inches(11.9), Inches(4.65), data).chart
    out.has_legend = False
    out.category_axis.tick_labels.font.size = SlidePt(17)
    out.value_axis.tick_labels.font.size = SlidePt(14)
    out.value_axis.minimum_scale = 0
    out.value_axis.has_title = True
    out.value_axis.axis_title.text_frame.text = "Median search time (µs)"
    out.value_axis.axis_title.text_frame.paragraphs[0].font.size = SlidePt(15)
    labels = ["Arabic, bytes", "Arabic, points", "English, bytes", "English, points"]
    colors = ["142844","087E74","6B83A5","55ABA2"]
    for i, (label, color) in enumerate(zip(labels, colors)):
        slide_text(slide, "Series legend", 1.52 + i * 2.67, 6.18, 2.45, .52,
                   f"■  {label}", 16, color, True)
    for series,color in zip(out.series, colors):
        series.format.fill.solid()
        series.format.fill.fore_color.rgb = SlideColor.from_string(color)

def presentation():
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)
    deck.core_properties.title = TITLE

    def new(title, owner, timing, notes, dark=False):
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = SlideColor.from_string(NAVY if dark else WHITE)
        name = TEAM[owner-1]["name"]
        slide_text(slide,"Title",.67,.46,12,.82,title,32,WHITE if dark else NAVY,True)
        slide_text(slide,"Presenter",.72,7.0,11,.3,name,12,"A5DED6" if dark else GRAY)
        slide.notes_slide.notes_text_frame.text = f"{name} | {timing}\n{notes}"
        return slide

    def panels(slide, items):
        for i,(heading,body) in enumerate(items):
            y = 1.53 + 1.65*i
            slide_text(slide,"Panel heading",.72,y,11.9,.44,heading,22,TEAL,True)
            slide_text(slide,"Evidence",.72,y+.45,11.9,1.06,body,21)

    slide = new(TITLE,1,"0:25","Introduce Topic 15 and the instructor-approved six-person roster.",True)
    slide_text(slide,"Subtitle",.7,1.76,11.9,1.12,SUBTITLE,26,WHITE)
    for i,member in enumerate(TEAM):
        x, y = .72 + (i//3)*6.15, 3.45 + (i%3)*.60
        slide_text(slide,"Team member",x,y,6.00,.52,member["name"],19,"A5DED6")
    panels(new("The exact-matching question",1,"1:15","Explain the question and the common occurrence policy. KMP reuses the longest matching prefix when it encounters a mismatch. Introduce the integration work as a proposed responsibility. Hand over to Hanin."),[
        ("Research question", QUESTION),
        ("Shared matching rules", "Report all literal matches, including overlaps and distinct IDs for duplicate patterns."),
        ("KMP and integration", "KMP reads left to right and reuses its prefix table. All matchers use one interface and a brute-force oracle.")])
    panels(new("Three ways to search",2,"0:45","KMP is linear in text length per pattern. BMH can take O(nm) comparisons in the worst case. Hash AC reads a dictionary in one pass after preparation, with expected constant-time transition lookups."),[
        ("KMP", "Follow prefix links after a mismatch. Search takes O(n) per pattern before reporting matches."),
        ("Boyer–Moore–Horspool", "Compare from the right and shift using the final aligned symbol. Worst case O(nm)."),
        ("Aho–Corasick", "Follow trie transitions and failure links. Expected O(n + matches) for sparse hash transitions.")])
    ratio = BYTE["Arabic","single","BMH"]
    panels(new("Why byte BMH can skip work",2,"0:55","Case 59, John Arabic, absent 12-code-point pattern encoded in 21 bytes. Mean shift 6.41 bytes over 4,754 windows; the two-byte shift occurs most often. Counts match replay. A direct lookup may help versus hashing. Cache or branch effects were not profiled. The StringZilla comparison was a separate same-flags run on the evaluation suite. Hand over to Eman."),[
        ("John, absent pattern", "BMH visited 4,754 windows and advanced 6.41 bytes on average in a deterministic replay."),
        ("Measured scan", "Byte BMH took 27.5 µs with 5,386 comparisons. Byte KMP took 84.6 µs with 33,772."),
        ("Modern byte baseline", f"StringZilla AVX2 led custom BMH by {float(ratio['paired_ratio']):.2f}× on paired Arabic single-pattern cases (adjusted p = {float(ratio['p_holm']):.4f}).")])
    panels(new("Two representations, one match set",3,"0:55","U+0633 maps to D8 B3. The fatha U+064E maps to D9 8E. Each is one Unicode scalar. Match offsets are checked in common byte coordinates."),[
        ("UTF-8 bytes", "The Arabic letter seen (U+0633) spans two byte positions, D8 B3."),
        ("Unicode code points", "U+0633 occupies one matching position. U+064E is a distinct combining mark."),
        ("Exact occurrence policy", "Preserve diacritics and spelling. Map code-point starts back to UTF-8 byte offsets for comparison.")])
    panels(new("Public texts and paired workloads",3,"0:45","Explain the matched book and code-point-length design. The genre and edition limit generalization. Genesis prefixes were nested and kept out of inference. Hand over to Hager."),[
        ("12 corresponding books", "Public-domain eBible Arabic Van Dyck and English King James, 16,384 code points per evaluation prefix."),
        ("Single and 16-pattern work", "Four- and twelve-code-point literals, present and absent. Use identical queries for every algorithm."),
        ("Scaling separate from significance", "Five nested Genesis sizes for scaling. Distinct evaluation books provide paired blocks.")])
    panels(new("Correctness before timing",4,"0:45","Show full position auditing and seeded tests. Explain why separately measuring decoding changes what the chart can establish."),[
        ("Oracle and random checks", "Compare against brute force, including overlaps, duplicates, malformed UTF-8 and 1,000 seeded trials."),
        ("Fair timings", "Compiled C++17 at -O3. Three warm-ups, nine measurements, shuffled order and identical match counts."),
        ("Separate phases", "Collect search, setup and UTF-8 decoding times independently. File I/O stays outside the timers.")])
    slide = new("Single-pattern winner changes with encoding",4,"0:55","Case 1, Exodus Arabic, four code points or eight bytes, seven matches. KMP took 18.8 µs on points and 129.6 µs on bytes. It made 16,577 versus 41,204 comparisons. The point prefix table is all zeros and text decoding cost 96.6 µs separately. Hand over to Mohamed.")
    chart(slide,"single")
    slide = new("Hash AC leads on 16 code-point patterns",5,"0:50","Case 45, Arabic Matthew, 28 matches. Hash AC scanned once and took 314.3 µs. Repeated code-point BMH took 773.3 µs. Distinguish the single-case medians from the 2.53× paired effect across books. Equality comparisons and transition lookups have different costs.")
    chart(slide,"multi")
    slide = new("Scaling and transition-map ablation",5,"0:50","Left is Genesis code-point scaling. Right uses 12 Arabic byte dictionaries. Only the map container changed. The two variants used identical transition probes. Hashing, branches and allocation are possible contributors. Hand over to Zeina.")
    slide.shapes.add_picture(str(ROOT/"results/figures/04_scaling.png"), Inches(.64), Inches(1.45), height=Inches(5.15))
    slide_text(slide,"Panel heading",7.88,1.78,4.75,.65,"Arabic bytes, 16 patterns",22,TEAL,True)
    ratio = STATS["AC_tree/AC_hash","Arabic/multi/bytes"]
    slide_text(slide,"Evidence",7.88,2.53,4.75,2.5,
               f"Tree / hash time: {float(ratio['ratio']):.2f}×\nHolm-adjusted p = {float(ratio['p_holm']):.4f}\nSame transition-probe counts.",21)
    panels(new("What the three cases support",6,"1:10","These are interpretations for team review. Explain the 12 paired book medians, versus nine repeated timings, and Holm adjustment for 56 contrasts. Do not infer cache effects from event counts. The wider library results have their own eight-test family."),[
        ("BMH skipped byte positions", "John had zero hits. The observed skips and comparisons support lower search work on its byte path."),
        ("KMP processed fewer symbols", "Exodus point KMP made 16,577 comparisons versus 41,204 on bytes. Separate text decode was 96.6 µs."),
        ("AC shared the dictionary scan", "Arabic point BMH / hash AC was 2.53× across 12 books. Holm-adjusted p = 0.0273.")])
    panels(new("Conclusion and questions",6,"0:30","Conclude, then invite five minutes of Q&A. Core references: Knuth et al. 1977, Horspool 1980, Aho and Corasick 1975, Lecroq 1995, StringZilla v4.6.2. See the paper bibliography for links."),[
        ("Representation and workload changed the winners", "Among the three primary algorithms, BMH led on bytes. KMP led single-pattern and AC led dictionary queries on points."),
        ("Scope", "One genre and one machine. StringZilla covers byte literals. Interpretation and actual contributions await team review."),
        ("Reproduce the experiment", "Run python run_all.py for the main study. The README also documents the separate AVX2 comparison.")])
    deck.save(DEST/"Presentation.pptx")

if __name__ == "__main__":
    refresh_roster_sources()
    proposal()
    progress()
    presentation()
