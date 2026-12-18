"""生成本报告的设计图与独立 PDF。REPORT_FONT 可指定中文 TrueType 字体。"""
import os
import re
from html import escape
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image as PDFImage, PageBreak, KeepTogether, CondPageBreak

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs'
FONT = os.environ.get('REPORT_FONT')
if not FONT:
    FONT = next((str(p) for p in [Path('C:/Windows/Fonts/msyh.ttc'), Path('/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc')] if p.exists()), None)
if not FONT:
    raise SystemExit('请将 REPORT_FONT 设置为中文 TrueType 字体文件的路径')

def diagram(name, title, boxes, footer):
    im = Image.new('RGB', (1600, 620), '#f3f7fa'); draw = ImageDraw.Draw(im)
    heading = ImageFont.truetype(FONT, 42); body = ImageFont.truetype(FONT, 27); small = ImageFont.truetype(FONT, 24)
    draw.text((65, 48), title, font=heading, fill='#153b53')
    width = 320; gap = 60; left = 60; y = 180
    for i, lines in enumerate(boxes):
        x = left + i * (width + gap)
        draw.rounded_rectangle((x, y, x+width, y+240), radius=18, fill='white', outline='#92b4c6', width=3)
        for j, line in enumerate(lines):
            bounds = draw.textbbox((0,0), line, font=body)
            draw.text((x+(width-bounds[2])/2, y+35+j*49), line, font=body, fill='#183247')
        if i < len(boxes)-1:
            draw.line((x+width+8,y+120,x+width+gap-10,y+120),fill='#146c87',width=5)
            draw.polygon([(x+width+gap-10,y+120),(x+width+gap-25,y+111),(x+width+gap-25,y+129)],fill='#146c87')
    draw.text((65, 498), footer, font=small, fill='#426175')
    draw.text((65, 552), '殷泽峰 2026282110160 | 武汉大学开源软件与技术课程 2026',font=small,fill='#637a8c')
    im.save(DOCS / 'images' / name)

diagram('系统架构.png', '系统架构与数据流', [
    ['浏览器界面','HTML / CSS / JS','上传、编辑、检索'],
    ['FastAPI / Uvicorn','校验请求与错误映射','调用 Store 与 extract'],
    ['本地格式解析','标准库 + pypdf','不调用大模型'],
    ['SQLite 持久化','语料库与文档','原文件、正文、哈希']
], '原文件字节与正文分别保存；接口和解析逻辑位于同一小型后端。')
diagram('导入流程.png', '文件导入与事务流程', [
    ['选择文件','浏览器读取字节','Base64 JSON 请求'],
    ['输入与格式校验','文件大小与扩展名','抽取文本及 SHA-256'],
    ['SQLite 事务写入','唯一约束拒绝重复','失败则不产生新行'],
    ['返回导入结果','刷新文档与计数','查看正文和来源']
], '解析错误返回 400；重复文件返回 409；成功写入返回 201。')

pdfmetrics.registerFont(TTFont('Chinese', FONT))
styles = {
    'body': ParagraphStyle('body', fontName='Chinese', fontSize=10.2, leading=18, spaceAfter=9, wordWrap='CJK'),
    'title': ParagraphStyle('title', fontName='Chinese', fontSize=24, leading=36, spaceAfter=42, textColor=colors.HexColor('#153b53')),
    'cover': ParagraphStyle('cover', fontName='Chinese', fontSize=11.5, leading=22, spaceAfter=12, textColor=colors.HexColor('#22465a')),
    'h2': ParagraphStyle('h2', fontName='Chinese', fontSize=16, leading=24, spaceBefore=18, spaceAfter=12, keepWithNext=True, textColor=colors.HexColor('#153b53')),
    'h3': ParagraphStyle('h3', fontName='Chinese', fontSize=12.5, leading=20, spaceBefore=13, spaceAfter=8, keepWithNext=True),
    'code': ParagraphStyle('code', fontName='Chinese', fontSize=8.5, leading=14, spaceAfter=14, backColor=colors.HexColor('#eff4f7'), borderPadding=5, spaceBefore=7, wordWrap='CJK'),
    'caption': ParagraphStyle('caption', fontName='Chinese', fontSize=9, leading=14, spaceAfter=12, alignment=TA_CENTER, textColor=colors.HexColor('#426175')),
}

