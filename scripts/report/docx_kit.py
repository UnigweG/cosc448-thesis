"""Word building blocks in the formatting of the D1 revision (APA-like: Times New Roman 12 pt,
double spacing, first-line indent, table rules, "Note." lines, running head).

The base document supplies the page set-up, running head and bullet numbering; its body is
emptied and rebuilt, so every paragraph here is written with the same direct formatting the
base document uses.

Inline markup in text: **bold**, *italic*, `code` (Courier New). Everything else is literal.
"""
import copy
import re
from xml.sax.saxutils import escape

import docx
from docx.oxml import parse_xml
from docx.shared import Inches

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
FONT = '<w:rFonts w:ascii="Times New Roman" w:cs="Times New Roman" w:eastAsia="Times New Roman" w:hAnsi="Times New Roman"/>'
MONO = '<w:rFonts w:ascii="Courier New" w:cs="Courier New" w:eastAsia="Courier New" w:hAnsi="Courier New"/>'
TOKEN = re.compile(r"(\*\*.+?\*\*|\*.+?\*|`.+?`)")


def run_xml(text, size=24, bold=False, italic=False, mono=False, sup=False):
    pr = (MONO if mono else FONT)
    if bold:
        pr += "<w:b/><w:bCs/>"
    if italic:
        pr += "<w:i/><w:iCs/>"
    if sup:
        pr += '<w:vertAlign w:val="superscript"/>'
    pr += f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>'
    return f'<w:r><w:rPr>{pr}</w:rPr><w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def runs(text, size=24, bold=False, italic=False):
    """Inline markup -> runs."""
    out = []
    for part in TOKEN.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            out.append(run_xml(part[2:-2], size, True, italic))
        elif part.startswith("`") and part.endswith("`") and len(part) > 2:
            out.append(run_xml(part[1:-1], size - 2, bold, italic, mono=True))
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            out.append(run_xml(part[1:-1], size, bold, True))
        else:
            out.append(run_xml(part, size, bold, italic))
    return "".join(out)


def para(inner, ppr=""):
    return parse_xml(f"<w:p {W}><w:pPr>{ppr}</w:pPr>{inner}</w:p>")


