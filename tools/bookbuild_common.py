#!/usr/bin/env python3
"""三本书 PDF 构建公共库。

使用方（fde / workbuddy / ai-coding 三个薄脚本）提供：
  - BOOK 目录、封面 CSS 与 HTML（各书设计变体）、作者介绍 HTML
  - 章节清单 [(标题, 文件路径)] 与正文组装函数 body_html(toc_pages|None)
公共库提供：
  - markdown 渲染（figures 路径回退书根）、Chrome 无头打印、pypdf 合并
  - 两遍渲染：先探测各章起始页回填真页码，逐项校验收敛
"""
import math
import os
import random
import re
import subprocess
import unicodedata

import markdown
from pypdf import PdfReader, PdfWriter

CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
NAVY = '#0e2a47'


# ---------- 基础工具 ----------

def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def h1_title(path, fallback=''):
    for line in read(path).split('\n'):
        if line.startswith('# '):
            return line[2:].strip()
    return fallback


def to_html(md_text, base_dir, book_root):
    """md → html；图片引用先按文件所在目录解析，再回退书根。"""
    def resolve(m):
        alt, src = m.group(1), m.group(2)
        if src.startswith('http'):
            return m.group(0)
        for base in (base_dir, book_root):
            cand = os.path.normpath(os.path.join(base, src))
            if os.path.exists(cand):
                return f'![{alt}](file://{cand})'
        return f'![{alt}]({src})'
    md_text = re.sub(r'!\[([^\]]*)\]\(([^)]+)\)', resolve, md_text)
    return markdown.markdown(md_text, extensions=['tables', 'sane_lists', 'fenced_code'])


def normalize(s):
    """页码检索用文本归一化：NFKC 折算康熙部首码位，剥空白与控制符。"""
    s = unicodedata.normalize('NFKC', s)
    return re.sub(r'[\s\x00-\x1f\x7f]+', '', s)


def find_start_pages(pdf_path, titles):
    reader = PdfReader(pdf_path)
    norm_pages = [normalize(p.extract_text() or '') for p in reader.pages]
    result = {}
    for t in titles:
        nt = normalize(t)
        for i, page_text in enumerate(norm_pages, start=1):
            if page_text.startswith(nt):
                result[t] = i
                break
        else:
            raise RuntimeError(f'未找到起始页: {t}')
    return result


def render(html, out_pdf, workdir):
    html_path = os.path.join(workdir, 'page.html')
    with open(html_path, 'w', encoding='utf-8') as f:
        f.write(html)
    subprocess.run(
        [CHROME, '--headless', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
         '--no-pdf-header-footer', '--virtual-time-budget=30000',
         f'--user-data-dir={workdir}/profile', f'--print-to-pdf={out_pdf}', f'file://{html_path}'],
        check=True, capture_output=True, timeout=300)


def two_pass_build(out_pdf, workdir, cover_html_fn, body_html_fn, titles):
    """封面渲染 + 两遍正文渲染（探测页码→回填→校验）→ 合并。"""
    cover_pdf = os.path.join(workdir, 'cover.pdf')
    render(cover_html_fn(), cover_pdf, workdir)

    probe_pdf = os.path.join(workdir, 'probe.pdf')
    render(body_html_fn(None), probe_pdf, workdir)
    starts = find_start_pages(probe_pdf, titles)
    toc_pages = [(t, starts[t] + 2) for t in titles]  # 封面 1 页 + 目录 1 页

    for _ in range(3):
        body_pdf = os.path.join(workdir, 'body.pdf')
        render(body_html_fn(toc_pages), body_pdf, workdir)
        writer = PdfWriter()
        for src in (cover_pdf, body_pdf):
            for page in PdfReader(src).pages:
                writer.add_page(page)
        with open(out_pdf, 'wb') as f:
            writer.write(f)
        actual = find_start_pages(out_pdf, titles)
        if all(actual[t] == p for t, p in toc_pages):
            return
        toc_pages = [(t, actual[t]) for t in titles]
    raise RuntimeError('目录页码校验未收敛')


# ---------- 正文样式（三本书共用） ----------

