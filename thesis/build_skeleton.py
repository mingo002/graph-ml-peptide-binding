"""Build a Bologna-compliant thesis skeleton as raw OOXML. Stdlib only.

Geometry solved from Times New Roman metrics:
  14 pt, line spacing 1.3, side margins 3.75 cm, top/bottom 2.5 cm
  -> 67.7 characters per line (rule: 65-70), 33.5 lines per page (rule: 32-35)
"""
import os, sys, zipfile
from xml.sax.saxutils import escape

_args = [a for a in sys.argv[1:] if not a.startswith("--")]
_flags = {a for a in sys.argv[1:] if a.startswith("--")}
OUT = _args[0]
MODE = _args[1] if len(_args) > 1 else "skeleton"

CM = 566.9291
TW = lambda cm: str(int(round(cm * CM)))

BODY_PT, LINE_MULT = 14, 1.3
SIDE_CM, VERT_CM = 3.75, 2.5
LINE = str(int(round(LINE_MULT * 240)))
HP = lambda pt: str(int(round(pt * 2)))

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
R = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
HDR = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'


# ---------------------------------------------------------------- paragraphs
def p(text="", style=None, jc=None, runs=None, ind=None, spacing=None):
    pr = ""
    if style:
        pr += '<w:pStyle w:val="%s"/>' % style
    if ind:
        pr += ind
    if spacing:
        pr += spacing
    if jc:
        pr += '<w:jc w:val="%s"/>' % jc
    pr = "<w:pPr>%s</w:pPr>" % pr if pr else ""
    if runs is None:
        runs = ('<w:r><w:t xml:space="preserve">%s</w:t></w:r>' % escape(text)) if text else ""
    return "<w:p>%s%s</w:p>" % (pr, runs)


def run(text, b=False, i=False, sz=None, color=None, font=None):
    rpr = ""
    if font:
        rpr += '<w:rFonts w:ascii="%s" w:hAnsi="%s" w:cs="%s"/>' % (font, font, font)
    if b:
        rpr += "<w:b/>"
    if i:
        rpr += "<w:i/>"
    if sz:
        rpr += '<w:sz w:val="%s"/><w:szCs w:val="%s"/>' % (HP(sz), HP(sz))
    if color:
        rpr += '<w:color w:val="%s"/>' % color
    rpr = "<w:rPr>%s</w:rPr>" % rpr if rpr else ""
    return '<w:r>%s<w:t xml:space="preserve">%s</w:t></w:r>' % (rpr, escape(text))


def guide(text):
    """Grey italic instruction line, marked for easy deletion."""
    return p(style="Guidance", runs=run("» " + text))


def h(level, text, numbered=True):
    style = "Heading%d" % level if numbered else "Heading1NoNum"
    return p(text, style=style)


def pagebreak():
    return '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'


def field(instr, placeholder):
    return ('<w:r><w:fldChar w:fldCharType="begin" w:dirty="true"/></w:r>'
            '<w:r><w:instrText xml:space="preserve">%s</w:instrText></w:r>'
            '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
            '<w:r><w:t xml:space="preserve">%s</w:t></w:r>'
            '<w:r><w:fldChar w:fldCharType="end"/></w:r>' % (escape(instr), escape(placeholder)))


def toc(instr):
    return p(runs=field(instr, "Right-click here and choose Update Field."), style="Body")


def caption(label, text):
    runs = (run("%s " % label)
            + '<w:fldSimple w:instr=" SEQ %s \\* ARABIC "><w:r><w:t>1</w:t></w:r></w:fldSimple>'
            % label + run(": " + text))
    return p(style="Caption", runs=runs)


def sect(last, numfmt, start, footer=True, odd=False):
    s = ""
    if footer:
        s += '<w:footerReference w:type="default" r:id="rId5"/>'
    if odd:
        s += '<w:type w:val="oddPage"/>'
    s += '<w:pgSz w:w="11906" w:h="16838"/>'
    s += ('<w:pgMar w:top="%s" w:right="%s" w:bottom="%s" w:left="%s" '
          'w:header="%s" w:footer="%s" w:gutter="0"/>'
          % (TW(VERT_CM), TW(SIDE_CM), TW(VERT_CM), TW(SIDE_CM), TW(1.5), TW(1.5)))
    s += '<w:pgNumType w:fmt="%s" w:start="%d"/>' % (numfmt, start)
    s += '<w:cols w:space="708"/><w:docGrid w:linePitch="360"/>'
    if last:
        return "<w:sectPr>%s</w:sectPr>" % s
    return "<w:p><w:pPr><w:sectPr>%s</w:sectPr></w:pPr></w:p>" % s