class Report:
    def __init__(self, base_path):
        self.doc = docx.Document(base_path)
        body = self.doc.element.body
        self.sect = body.xpath("./w:sectPr")[0]
        for el in list(body):
            if el is not self.sect:
                body.remove(el)
        self.n_fig = 0
        self.n_tab = 0

    # -- low level
    def add(self, el):
        self.sect.addprevious(el)
        return el

    # -- text blocks
    def title_page(self, authors, advisor, course, date, title):
        for t in (authors, advisor, course, date):
            self.add(para(runs(t), '<w:spacing w:after="0" w:before="0" w:line="480" w:lineRule="auto"/>'))
        self.add(para(runs(title), '<w:spacing w:line="480" w:lineRule="auto"/><w:jc w:val="center"/>'))

    def h1(self, text, new_page=False):
        brk = "<w:pageBreakBefore/>" if new_page else ""
        self.add(para(runs(text, bold=True), f'<w:keepNext/>{brk}<w:spacing w:before="0" w:line="480" w:lineRule="auto"/>'))

    def h2(self, text):
        self.add(para(runs(text, bold=True, italic=True),
                      '<w:keepNext/><w:spacing w:before="0" w:line="480" w:lineRule="auto"/>'))

    def p(self, text, indent=True):
        ind = '<w:ind w:firstLine="720"/>' if indent else ""
        self.add(para(runs(text), f'<w:spacing w:after="0" w:before="0" w:line="480" w:lineRule="auto"/>{ind}'))

    def bullets(self, items):
        for t in items:
            self.add(para(runs(t), '<w:pStyle w:val="ListParagraph"/><w:numPr><w:ilvl w:val="0"/><w:numId w:val="2"/></w:numPr>'
                                   '<w:spacing w:line="480" w:lineRule="auto"/>'))

    def code(self, text, size=13):
        """A block of source code: one single-spaced Courier paragraph per line, indentation kept."""
        for line in text.rstrip("\n").split("\n"):
            self.add(para(run_xml(line if line else " ", size=size, mono=True) if line.strip() else run_xml(" ", size=size),
                          '<w:spacing w:after="0" w:before="0" w:line="220" w:lineRule="auto"/><w:ind w:left="360"/>'))

    def page_break(self):
        self.add(parse_xml(f'<w:p {W}><w:r><w:br w:type="page"/></w:r></w:p>'))

    def reference(self, text, compact=False):
        line, after = ("240", "100") if compact else ("480", "0")
        self.add(para(runs(text, size=22 if compact else 24),
                      f'<w:spacing w:after="{after}" w:before="0" w:line="{line}" w:lineRule="auto"/>'
                      '<w:ind w:left="720" w:hanging="720"/>'))

    # -- captions, notes
    def _caption(self, label, title):
        self.add(para(run_xml(label, bold=True),
                      '<w:keepNext/><w:spacing w:after="0" w:before="240" w:line="240" w:lineRule="auto"/>'))
        self.add(para(runs(title, italic=True),
                      '<w:keepNext/><w:spacing w:after="120" w:before="60" w:line="240" w:lineRule="auto"/>'))

    def note(self, text):
        self.add(para(run_xml("Note. ", size=20, italic=True) + runs(text, size=20),
                      '<w:spacing w:after="240" w:before="80" w:line="240" w:lineRule="auto"/>'))

    # -- tables
    def table(self, title, header, rows, widths, note=None, align=None, size=16, first_col_bold=False, keep=None):
        """APA-style table: rules above and below the header and under the last row.

        widths: column widths in twentieths of a point summing to 9360 (6.5 in). align: 'left' or
        'right' per column (numbers right-aligned by default after the first column)."""
        self.n_tab += 1
        self._caption(f"Table {self.n_tab}", title)
        ncol = len(header)
        align = align or (["left"] + ["right"] * (ncol - 1))
        grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
        none = '<w:top w:val="none" w:color="FFFFFF" w:sz="0"/><w:left w:val="none" w:color="FFFFFF" w:sz="0"/>' \
               '<w:bottom w:val="none" w:color="FFFFFF" w:sz="0"/><w:right w:val="none" w:color="FFFFFF" w:sz="0"/>'
        rule = '<w:top w:val="single" w:color="000000" w:sz="6"/><w:left w:val="none" w:color="FFFFFF" w:sz="0"/>' \
               '<w:bottom w:val="single" w:color="000000" w:sz="6"/><w:right w:val="none" w:color="FFFFFF" w:sz="0"/>'
        last = '<w:top w:val="none" w:color="FFFFFF" w:sz="0"/><w:left w:val="none" w:color="FFFFFF" w:sz="0"/>' \
               '<w:bottom w:val="single" w:color="000000" w:sz="6"/><w:right w:val="none" w:color="FFFFFF" w:sz="0"/>'

        keep = len(rows) <= 10 if keep is None else keep      # short tables stay on one page
        kn = "<w:keepNext/>" if keep else ""

        def cell(text, w, borders, a, bold, kn=kn):
            return (f'<w:tc><w:tcPr><w:tcW w:type="dxa" w:w="{w}"/><w:tcBorders>{borders}</w:tcBorders>'
                    '<w:tcMar><w:top w:type="dxa" w:w="40"/><w:left w:type="dxa" w:w="70"/>'
                    '<w:bottom w:type="dxa" w:w="40"/><w:right w:type="dxa" w:w="70"/></w:tcMar><w:vAlign w:val="top"/></w:tcPr>'
                    + "".join(f'<w:p><w:pPr>{kn}<w:spacing w:line="240" w:lineRule="auto"/><w:jc w:val="{a}"/></w:pPr>'
                              f'{runs(line, size=size, bold=bold)}</w:p>' for line in str(text).split("\n"))
                    + '</w:tc>')

        trs = ['<w:tr><w:trPr><w:tblHeader/></w:trPr>' +
               "".join(cell(h, w, rule, a, True) for h, w, a in zip(header, widths, align)) + "</w:tr>"]
        for i, r in enumerate(rows):
            b = last if i == len(rows) - 1 else none
            trs.append('<w:tr><w:trPr><w:cantSplit/></w:trPr>' +
                       "".join(cell(c, w, b, a, first_col_bold and j == 0)
                               for j, (c, w, a) in enumerate(zip(r, widths, align))) + "</w:tr>")
        self.add(parse_xml(f'<w:tbl {W}><w:tblPr><w:tblW w:type="dxa" w:w="9360"/></w:tblPr>'
                           f'<w:tblGrid>{grid}</w:tblGrid>{"".join(trs)}</w:tbl>'))
        if note:
            self.note(note)

    # -- figures
    def figure(self, title, image_path, width_in=6.5, note=None):
        self.n_fig += 1
        self._caption(f"Figure {self.n_fig}", title)
        holder = self.add(para("", '<w:keepNext/><w:spacing w:line="240" w:lineRule="auto"/><w:jc w:val="center"/>'))
        from docx.text.paragraph import Paragraph
        run = Paragraph(holder, self.doc._body).add_run()
        run.add_picture(str(image_path), width=Inches(width_in))
        if note:
            self.note(note)

    def save(self, path):
        self.doc.save(str(path))
