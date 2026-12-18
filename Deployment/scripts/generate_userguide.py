"""Render the SelvamPOS Markdown manual as a standalone A4 PDF."""
import argparse
import os
import re
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile
from xml.sax.saxutils import escape

from markdown_it import MarkdownIt
from markdown_it.tree import SyntaxTreeNode
from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Flowable, KeepTogether, PageBreak, Paragraph,
                                 SimpleDocTemplate, Spacer, Table, TableStyle)

from generate_version_info import read_metadata, DEFAULT_CONFIG

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'Development/userguide/USERGUIDE.md'
OUTPUT = ROOT / 'Production/build/USERGUIDE.pdf'
W, H = A4
M = 46
WIDTH = W - 2*M - 12
INK, TEAL, LIGHT = '#142F43', '#006D68', '#EAF5F3'
SCREEN = 'Cashier_main_screen.png'
# Relative positions on the original screen. Draw only on the PDF canvas.
LEGEND = [
    (.23, .26, 'Sales table', 'Check each product, quantity and price.'),
    (.31, .80, 'Total', 'Read the amount due before taking payment.'),
    (.49, .895, 'Sale controls', 'Enter items, clear the cart or hold a sale.'),
    (.77, .20, 'Payment fields', 'Allocate cash, NETS, PayNow or vouchers.'),
    (.74, .51, 'Keypad', 'Enter amounts in the selected field.'),
    (.974, .087, 'Side menu', 'Open reports, receipts and store tools.'),
]


def fonts():
    folder = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts'
    for name, filename in [('Guide', 'arial.ttf'), ('GuideBold', 'arialbd.ttf')]:
        pdfmetrics.registerFont(TTFont(name, str(folder / filename)))
    pdfmetrics.registerFontFamily('Guide', normal='Guide', bold='GuideBold',
                                  italic='Guide', boldItalic='GuideBold')


def para(body, size=11, bold=False, color=INK, **kw):
    return Paragraph(body, ParagraphStyle('manual', fontName='GuideBold' if bold else 'Guide',
                     textColor=HexColor(color), fontSize=size, leading=size*1.36,
                     spaceAfter=6, allowOrphans=False, **kw))


def inline(node):
    if node.type in ('text', 'code_inline'):
        return escape(node.content)
    if node.type in ('softbreak', 'hardbreak'):
        return ' '
    body = ''.join(inline(child) for child in node.children)
    if node.type == 'strong':
        return f'<b>{body}</b>'
    if node.type == 'link':
        href = node.attrs['href']
        if not re.fullmatch(r'#[a-z0-9-]+', href):
            raise ValueError(f'Expected an internal chapter link: {href}')
        return f'<link href="{href}" color="{TEAL}">{body}</link>'
    if node.type not in ('inline', 'em', 'paragraph', 'td', 'th'):
        raise ValueError(f'Unsupported inline content: {node.type}')
    return body


def grid(rows, ratio=.34):
    table = Table(rows, colWidths=[WIDTH*ratio, WIDTH*(1-ratio)], repeatRows=1,
                  spaceBefore=5, spaceAfter=12)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), HexColor(INK)),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [HexColor(LIGHT), HexColor('#F5F8FA')]),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
    ]))
    return table


class Screenshot(Flowable):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.hAlign = 'CENTER'
        with Image.open(path) as im:
            w, h = im.size
            im.verify()
        limit = {'Login.png': 290, 'Manual_entry.png': 245,
                 'Admin_menu.png': 290, 'Activation.png': 255}.get(path.name, 360)
        scale = min(WIDTH/w, limit/h)
        self.width, self.height = w*scale, h*scale

    def draw(self):
        c = self.canv
        c.drawImage(str(self.path), 0, 0, self.width, self.height, mask='auto')
        c.setStrokeColor(HexColor('#CDDDE2'))
        c.rect(0, 0, self.width, self.height)
        if self.path.name == SCREEN:
            for i, (x, y, _, _) in enumerate(LEGEND, 1):
                cx, cy = x*self.width, (1-y)*self.height
                c.setFillColor(HexColor('#A0351A'))
                c.setStrokeColorRGB(1, 1, 1)
                c.setLineWidth(1.4)
                c.circle(cx, cy, 8.6, fill=1)
                c.setFillColorRGB(1, 1, 1)
                c.setFont('GuideBold', 10)
                c.drawCentredString(cx, cy-3.4, str(i))


def figure(source, image, caption):
    path = (source.parent / image.attrs['src']).resolve()
    if not path.is_relative_to(source.parent.resolve()) or not path.is_file():
        raise ValueError(f'Missing or invalid screenshot: {path}')
    items = [Spacer(1, 6), Screenshot(path), Spacer(1, 5),
             para(caption, 9, color=TEAL, alignment=1)]
    if path.name == SCREEN:
        rows = [[para('Screen area', 10, True, '#FFFFFF'), para('What to do', 10, True, '#FFFFFF')]]
        for i, (_, _, label, detail) in enumerate(LEGEND, 1):
            rows.append([para(f'{i}   {label}', 10, True), para(detail, 10)])
        items.append(grid(rows))
    return KeepTogether(items)