# ---------------------------------------------------------------- styles
def style(sid, name, based, kind, ppr, rpr, extra=""):
    return ('<w:style w:type="%s" w:styleId="%s"%s><w:name w:val="%s"/>'
            '%s<w:qFormat/><w:pPr>%s</w:pPr><w:rPr>%s</w:rPr></w:style>'
            % (kind, sid, extra, name,
               '<w:basedOn w:val="%s"/>' % based if based else "", ppr, rpr))


TNR = '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>'
SP_BODY = '<w:spacing w:before="0" w:after="0" w:line="%s" w:lineRule="auto"/>' % LINE
SP_SINGLE = '<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/>'


def styles_xml():
    s = [HDR, '<w:styles %s %s>' % (W, R)]
    s.append('<w:docDefaults><w:rPrDefault><w:rPr>%s<w:sz w:val="%s"/><w:szCs w:val="%s"/>'
             '<w:lang w:val="en-GB"/></w:rPr></w:rPrDefault>'
             '<w:pPrDefault><w:pPr>%s</w:pPr></w:pPrDefault></w:docDefaults>'
             % (TNR, HP(BODY_PT), HP(BODY_PT), SP_BODY))

    s.append(style("Normal", "Normal", None, "paragraph",
                   SP_BODY + '<w:jc w:val="both"/>', TNR + '<w:sz w:val="%s"/>' % HP(BODY_PT)))
    # Body text with first-line indent (paragraph separation without blank lines)
    s.append(style("Body", "Body Text", "Normal", "paragraph",
                   SP_BODY + '<w:ind w:firstLine="%s"/><w:jc w:val="both"/>' % TW(0.75), ""))
    s.append(style("BodyFirst", "Body Text First", "Normal", "paragraph",
                   SP_BODY + '<w:ind w:firstLine="0"/><w:jc w:val="both"/>', ""))

    for lvl, size, bold, ital, before, after in (
            (1, 18, True, False, 0, 360), (2, 15, True, False, 320, 160),
            (3, 14, True, True, 260, 130)):
        ppr = ('<w:keepNext/><w:keepLines/>'
               + ('<w:pageBreakBefore/>' if lvl == 1 else "")
               + '<w:numPr><w:ilvl w:val="%d"/><w:numId w:val="1"/></w:numPr>' % (lvl - 1)
               + '<w:spacing w:before="%d" w:after="%d" w:line="240" w:lineRule="auto"/>' % (before, after)
               + '<w:outlineLvl w:val="%d"/><w:ind w:left="0" w:firstLine="0"/>'
               '<w:jc w:val="left"/>' % (lvl - 1))
        rpr = TNR + '<w:sz w:val="%s"/><w:szCs w:val="%s"/>' % (HP(size), HP(size))
        if bold:
            rpr += "<w:b/>"
        if ital:
            rpr += "<w:i/>"
        s.append(style("Heading%d" % lvl, "heading %d" % lvl, "Normal", "paragraph", ppr, rpr))

    # Unnumbered chapter heading, still collected by the table of contents
    s.append(style("Heading1NoNum", "Heading 1 Unnumbered", "Normal", "paragraph",
                   '<w:keepNext/><w:keepLines/><w:pageBreakBefore/>'
                   '<w:spacing w:before="0" w:after="360" w:line="240" w:lineRule="auto"/>'
                   '<w:outlineLvl w:val="0"/><w:jc w:val="left"/>',
                   TNR + '<w:b/><w:sz w:val="%s"/><w:szCs w:val="%s"/>' % (HP(18), HP(18))))

    s.append(style("TitleMain", "Thesis Title", "Normal", "paragraph",
                   '<w:spacing w:before="240" w:after="240" w:line="240" w:lineRule="auto"/>'
                   '<w:jc w:val="center"/>',
                   TNR + '<w:b/><w:sz w:val="%s"/><w:szCs w:val="%s"/>' % (HP(20), HP(20))))
    s.append(style("TitleBlock", "Title Page Text", "Normal", "paragraph",
                   '<w:spacing w:before="60" w:after="60" w:line="240" w:lineRule="auto"/>'
                   '<w:jc w:val="center"/>', TNR))

    s.append(style("Caption", "caption", "Normal", "paragraph",
                   '<w:keepLines/><w:spacing w:before="120" w:after="240" w:line="240" '
                   'w:lineRule="auto"/><w:jc w:val="left"/>',
                   TNR + '<w:sz w:val="%s"/><w:szCs w:val="%s"/>' % (HP(12), HP(12))))
    s.append(style("TableText", "Table Text", "Normal", "paragraph",
                   SP_SINGLE + '<w:jc w:val="left"/>',
                   TNR + '<w:sz w:val="%s"/><w:szCs w:val="%s"/>' % (HP(12), HP(12))))
    s.append(style("Code", "Code Listing", "Normal", "paragraph",
                   SP_SINGLE + '<w:jc w:val="left"/><w:ind w:left="%s"/>' % TW(0.5),
                   '<w:rFonts w:ascii="Courier New" w:hAnsi="Courier New" w:cs="Courier New"/>'
                   '<w:sz w:val="%s"/><w:szCs w:val="%s"/>' % (HP(11), HP(11))))
    s.append(style("Reference", "Bibliography Entry", "Normal", "paragraph",
                   SP_BODY + '<w:ind w:left="%s" w:hanging="%s"/><w:jc w:val="left"/>'
                   % (TW(0.75), TW(0.75)), ""))
    s.append(style("Guidance", "Guidance Note", "Normal", "paragraph",
                   SP_BODY + '<w:ind w:firstLine="0"/><w:jc w:val="left"/>',
                   TNR + '<w:i/><w:color w:val="808080"/>'))
    s.append(style("Footer", "footer", "Normal", "paragraph",
                   SP_SINGLE + '<w:jc w:val="center"/>',
                   TNR + '<w:sz w:val="%s"/>' % HP(12)))
    s.append("</w:styles>")
    return "".join(s)


