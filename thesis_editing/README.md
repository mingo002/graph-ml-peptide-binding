# Thesis document setup

`Zianni_thesis.docx` is the skeleton, formatted to *General Principles and Guidelines for Thesis Editing*.
Measured in Word, not estimated.

## The page is built around the two hard rules

The guidelines demand **32-35 lines per page** and **65-70 characters per line**, which together fix the font
size, the line spacing and the margins. Only a narrow range of settings satisfies both on A4.

| Setting | Value | Why |
|---|---|---|
| Font | Times New Roman | One of the three allowed (times, courier, helvetica) |
| Body size | 14 pt | Smaller fonts need margins above 4 cm to stay under 70 characters |
| Line spacing | Multiple 1.3 | 1.5 at this size gives only 29 lines, below the minimum |
| Side margins | 3.75 cm | Sets the line length |
| Top and bottom | 2.5 cm | Sets the line count |
| Paper | A4 portrait | |

**Measured in Word on a full page of body text: 68.1 characters per line, 33 lines per page.** Both sit in the
middle of the permitted ranges, so normal variation in wording will not push you outside them.

**Do not change the font, the size, the spacing or the margins.** Any one of them breaks both counts. If you
need more room, cut words.

One judgement call to confirm with the Commissione Didattica: the rule is written for typewritten pages, and
nobody states how it should be counted in Word. This setup satisfies it on a literal reading. If they tell you
12 pt with 2.5 cm margins is what they expect in practice, say so and I will reset the geometry in a minute.

## What is already in the file

- **Title page** with your name, supervisor and co-supervisor. **No University logo**, which the guidelines
  forbid. Confirm the session and the final title.
- **Front matter in roman numerals**: Abstract, Table of Contents, List of Figures, List of Tables,
  List of Abbreviations. The title page itself is unnumbered.
- **Body in arabic numerals**, restarting at 1, beginning on a right-hand page for double-sided printing.
- **The structure the guidelines require**, mapped onto a scientific thesis:

| Guidelines ask for | In the file |
|---|---|
| Introduction (object, tasks, hypothesis, actuality, methodology, sources, structure, new approach) | Chapter 1, one subsection per required element |
| Content (analysis) | Chapters 2-6: Background, Materials and Data, Methods, Results, Discussion |
| Conclusions | Chapter 7 |
| List of Sources / Bibliography | List of Sources |
| Annexes | Annexes |

- **Automatic numbering**: chapters and subsections number themselves. Insert or move one and the rest follow.
- **A worked figure caption and results table** in chapter 5, so the two lists are not empty and you have a
  model to copy.
- **Grey italic prompts** beginning with `»`. They say what belongs in each section. Delete them as you write;
  to find any you missed, search for `»`.

## Styles to use

Apply styles from the gallery rather than formatting by hand. That is what keeps the counts and the
contents page correct.

| Style | Use for |
|---|---|
| Body Text | Normal paragraphs. Indents the first line; do not add blank lines between paragraphs |
| Body Text First | First paragraph after a heading, where the indent looks wrong |
| heading 1 / 2 / 3 | Numbered chapters and sections |
| Heading 1 Unnumbered | Abstract, List of Sources, Annexes |
| caption | Figure and table captions, below the object |
| Table Text | Text inside tables, 12 pt |
| Code Listing | Code, in Courier New, also an allowed font |
| Bibliography Entry | References, with a hanging indent |
| Guidance Note | The grey prompts. Nothing of yours should use it |

## Things to know before you write

**Update the fields before you submit or print.** The contents page, the two lists and the caption numbers are
fields and do not refresh by themselves. Press `Ctrl+A`, then `F9`, and choose "update entire table" when asked.
Do this last, after the text has stopped moving.

**Insert captions through References → Insert Caption**, choosing the Figure or Table label. Typing the number
by hand keeps it out of the lists and stops it renumbering.

**Figures and tables must be A4 or A3.** For a table too wide for the column, insert a section break, set that
page to landscape or A3, then break back. Do not shrink the font to make it fit.

**Double-sided printing** is required, with cardboard covers and book binding; spirals and rings are refused.
The margins are symmetrical, so the binding eats into a 3.75 cm inside margin and still leaves plenty. If your
print shop asks for mirrored margins, set Layout → Margins → Mirrored and keep the same numbers.

**Chapters start on a new page.** For a bound book you may also want each to start on a right-hand page: replace
the page break before a chapter with Layout → Breaks → Odd Page. Easier to do once at the end.

## Zotero

Set this up in week 1, not in week 9.

1. Install Zotero and the Word plugin, which appears as a Zotero tab in Word.
2. Agree the citation style with your supervisor. For this field Nature or Vancouver is usual; Zotero has both.
3. Collect what you already cite: the two *Communications Chemistry* papers from your notes, PepMLM, the VHSE8
   source, MHC-PPM for the motif method, Öğüt 2024 from your proposal slides, XGBoost, ESM2, and the molybdenum
   rubredoxin paper on slide 2.
4. Put the bibliography under **List of Sources** with Zotero's Insert Bibliography, replacing the two example
   entries there.

## A warning the guidelines make explicitly

Submitting someone else's work as your own is a criminal offence under Italian Act no. 475/1925, punishable by
imprisonment. Cite everything you did not write yourself, including text you adapted rather than copied, and
any text produced with an AI assistant. Ask your supervisor how he wants AI assistance disclosed.

## Rebuilding this file, and why you normally should not

`build_skeleton.py` **writes the whole document from nothing**: page setup, styles, headings, prompts, every
word. It never reads the file it writes. Run it over a thesis you have started and the thesis is gone, replaced
by the empty skeleton. It is not a reformatter.

It therefore refuses to overwrite a file that already exists:

```
python build_skeleton.py thesis/Zianni_thesis.docx
Refusing to overwrite: ...
```

`--force` bypasses that check. There is no reason to use it once you have written anything.

**To change the formatting of a document you are already writing, change it in Word, not here.** Everything is
driven by styles, so this is quick and safe:

- Font, size or spacing of the body: right-click **Body Text** in the Styles gallery → Modify. Every paragraph
  using the style updates at once.
- Margins or paper: Layout → Margins → Custom Margins, applied to the whole document.
- Either change alters the lines per page and characters per line, so re-measure before submitting:
  Review → Word Count gives lines and characters, and lines ÷ pages must stay in 32-35.

The script is worth keeping for one case only: starting a second document, such as the third report, with the
same compliant formatting. Give it a new output path.
