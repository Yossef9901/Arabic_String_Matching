"""Generate manuscript tables from analysis data frames."""
def write_paper_tables(path, overview, stats):
    lines = [
        r"\begin{table}[htbp]\centering",
        r"\caption{Median search times in microseconds across evaluation instances. Bold marks the lowest of the five entries in each row. Stars mark primary algorithms that differ from the fastest primary algorithm in that row at Holm-adjusted \(p<0.05\).}",
        r"\label{tab:main}\begin{tabular}{lllrrrrr}\toprule",
        r"Language & Unit & Queries & Naive & KMP & BMH & std BMH & AC hash\\\midrule",
    ]
    main = ("KMP", "BMH", "AC_hash")
    algs = ("Naive", "KMP", "BMH", "StdBMH", "AC_hash")
    for language in ("Arabic", "English"):
        for work in ("single", "multi"):
            for encoding in ("bytes", "points"):
                part = overview[(overview.language == language) & (overview.work == work) &
                                (overview.encoding == encoding)].set_index("algorithm")
                best = min(algs, key=lambda a: part.loc[a, "search_ns"])
                fastest = min(main, key=lambda a: part.loc[a, "search_ns"])
                cells = [language, encoding, "1" if work == "single" else "16"]
                for a in algs:
                    value = f"{part.loc[a, 'search_ns'] / 1000:.1f}"
                    if a == best:
                        value = r"\textbf{" + value + "}"
                    if a in main and a != fastest:
                        pair = {f"{a}/{fastest}", f"{fastest}/{a}"}
                        match = stats[stats.comparison.isin(pair) &
                                      (stats.stratum == f"{language}/{work}/{encoding}")].iloc[0]
                        if match.p_holm < .05:
                            value += r"\(^{*}\)"
                    cells.append(value)
                lines.append(" & ".join(cells) + r"\\")
    lines.extend([r"\bottomrule\end{tabular}\end{table}", "",
                  r"\begin{table}[htbp]\centering",
                  r"\caption{Selected paired contrasts across twelve books. Ratios below one favour the numerator. The full 56-test family is included in the reproducibility package.}",
                  r"\label{tab:tests}\begin{tabular}{llrrr}\toprule",
                  r"Comparison & Arabic workload & Ratio & Raw \(p\) & Holm \(p\)\\\midrule"])
    for comparison, work, encoding in [
        ("KMP/BMH","single","bytes"),("KMP/BMH","single","points"),
        ("BMH/AC_hash","multi","bytes"),("BMH/AC_hash","multi","points"),
        ("AC_tree/AC_hash","multi","bytes"),("AC_tree/AC_hash","single","points"),
    ]:
        tag = f"Arabic/{work}/{encoding}"
        row = stats[(stats.comparison == comparison) & (stats.stratum == tag)].iloc[0]
        label = comparison.replace("_", " ")
        mark = r"\(^{*}\)" if row.p_holm < .05 else ""
        lines.append(f"{label} & {work}, {encoding} & {row.ratio:.2f} & {row.p:.5f} & {row.p_holm:.4f}{mark}" + r"\\")
    lines.append(r"\bottomrule\end{tabular}\end{table}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