def page(canvas, doc):
    canvas.setFillColor(HexColor(TEAL))
    canvas.rect(0, H-6, W, 6, fill=1, stroke=0)
    canvas.setFont('GuideBold', 10)
    canvas.drawString(M, H-35, 'SelvamPOS')
    canvas.setFont('Guide', 9)
    canvas.drawRightString(W-M, H-35, 'BACK TO CONTENTS')
    canvas.setStrokeColor(HexColor('#CDDEDE'))
    canvas.line(M, 46, W-M, 46)
    canvas.drawString(M, 28, doc.edition)
    canvas.drawRightString(W-M, 28, str(doc.page))
    canvas.linkRect('', 'contents', (W-170, H-46, W-M, H-12), thickness=0)


def cover(canvas, doc):
    canvas.bookmarkPage('contents')
    canvas.setFillColor(HexColor(INK))
    canvas.rect(0, H-170, W, 170, stroke=0, fill=1)
    canvas.setFillColor(HexColor('#7CE2CA'))
    canvas.setFont('GuideBold', 11)
    canvas.drawString(M+6, H-50, 'STORE OPERATIONS')
    canvas.setFillColorRGB(1, 1, 1)
    canvas.setFont('GuideBold', 33)
    canvas.drawString(M+6, H-101, doc.title)
    canvas.setFont('Guide', 11)
    canvas.drawString(M+6, H-137, doc.edition)


class Manual(SimpleDocTemplate):
    def afterFlowable(self, flow):
        if hasattr(flow, 'chapter'):
            label, anchor = flow.chapter
            self.canv.bookmarkPage(anchor)
            self.canv.addOutlineEntry(label, anchor)


def story_for(source):
    parser = MarkdownIt('commonmark', {'html': False}).enable('table')
    nodes = list(reversed(SyntaxTreeNode(parser.parse(source.read_text(encoding='utf-8-sig'))).children))
    title = nodes.pop().children[0].content
    story = [Spacer(1, 118)]
    intro = True
    while nodes:
        node = nodes.pop()
        if node.type == 'heading':
            label = node.children[0].content
            if node.tag == 'h2':
                intro = False
                story.append(PageBreak())
                heading = para(escape(label), 23, True, spaceBefore=4, keepWithNext=True)
                heading.chapter = (label, re.sub(r'[^a-z0-9 ]', '', label.lower()).replace(' ', '-'))
                story.append(heading)
            else:
                if label in ('If the activation window opens', 'Find your way around the screen',
                             'Sell vegetables and other items by weight',
                             'Set up vegetable shortcuts'):
                    story.append(PageBreak())
                story.append(para(escape(label), 15, True, TEAL, spaceBefore=9, keepWithNext=True))
        elif node.type == 'paragraph':
            first = node.children[0].children[0]
            if first.type == 'image':
                caption = escape(first.content)
                following = nodes[-1] if nodes else None
                if following and following.type == 'paragraph' and following.children[0].children[0].type == 'em':
                    caption = inline(nodes.pop())
                story.append(figure(source, first, caption))
            elif first.type == 'strong':
                story.extend([Spacer(1, 9), para(inline(node), 10.5, backColor=HexColor('#FFF0D9'),
                                             borderPadding=8, leftIndent=8, rightIndent=8)])
            else:
                story.append(para(inline(node)))
        elif node.type in ('bullet_list', 'ordered_list'):
            for i, item in enumerate(node.children, 1):
                mark = f'{i}.' if node.type == 'ordered_list' else '•'
                body = ' '.join(inline(p) for p in item.children)
                story.append(para(body, bulletText=mark, leftIndent=21, bulletColor=HexColor(TEAL),
                                  bulletFontName='GuideBold', bulletFontSize=11))
        elif node.type == 'table':
            rows = []
            for group in node.children:
                for row in group.children:
                    header = group.type == 'thead'
                    rows.append([para(inline(cell), 10, header or i == 0,
                                      '#FFFFFF' if header else INK)
                                 for i, cell in enumerate(row.children)])
            story.append(grid(rows, .56 if intro else .34))
        else:
            raise ValueError(f'Unsupported guide block: {node.type}')
    return title, story


def generate(source=SOURCE, output=OUTPUT):
    fonts()
    title, story = story_for(source)
    version = read_metadata(DEFAULT_CONFIG)[0]['APP_VERSION']
    if output.suffix.lower() != '.pdf':
        raise ValueError('Output must be a PDF')
    output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=output.parent, suffix='.pdf', delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        doc = Manual(str(temp), pagesize=A4, title=title, author='SelvamPOS',
                     leftMargin=M, rightMargin=M, topMargin=60, bottomMargin=58)
        doc.edition = f'Version {version}    /    {date.today():%d %B %Y}'
        doc.build(story, onFirstPage=cover, onLaterPages=page)
        temp.replace(output)
    finally:
        temp.unlink(missing_ok=True)
    return output


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output', type=Path, default=OUTPUT)
    print(generate(output=cli.parse_args().output))