def numbering_xml():
    lvls = ""
    for i, fmt in enumerate(("%1.", "%1.%2", "%1.%2.%3")):
        lvls += ('<w:lvl w:ilvl="%d"><w:start w:val="1"/><w:numFmt w:val="decimal"/>'
                 '<w:pStyle w:val="Heading%d"/><w:lvlText w:val="%s"/>'
                 '<w:lvlJc w:val="left"/><w:pPr><w:ind w:left="0" w:firstLine="0"/></w:pPr>'
                 '<w:rPr><w:b/></w:rPr></w:lvl>' % (i, i + 1, fmt))
    return (HDR + '<w:numbering %s><w:abstractNum w:abstractNumId="0">'
            '<w:multiLevelType w:val="multilevel"/>%s</w:abstractNum>'
            '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>' % (W, lvls))


def footer_xml():
    return (HDR + '<w:ftr %s %s>%s</w:ftr>'
            % (W, R, p(style="Footer",
                       runs='<w:fldSimple w:instr=" PAGE "><w:r><w:t>1</w:t></w:r></w:fldSimple>')))


def settings_xml():
    return (HDR + '<w:settings %s><w:zoom w:percent="100"/>'
            '<w:defaultTabStop w:val="709"/><w:updateFields w:val="true"/>'
            '<w:compat><w:compatSetting w:name="compatibilityMode" '
            'w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat>'
            '</w:settings>' % W)