BODY_CSS = """
@page { size: A4; margin: 20mm 17mm 22mm; }
html { font-family: 'Songti SC', 'STSong', serif; font-size: 11pt; color: #1c1c1c; }
body { margin: 0; padding: 0; }
h1, h2, h3, h4 { font-family: 'Hiragino Sans GB', 'PingFang SC', sans-serif; color: %(navy)s; line-height: 1.4; }
h1 { font-size: 21pt; margin: 0 0 18pt; padding-bottom: 10pt; border-bottom: 2.5pt solid %(navy)s; page-break-after: avoid; }
h2 { font-size: 15pt; margin: 22pt 0 8pt; page-break-after: avoid; }
h3 { font-size: 12.5pt; margin: 16pt 0 6pt; page-break-after: avoid; }
p { line-height: 1.78; margin: 7pt 0; text-align: justify; }
blockquote { margin: 10pt 0; padding: 2pt 0 2pt 12pt; border-left: 3pt solid %(navy)s; color: #3a3a3a; }
blockquote p { margin: 4pt 0; }
table { border-collapse: collapse; width: 100%%; font-size: 9.5pt; margin: 10pt 0; line-height: 1.5; }
th, td { border: 0.6pt solid #b9c2cc; padding: 4pt 6pt; text-align: left; vertical-align: top; }
th { background: #eef2f6; font-family: 'Hiragino Sans GB', sans-serif; }
img { display: block; max-width: 100%%; height: auto; margin: 14pt auto; }
hr { border: none; border-top: 0.6pt solid #ccd4dc; margin: 16pt 0; }
ul, ol { line-height: 1.75; }
li { margin: 2.5pt 0; }
pre { background: #f5f7fa; border: 0.6pt solid #ccd4dc; padding: 8pt 10pt; font-size: 9pt; line-height: 1.5; white-space: pre-wrap; word-wrap: break-word; }
code { font-family: 'Menlo', monospace; font-size: 9pt; }
.chapter { page-break-before: always; }
.toc .toc-title { text-align: center; font-family: 'Hiragino Sans GB', 'PingFang SC', sans-serif; font-size: 18pt; letter-spacing: 0.6em; text-indent: 0.6em; margin: 10pt 0 22pt; color: #1c1c1c; }
.toc .row { display: flex; align-items: baseline; font-size: 10.5pt; line-height: 1.85; }
.toc .t { color: #1c1c1c; }
.toc .dots { flex: 1; margin: 0 7px; border-bottom: 1pt dotted #9aa4ae; height: 0.72em; min-width: 18px; }
.toc .pg { font-family: 'Hiragino Sans GB', sans-serif; font-size: 10.5pt; color: #333; min-width: 2.6em; text-align: right; }
.authorpage { font-size: 10.5pt; page-break-after: always; }
.authorpage h1 { font-size: 20pt; margin: 4pt 0 14pt; padding-bottom: 9pt; border-bottom: 2.5pt solid %(navy)s; }
.authorpage h2 { font-size: 13pt; margin: 13pt 0 5pt; page-break-after: avoid; }
.authorpage p { line-height: 1.68; margin: 5pt 0; }
.authorpage img.photo { float: right; width: 34mm; margin: 2pt 0 8pt 12pt; }
.authorpage ul { margin: 4pt 0; padding-left: 16pt; }
.authorpage table { font-size: 9pt; margin: 7pt 0; }
.authorpage .contact { color: #555; font-size: 9.5pt; }
.authorpage .contactrow { display: flex; align-items: flex-end; justify-content: space-between; margin-top: 12pt; }
.authorpage .qr { text-align: center; }
.authorpage .qr img { width: 24mm; height: auto; margin: 0; }
.authorpage .qr span { display: block; font-size: 8.5pt; color: #666; margin-top: 3pt; font-family: 'Hiragino Sans GB', sans-serif; }
""" % {'navy': NAVY}

TOC_HTML = '<div class="toc"><div class="toc-title">目&nbsp;&nbsp;录</div>{rows}</div>'
TOC_ROW = ('<div class="row"><span class="t">{t}</span>'
           '<span class="dots"></span><span class="pg">{p}</span></div>')


def toc_html(toc_pages):
    rows = ''.join(TOC_ROW.format(t=t, p=p) for t, p in toc_pages)
    return TOC_HTML.format(rows=rows)


# ---------- 封面地形图生成器（参数化） ----------

def _smooth_closed(points):
    n = len(points)
    d = f'M {points[0][0]:.1f},{points[0][1]:.1f} '
    for i in range(n):
        p0, p1, p2, p3 = (points[(i + k) % n] for k in (-1, 0, 1, 2))
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f'C {c1[0]:.1f},{c1[1]:.1f} {c2[0]:.1f},{c2[1]:.1f} {p2[0]:.1f},{p2[1]:.1f} '
    return d + 'Z'


def _blob(cx, cy, r, phase, seed, irregular=0.15, n=18):
    rnd = random.Random(seed)
    pts = []
    for i in range(n):
        th = 2 * math.pi * i / n
        rr = r * (1 + irregular * math.sin(3 * th + phase)
                  + irregular * 0.6 * math.sin(5 * th + phase * 1.7)
                  + irregular * 0.35 * rnd.random())
        pts.append((cx + rr * math.cos(th), cy + rr * math.sin(th)))
    return _smooth_closed(pts)