def markup(text):
    text = escape(text)
    text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text)
    return re.sub(r'https://(?:github|gitee)\.com/[a-zA-Z0-9_/-]+', r'<link href="\g<0>" color="#116783">\g<0></link>', text.replace('`', ''))

lines = (DOCS / '完整实验报告.md').read_text(encoding='utf-8').splitlines()
story, paragraph, code = [], [], None
on_cover = True
def flush():
    if paragraph:
        story.append(Paragraph(markup(' '.join(paragraph)), styles['cover' if on_cover else 'body'])); paragraph.clear()

for line in lines:
    if line.startswith('```'):
        flush()
        if code is None: code = []
        else:
            story.append(Paragraph('<br/>'.join(escape(x).replace(' ', '&#160;') for x in code), styles['code'])); code = None
        continue
    if code is not None: code.append(line); continue
    if not line.strip(): flush(); continue
    if line.startswith('# '):
        flush(); story.extend([Spacer(1, 150), Paragraph(markup(line[2:]), styles['title'])]); continue
    if line.startswith('## '):
        flush()
        if line == '## 摘要':
            on_cover = False
            story.append(PageBreak())
        story.append(CondPageBreak(135))
        story.append(Paragraph(markup(line[3:]), styles['h2'])); continue
    if line.startswith('### '):
        flush(); story.append(CondPageBreak(115))
        story.append(Paragraph(markup(line[4:]), styles['h3'])); continue
    image = re.fullmatch(r'!\[(.+?)\]\((.+?)\)', line)
    if image:
        flush(); path = DOCS / image.group(2)
        with Image.open(path) as im: w, h = im.size
        width = 451 if path.suffix == '.jpg' else 475
        height = width*h/w
        story.append(KeepTogether([PDFImage(str(path), width=width, height=height), Spacer(1,6), Paragraph(escape(image.group(1)), styles['caption'])])); continue
    if line.startswith('- '):
        flush(); story.append(Paragraph('• '+markup(line[2:]), styles['body'])); continue
    if line.endswith('  '):
        flush(); story.append(Paragraph(markup(line.strip()), styles['body'])); continue
    paragraph.append(line.strip())
flush()

def page_frame(canvas, doc):
    canvas.saveState(); canvas.setFont('Chinese', 8); canvas.setFillColor(colors.HexColor('#637a8c'))
    if doc.page == 1:
        canvas.setFillColor(colors.HexColor('#146c87'))
        canvas.rect(54, 706, 38, 4, fill=1, stroke=0)
        canvas.setFont('Chinese', 11)
        canvas.drawString(54, 724, '开源软件与技术    /    课程实验报告                                     2026')
        canvas.setStrokeColor(colors.HexColor('#bacfd8'))
        canvas.line(54, 570, 540, 570)
        canvas.line(54, 298, 540, 298)
        canvas.setFont('Chinese', 10)
        canvas.drawString(54, 267, 'Python    /    FastAPI    /    SQLite                                    HTML    /    CSS    /    JavaScript')
    if doc.page > 1:
        canvas.setFont('Chinese', 8)
        canvas.drawString(48, 812, '多格式数据抽取与语料库管理 | 殷泽峰 2026282110160')
        canvas.setStrokeColor(colors.HexColor('#d7e2e9')); canvas.line(48,804,547,804)
    canvas.setFont('Chinese', 8); canvas.setFillColor(colors.HexColor('#637a8c'))
    canvas.drawString(48, 28, '武汉大学开源软件与技术课程 2026')
    canvas.drawRightString(547, 28, str(doc.page)); canvas.restoreState()

dest = DOCS / '完整实验报告.pdf'
doc = SimpleDocTemplate(str(dest), pagesize=A4, rightMargin=48, leftMargin=48, topMargin=55, bottomMargin=48, title='多格式数据抽取与语料库管理实验报告', author='殷泽峰 2026282110160')
doc.build(story, onFirstPage=page_frame, onLaterPages=page_frame)
print(dest)