# ---------------------------------------------------------------- table helper
def table(rows, widths, header=True):
    total = sum(widths)
    grid = "".join('<w:gridCol w:w="%d"/>' % w for w in widths)
    out = ['<w:tbl><w:tblPr><w:tblStyle w:val="TableGrid"/>'
           '<w:tblW w:w="%d" w:type="dxa"/>'
           '<w:tblBorders>'
           '<w:top w:val="single" w:sz="8" w:color="000000"/>'
           '<w:bottom w:val="single" w:sz="8" w:color="000000"/>'
           '<w:insideH w:val="single" w:sz="4" w:color="000000"/>'
           '</w:tblBorders><w:tblLayout w:type="fixed"/></w:tblPr>'
           '<w:tblGrid>%s</w:tblGrid>' % (total, grid)]
    for ri, row in enumerate(rows):
        trpr = '<w:trPr><w:tblHeader/></w:trPr>' if (header and ri == 0) else ""
        cells = ""
        for ci, cell in enumerate(row):
            cells += ('<w:tc><w:tcPr><w:tcW w:w="%d" w:type="dxa"/>'
                      '<w:vAlign w:val="center"/></w:tcPr>%s</w:tc>'
                      % (widths[ci],
                         p(style="TableText",
                           runs=run(cell, b=(header and ri == 0)))))
        out.append("<w:tr>%s%s</w:tr>" % (trpr, cells))
    out.append("</w:tbl>")
    return "".join(out)


