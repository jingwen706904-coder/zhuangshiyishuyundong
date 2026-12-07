# -*- coding: utf-8 -*-
"""Markdown -> DOCX（中文排版），针对长文档报告场景。"""
import re, sys
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

CN_BODY = '宋体'
CN_HEAD = '黑体'
MONO = 'Consolas'


def set_cn(run, font=CN_BODY):
    run.font.name = font
    rPr = run._element.get_or_add_rPr()
    rPr.rFonts.set(qn('w:eastAsia'), font)


def _emit(p, text, size, bold, italic, color, mono=False):
    r = p.add_run(text)
    r.bold = bold
    r.italic = italic
    r.font.size = Pt(size - (0.5 if mono else 0))
    if mono:
        r.font.name = MONO
        r._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), CN_BODY)
    else:
        set_cn(r)
    if color:
        r.font.color.rgb = color


def add_runs(p, text, base_size=10.5, base_bold=False, color=None, _depth=0):
    """支持 **bold** / *italic* / `code` 的嵌套解析（先粗体，再斜体，最后等宽）。"""
    if _depth > 4:
        _emit(p, text, base_size, base_bold, False, color)
        return
    for seg in re.split(r'(\*\*.+?\*\*)', text):
        if not seg:
            continue
        if seg.startswith('**') and seg.endswith('**') and len(seg) > 4:
            add_runs(p, seg[2:-2], base_size, True, color, _depth + 1)
            continue
        for s2 in re.split(r'((?<!\*)\*(?!\*)(?!\s).+?(?<!\s)(?<!\*)\*(?!\*))', seg):
            if not s2:
                continue
            if s2.startswith('*') and s2.endswith('*') and len(s2) > 2:
                add_runs(p, s2[1:-1], base_size, base_bold, color, _depth + 1)
                continue
            for s3 in re.split(r'(`[^`]+`)', s2):
                if not s3:
                    continue
                if s3.startswith('`') and s3.endswith('`') and len(s3) > 2:
                    _emit(p, s3[1:-1], base_size, base_bold, False, color, mono=True)
                else:
                    _emit(p, s3, base_size, base_bold, False, color)


def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement('w:shd')
    sh.set(qn('w:val'), 'clear')
    sh.set(qn('w:color'), 'auto')
    sh.set(qn('w:fill'), hexcolor)
    tcPr.append(sh)


def borders(table):
    tblPr = table._tbl.tblPr
    bd = OxmlElement('w:tblBorders')
    for e in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        el = OxmlElement('w:' + e)
        el.set(qn('w:val'), 'single')
        el.set(qn('w:sz'), '4')
        el.set(qn('w:color'), 'BFBFBF')
        bd.append(el)
    tblPr.append(bd)


def parse_cells(line):
    return [c.strip() for c in line.strip().strip('|').split('|')]


def add_cover(doc, title, subtitle, meta):
    for _ in range(2):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(title)
    r.bold = True
    r.font.size = Pt(26)
    set_cn(r, CN_HEAD)
    r.font.color.rgb = RGBColor(0x1A, 0x1A, 0x1A)
    p.paragraph_format.space_after = Pt(14)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(subtitle)
    r.font.size = Pt(13)
    set_cn(r, CN_HEAD)
    r.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
    p.paragraph_format.space_after = Pt(30)

    for line in meta:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(line)
        r.font.size = Pt(10)
        set_cn(r)
        r.font.color.rgb = RGBColor(0x55, 0x55, 0x55)
        p.paragraph_format.space_after = Pt(3)


def add_toc(doc):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run('目　录')
    r.bold = True
    r.font.size = Pt(16)
    set_cn(r, CN_HEAD)
    p.paragraph_format.space_after = Pt(12)

    p = doc.add_paragraph()
    r = p.add_run()
    fld_begin = OxmlElement('w:fldChar')
    fld_begin.set(qn('w:fldCharType'), 'begin')
    instr = OxmlElement('w:instrText')
    instr.set(qn('xml:space'), 'preserve')
    instr.text = r'TOC \o "2-2" \h \z \u'
    fld_sep = OxmlElement('w:fldChar')
    fld_sep.set(qn('w:fldCharType'), 'separate')
    t = OxmlElement('w:t')
    t.text = '（打开后按 Ctrl+A 再按 F9 可生成/刷新目录与页码）'
    fld_end = OxmlElement('w:fldChar')
    fld_end.set(qn('w:fldCharType'), 'end')
    for el in (fld_begin, instr, fld_sep, t, fld_end):
        r._element.append(el)


def set_update_fields(doc):
    settings = doc.settings.element
    uf = OxmlElement('w:updateFields')
    uf.set(qn('w:val'), 'true')
    settings.append(uf)