def _route(waypoints):
    d = f'M {waypoints[0][0]:.1f},{waypoints[0][1]:.1f} '
    for i in range(len(waypoints) - 1):
        p0 = waypoints[max(i - 1, 0)]
        p1, p2 = waypoints[i], waypoints[i + 1]
        p3 = waypoints[min(i + 2, len(waypoints) - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f'C {c1[0]:.1f},{c1[1]:.1f} {c2[0]:.1f},{c2[1]:.1f} {p2[0]:.1f},{p2[1]:.1f} '
    return d


def terrain_svg(clusters, route_wp, start=None, ring_nodes=(), dot_nodes=(), flags=(), halos=(), crosshairs=()):
    """夜色等高线 + 部署路线。

    clusters: [(cx, cy, [半径...], 相位, seed)] 等高线簇
    route_wp: 路线折点；start: 起点空心圆；ring_nodes: 空心圈节点；
    dot_nodes: 实心点节点；flags: [(x, y)] 插旗；halos: [(x, y, r1, r2)] 光晕；
    crosshairs: [(x, y)] 十字标记。
    """
    contour_paths = []
    for cx, cy, radii, phase, seed in clusters:
        for j, r in enumerate(radii):
            contour_paths.append(
                f'<path d="{_blob(cx, cy, r, phase + j * 0.5, seed + j)}" '
                f'opacity="{0.05 + j * 0.026}"/>')
    node_svg = ''.join(
        f'<circle cx="{x}" cy="{y}" r="4.5" fill="#0c2135" stroke="#f2a33c" stroke-width="1.2"/>'
        for x, y in ring_nodes)
    node_svg += ''.join(f'<circle cx="{x}" cy="{y}" r="1.5" fill="#f2a33c"/>' for x, y in dot_nodes)
    halo_svg = ''.join(
        f'<circle cx="{x}" cy="{y}" r="{r1}" fill="#f2a33c" opacity="0.12"/>'
        f'<circle cx="{x}" cy="{y}" r="{r2}" fill="#f2a33c" opacity="0.16"/>'
        for x, y, r1, r2 in halos)
    cross_svg = ''.join(
        f'<line x1="{x - 2.5}" y1="{y}" x2="{x + 2.5}" y2="{y}"/>'
        f'<line x1="{x}" y1="{y - 2.5}" x2="{x}" y2="{y + 2.5}"/>' for x, y in crosshairs)
    flag_svg = ''.join(
        f'<line x1="{x}" y1="{y - 3}" x2="{x}" y2="{y - 12}" stroke="#ffffff" stroke-width="0.9"/>'
        f'<path d="M {x},{y - 12} L {x + 8},{y - 9.4} L {x},{y - 6.8} Z" fill="#f2a33c"/>'
        for x, y in flags)
    start_svg = (f'<circle cx="{start[0]}" cy="{start[1]}" r="1.8" fill="none" '
                 f'stroke="#ffffff" stroke-width="0.8" opacity="0.85"/>' if start else '')
    return f"""<svg class="bg" viewBox="0 0 210 297" width="210mm" height="297mm" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#0c2135"/><stop offset="1" stop-color="#123351"/>
    </linearGradient>
  </defs>
  <rect width="210" height="297" fill="url(#bg)"/>
  <g fill="none" stroke="#ffffff" stroke-width="0.45">{''.join(contour_paths)}</g>
  <g stroke="#ffffff" opacity="0.25" stroke-width="0.5">{cross_svg}</g>
  {halo_svg}
  <path d="{_route(route_wp)}" fill="none" stroke="#f2a33c" stroke-width="1.5" opacity="0.95"/>
  {start_svg}
  {node_svg}
  {flag_svg}
</svg>"""


def author_html(book_key, photo, qr, intro_paras, table_html, training_html):
    """作者介绍页。book_key: fde/workbuddy/ai-coding（决定承转句）；其余为各书内容块。"""
    paras = ''.join(f'<p>{p}</p>' for p in intro_paras)
    tail = {
        'fde': '这本书里的方法不是想出来的，是从这些驻场交付里打出来的。以下几个数字可以直接核对：',
        'workbuddy': '本书中的方法，全部来自这些驻场交付。以下几个数字可以直接核对：',
        'ai-coding': '本书里的工作流，是他自己用 AI Coding 做产品的日常方法。以下几个数字可以直接核对：',
    }[book_key]
    return f"""
<div class="authorpage">
  <h1>作者介绍</h1>
  <img class="photo" src="file://{photo}"/>
  {paras}
  <h2>实战：把 AI 推进真实业务</h2>
  <p>过去数年，为数十家企业提供 AI 改造驻场交付，覆盖零售、制造、金融；自研 FDE 敏捷交付方法论，平均项目周期 2–4 周；作为 WorkBuddy 官方代理，已为 20 多家企业实施企业级落地。{tail}</p>
  {table_html}
  <h2>培训与著作</h2>
  <p>{training_html}</p>
  <div class="contactrow">
    <p class="contact">邮箱：shike@dropleap.cn ｜ 官网：dropleap.cn ｜ 公众号：施可 ｜ GitHub：github.com/shike</p>
    <div class="qr"><img src="file://{qr}"/><span>微信扫码加我</span></div>
  </div>
</div>"""