# ---------------------------------------------------------------- document
def skeleton_body():
    b = []

    # ---- Title page (no University logo: forbidden by the guidelines)
    b.append(p(style="TitleBlock", runs=run("ALMA MATER STUDIORUM – UNIVERSITÀ DI BOLOGNA", b=True)))
    b.append(p(style="TitleBlock", runs=run("Laurea Magistrale in Bioinformatics")))
    b.append(p(style="TitleBlock", runs=run("International Bologna Master in Bioinformatics")))
    for _ in range(4):
        b.append(p(style="TitleBlock"))
    b.append(p(style="TitleMain",
               runs=run("Graph-Based Deep Learning for Predicting and Interpreting "
                        "Peptide–Molybdenum Binding from Experimental Elution Data", b=True)))
    b.append(p(style="TitleBlock", runs=run("[confirm the final title with your supervisor]", i=True, color="808080")))
    for _ in range(4):
        b.append(p(style="TitleBlock"))
    b.append(table([["Supervisor", "Candidate"],
                    ["Prof. Osman Ugur Sezerman", "Domenico Zianni"],
                    ["", ""],
                    ["Co-supervisor", ""],
                    ["Dr. Muhammet Baldan", ""]],
                   [3200, 3200], header=False))
    for _ in range(3):
        b.append(p(style="TitleBlock"))
    b.append(p(style="TitleBlock", runs=run("Session […]")))
    b.append(p(style="TitleBlock", runs=run("Academic Year 2026/2027")))
    b.append(sect(False, "decimal", 1, footer=False))

    # ---- Front matter, roman numerals
    b.append(h(1, "Abstract", numbered=False))
    b.append(guide("250–350 words: context, question, data, method, main quantitative "
                   "result, conclusion. Write this last."))
    b.append(p(style="Body"))

    b.append(h(1, "Table of Contents", numbered=False))
    b.append(toc(' TOC \\o "1-3" \\h \\z \\u '))

    b.append(h(1, "List of Figures", numbered=False))
    b.append(toc(' TOC \\h \\z \\c "Figure" '))

    b.append(h(1, "List of Tables", numbered=False))
    b.append(toc(' TOC \\h \\z \\c "Table" '))

    b.append(h(1, "List of Abbreviations", numbered=False))
    b.append(table([["Abbreviation", "Meaning"],
                    ["COAM", "Centre of abundance mass"],
                    ["OOF", "Out of fold"],
                    ["VHSE8", "Vectors of hydrophobic, steric and electronic properties"],
                    ["XGB", "Extreme gradient boosting"]],
                   [2200, 4300]))
    b.append(sect(False, "lowerRoman", 1))

    # ---- Body, arabic numerals, chapters start on a right-hand page
    chapters = [
        ("Introduction", [
            ("Object of the thesis", "One paragraph: what is being predicted, from what data."),
            ("Relevance", "Why peptide–molybdenum binding matters: catalysis, biotechnology, "
                          "prosthetics. Why wet-lab screening alone does not scale."),
            ("Aims and tasks", "List the aims as a numbered set, then the concrete tasks that "
                               "deliver each one."),
            ("Hypothesis", "State it so it can fail. For example: sequence-derived descriptors "
                           "carry enough signal to rank peptides by retained fraction across "
                           "sequences distant from the training set."),
            ("Research methodology", "Name the approach in two or three sentences: supervised "
                                     "regression on elution fractions, distance-aware validation, "
                                     "motif analysis for interpretation."),
            ("Sources", "The experimental dataset from the hosting laboratory, plus the published "
                        "literature you build on."),
            ("Novelty", "What is new here: the sequential hazard formulation of the wash process, "
                        "temporal motif features, honest Hamming-separated validation."),
            ("Structure of the thesis", "One sentence per chapter."),
        ]),
        ("Background", [
            ("Peptide–metal interactions and molybdenum", ""),
            ("Phage display and elution-based binding assays", ""),
            ("Sequence representations for peptides", "VHSE8, physicochemical descriptors, "
                                                      "protein language model embeddings."),
            ("Machine learning for peptide binding prediction", ""),
            ("Sequence motif discovery", "Include the MHC-PPM style temporal motif idea you adapted."),
        ]),
        ("Materials and Data", [
            ("The phage display experiment and the wash protocol", ""),
            ("Target variables: wash fractions, retained fraction and COAM", ""),
            ("Count filtering and dataset variants", "The cf1 … cf20_cf200 table, and why the "
                                                     "filter was chosen."),
            ("Training and test split", "Hamming separation, and how the original split was made."),
            ("Read depth and label confidence", "The read-count argument: labels from few reads "
                                                "are noisier."),
        ]),
        ("Methods", [
            ("Feature construction", "VHSE8 positional encoding, physicochemical descriptors, "
                                     "metal-coordination and spacing features, temporal motifs, "
                                     "language model embeddings."),
            ("Sequential formulation of the wash process", "Define R1, R2, h1, h2, h3 and the "
                                                           "reconstruction. Use the equation style."),
            ("Sample weighting", "The sqrt(total) weighting and why read count enters as "
                                 "confidence, not as a feature."),
            ("Models", "Gradient boosting, random forest, convolutional network, graph network "
                       "if kept."),
            ("Distance-aware cross-validation", "Sequence clustering by Hamming radius, grouped "
                                                "folds, and what each fold is allowed to see."),
            ("Feature selection", ""),
            ("Evaluation metrics", "R², RMSE, MAE, Pearson, Spearman; and for classification "
                                   "ROC-AUC, PR-AUC, MCC."),
            ("Implementation and reproducibility", "Software versions, random seeds, repository link."),
        ]),
        ("Results", [
            ("Dataset characteristics", ""),
            ("Predictability across wash stages", "Where wash2 and wash3 fail, and what that means."),
            ("Feature set ablation", ""),
            ("Model comparison", ""),
            ("Effect of read depth on predictability", "The count-quartile table."),
            ("Feature importance and motif enrichment", ""),
            ("Binder classification", "Keep only if the reruns support it."),
            ("Generalisation to distant sequences", ""),
        ]),
        ("Discussion", [
            ("Principal findings", ""),
            ("Why late wash stages are not predictable", ""),
            ("Label noise against model capacity", ""),
            ("Biological interpretation of retention-associated motifs", "Aromatic and "
                                                                         "coordinating residues "
                                                                         "against acidic ones. Do "
                                                                         "not overstate: the "
                                                                         "individual correlations "
                                                                         "are modest."),
            ("Comparison with previous work", ""),
            ("Limitations", "Be explicit. Examiners reward this."),
            ("Future work", "Mutation-aware features, solvent and stage descriptors, backbone "
                            "flexibility, the language model design idea."),
        ]),
        ("Conclusions", []),
    ]

    for ci, (title, subs) in enumerate(chapters):
        b.append(h(1, title))
        if ci == 0:
            b.append(p(style="BodyFirst", runs=run(
                "Delete every grey line marked » before you submit. "
                "They are prompts, not text.", i=True, color="808080")))
        for sub, note in subs:
            b.append(h(2, sub))
            if note:
                b.append(guide(note))
            b.append(p(style="Body"))
        if ci == 4:  # Results: show a figure and a table so the lists are not empty
            b.append(h(2, "Example of a figure and a table"))
            b.append(guide("Insert the image above its caption. Keep figures A4 or A3, as the "
                           "guidelines require."))
            b.append(caption("Figure", "Predicted against measured retained fraction."))
            b.append(table([["Model", "Features", "OOF R²", "Test R²"],
                            ["XGBoost", "VHSE + physchem + metal + motif", "0.273", "—"],
                            ["Random forest", "same", "0.217", "—"],
                            ["CNN", "same", "—", "—"]],
                           [1700, 2600, 1100, 1100]))
            b.append(caption("Table", "Wash4 performance under distance-aware validation."))
            b.append(guide("Captions go below the object. Figure and table numbers update "
                           "automatically: select all and press F9."))
            b.append(p(style="Body"))

    b.append(h(1, "List of Sources", numbered=False))
    b.append(guide("Zotero writes this section. Set the citation style once, then "
                   "Insert Bibliography here."))
    b.append(p(style="Reference", runs=run(
        "Dai, X., Wang, R. & Zhang, Y. Topological deep learning for enhancing peptide-protein "
        "complex prediction. Communications Chemistry 8, 347 (2025).")))
    b.append(p(style="Reference", runs=run(
        "Spallacci, C., Chino, M., Rosato, A. et al. A bioinformatics approach to design minimal "
        "biomimetic metal-binding peptides. Communications Chemistry 8, 296 (2025).")))

    b.append(h(1, "Annexes", numbered=False))
    b.append(guide("Annex A: full performance tables. Annex B: feature definitions. "
                   "Annex C: code availability."))
    b.append(p(style="Code", runs=run("python src/train.py --filter cf20_cf50 --cv hamming")))
    b.append(guide("Code listings use Courier New, one of the three fonts the guidelines allow."))

    b.append(sect(True, "decimal", 1, odd=True))
    return "".join(b)