def main(src, dst, cover=None):
    md = open(src, encoding='utf-8').read().split('\n')
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.4)
    sec.top_margin = sec.bottom_margin = Cm(2.5)

    st = doc.styles['Normal']
    st.font.name = CN_BODY
    st.font.size = Pt(10.5)
    st.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), CN_BODY)
    st.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    st.paragraph_format.line_spacing = 1.34
    st.paragraph_format.space_after = Pt(3.5)

    i, n = 0, len(md)
    first_h1_done = False
    skip_h1 = False
    if cover:
        add_cover(doc, cover[0], cover[1], cover[2])
        doc.add_page_break()
        add_toc(doc)
        doc.add_page_break()
        set_update_fields(doc)
        skip_h1 = True
    while i < n:
        ln = md[i].rstrip()
        if not ln.strip():
            i += 1
            continue

        if ln.startswith('```'):
            i += 1
            buf = []
            while i < n and not md[i].startswith('```'):
                buf.append(md[i])
                i += 1
            i += 1
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.6)
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(6)
            r = p.add_run('\n'.join(buf))
            r.font.name = MONO
            r.font.size = Pt(8.5)
            r._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), CN_BODY)
            continue

        if ln.startswith('|') and i + 1 < n and re.match(r'^\|[\s:|-]+\|?$', md[i + 1].strip()):
            head = parse_cells(ln)
            i += 2
            rows = []
            while i < n and md[i].strip().startswith('|'):
                rows.append(parse_cells(md[i]))
                i += 1
            t = doc.add_table(rows=1, cols=len(head))
            t.alignment = WD_TABLE_ALIGNMENT.CENTER
            borders(t)
            for j, h in enumerate(head):
                c = t.rows[0].cells[j]
                c.text = ''
                p = c.paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_after = Pt(0)
                add_runs(p, h, 9, True)
                shade(c, 'F2F2F2')
            for row in rows:
                cells = t.add_row().cells
                for j in range(len(head)):
                    val = row[j] if j < len(row) else ''
                    p = cells[j].paragraphs[0]
                    p.paragraph_format.space_after = Pt(0)
                    add_runs(p, val, 8.5)
            doc.add_paragraph().paragraph_format.space_after = Pt(2)
            continue

        m = re.match(r'^(#{1,4})\s+(.*)$', ln)
        if m:
            lvl = len(m.group(1))
            txt = m.group(2).strip()
            if lvl == 1 and not first_h1_done:
                first_h1_done = True
                if skip_h1:
                    i += 1
                    continue
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_before = Pt(36)
                p.paragraph_format.space_after = Pt(12)
                r = p.add_run(txt)
                r.bold = True
                r.font.size = Pt(22)
                set_cn(r, CN_HEAD)
                first_h1_done = True
            else:
                p = doc.add_heading(level=min(lvl, 4))
                p.text = ''
                sizes = {1: 18, 2: 15, 3: 12.5, 4: 11}
                add_runs(p, txt, sizes.get(lvl, 11), base_bold=True,
                         color=RGBColor(0x1A, 0x1A, 0x1A))
                for r in p.runs:
                    set_cn(r, CN_HEAD)
                    r.bold = True
                p.paragraph_format.space_before = Pt(16 if lvl <= 2 else 10)
                p.paragraph_format.space_after = Pt(6)
            i += 1
            continue

        if re.match(r'^-{3,}$', ln.strip()):
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            pPr = p._p.get_or_add_pPr()
            pbdr = OxmlElement('w:pBdr')
            bt = OxmlElement('w:bottom')
            bt.set(qn('w:val'), 'single')
            bt.set(qn('w:sz'), '6')
            bt.set(qn('w:color'), 'D0D0D0')
            pbdr.append(bt)
            pPr.append(pbdr)
            i += 1
            continue

        if ln.startswith('>'):
            buf = []
            while i < n and md[i].startswith('>'):
                buf.append(md[i].lstrip('>').strip())
                i += 1
            for b in [x for x in buf if x]:
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Cm(0.8)
                p.paragraph_format.space_before = Pt(3)
                add_runs(p, b, 10, color=RGBColor(0x40, 0x40, 0x40))
                pPr = p._p.get_or_add_pPr()
                pbdr = OxmlElement('w:pBdr')
                lf = OxmlElement('w:left')
                lf.set(qn('w:val'), 'single')
                lf.set(qn('w:sz'), '12')
                lf.set(qn('w:space'), '8')
                lf.set(qn('w:color'), 'C9A227')
                pbdr.append(lf)
                pPr.append(pbdr)
            continue

        m = re.match(r'^(\s*)[-*]\s+(.*)$', ln)
        if m:
            depth = len(m.group(1)) // 2
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.6 + 0.55 * depth)
            p.paragraph_format.first_line_indent = Cm(-0.35)
            p.paragraph_format.space_after = Pt(1.2)
            add_runs(p, '· ' + m.group(2), 10.5)
            i += 1
            continue

        m = re.match(r'^(\s*)(\d+)\.\s+(.*)$', ln)
        if m:
            depth = len(m.group(1)) // 2
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.6 + 0.55 * depth)
            p.paragraph_format.first_line_indent = Cm(-0.5)
            p.paragraph_format.space_after = Pt(1.2)
            add_runs(p, m.group(2) + '. ' + m.group(3), 10.5)
            i += 1
            continue

        p = doc.add_paragraph()
        add_runs(p, ln.strip(), 10.5)
        i += 1

    footer = sec.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = footer.add_run()
    set_cn(r)
    r.font.size = Pt(9)
    fld = OxmlElement('w:fldSimple')
    fld.set(qn('w:instr'), 'PAGE')
    footer._p.append(fld)

    doc.save(dst)
    print('saved', dst)


if __name__ == '__main__':
    cover = None
    if len(sys.argv) > 3 and sys.argv[3] == 'cover':
        cover = (
            '装饰艺术运动 20 篇开放获取论文\n深度精读报告',
            'Art Deco · Open Access Corpus · Close Reading',
            [
                '批次：2026-12-07　｜　20 篇 / 255 页 / 701,979 字符 / 249 处图像语义标注',
                '方法论：本地知识库「知识蒸馏系统」——知识元字段 · 证据契约 · 验证级联',
                '证据纪律：单源不升级　·　同作者不并计　·　模型推断不外推',
            ],
        )
    main(sys.argv[1], sys.argv[2], cover)