def measure_body():
    """One long paragraph, for measuring characters per line and lines per page."""
    sentence = (
        "The primary dataset was generated from a phage display experiment in which molybdenum "
        "was used as the binding surface, and peptide binding was evaluated through sequential "
        "chemical washes that each removed a fraction of the peptides from the surface. "
        "All peptides are twelve amino acids long, and the measured wash fractions represent "
        "the percentage of peptide eluted at each stage, while the final value represents the "
        "fraction still retained after the first three washes. "
    )
    return p(style="BodyFirst", runs=run(sentence * 24)) + sect(True, "decimal", 1, footer=False)


doc = (HDR + '<w:document %s %s><w:body>%s</w:body></w:document>'
       % (W, R, skeleton_body() if MODE == "skeleton" else measure_body()))

rels = (HDR + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/settings" Target="settings.xml"/>'
        '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/numbering" Target="numbering.xml"/>'
        '<Relationship Id="rId5" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>'
        '</Relationships>')

ct = (HDR + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
      '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
      '<Default Extension="xml" ContentType="application/xml"/>'
      '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
      '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
      '<Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/>'
      '<Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>'
      '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>'
      '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
      '</Types>')

root_rels = (HDR + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
             '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
             '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
             '</Relationships>')

core = (HDR + '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/">'
        '<dc:title>Graph-Based Deep Learning for Predicting and Interpreting '
        'Peptide-Molybdenum Binding from Experimental Elution Data</dc:title>'
        '<dc:creator>Domenico Zianni</dc:creator></cp:coreProperties>')

if os.path.exists(OUT) and "--force" not in _flags:
    sys.exit(
        "Refusing to overwrite:\n  %s\n\n"
        "This script builds the whole document from nothing. It does not read the file\n"
        "it writes, so running it over a thesis you have started would discard every\n"
        "word in it.\n\n"
        "To change formatting in a document you are already writing, edit the styles in\n"
        "Word instead. Use --force only to rebuild an empty skeleton, or pass a\n"
        "different output path." % os.path.abspath(OUT))

os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("[Content_Types].xml", ct)
    z.writestr("_rels/.rels", root_rels)
    z.writestr("word/document.xml", doc)
    z.writestr("word/styles.xml", styles_xml())
    z.writestr("word/settings.xml", settings_xml())
    z.writestr("word/numbering.xml", numbering_xml())
    z.writestr("word/footer1.xml", footer_xml())
    z.writestr("word/_rels/document.xml.rels", rels)
    z.writestr("docProps/core.xml", core)

print("wrote", OUT, os.path.getsize(OUT), "bytes")
