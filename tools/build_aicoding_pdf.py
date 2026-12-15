#!/usr/bin/env python3
"""《AI Coding：人人都是程序员》PDF 构建脚本。

产出（覆盖 ai-coding/ 下同名文件）：
  - AI Coding：人人都是程序员.pdf

结构：地图风封面（第三款变体：路线从"想法"爬升经"spec"节点到"上线"旗）→
作者介绍 → 单栏点线页码目录（两遍渲染自动校准）→ 前言 → 31 章 → 后记。
用法: python3 tools/build_aicoding_pdf.py
依赖: python3 (markdown, pypdf), 本机 Google Chrome。
"""
import math
import os
import random
import re
import subprocess
import tempfile
import unicodedata

import markdown
from pypdf import PdfReader, PdfWriter

BOOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/ai-coding'
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'

NAVY = '#0e2a47'

COVER_CSS = """
@page { size: A4; margin: 0; }
* { print-color-adjust: exact; -webkit-print-color-adjust: exact; }
html, body { margin: 0; padding: 0; }
.cover { position: relative; width: 210mm; height: 297mm; overflow: hidden; }
.cover svg.bg { position: absolute; top: 0; left: 0; width: 210mm; height: 297mm; }
.cover .bar { position: absolute; top: 40mm; left: 22.5mm; width: 13mm; height: 2.4mm; background: #f2a33c; }
.cover .fde { position: absolute; top: 45mm; left: 20mm; font-family: 'Hiragino Sans GB', 'PingFang SC', sans-serif; font-weight: 800; font-size: 62pt; letter-spacing: 0.01em; color: #fff; line-height: 1.08; }
.cover .en { position: absolute; top: 92mm; left: 23mm; font-family: 'Hiragino Sans GB', sans-serif; font-size: 12.5pt; letter-spacing: 0.30em; color: rgba(255,255,255,0.62); }
.cover .subtitle { position: absolute; top: 101mm; left: 22.5mm; font-family: 'Hiragino Sans GB', sans-serif; font-size: 24pt; letter-spacing: 0.06em; color: rgba(255,255,255,0.94); }
.cover .vol { position: absolute; top: 116mm; left: 23mm; font-family: 'Hiragino Sans GB', sans-serif; font-size: 13.5pt; letter-spacing: 0.10em; color: #f2a33c; }
.cover .author-rule { position: absolute; top: 243mm; left: 22.5mm; width: 13mm; height: 2mm; background: #f2a33c; }
.cover .author { position: absolute; top: 249mm; left: 22.5mm; font-size: 15.5pt; color: rgba(255,255,255,0.92); letter-spacing: 0.12em; }
.cover .imprint { position: absolute; bottom: 14mm; left: 23mm; font-family: 'Hiragino Sans GB', sans-serif; font-size: 9.5pt; letter-spacing: 0.30em; color: rgba(255,255,255,0.45); }
"""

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


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def _h1_title(path, fallback):
    for line in read(path).split('\n'):
        if line.startswith('# '):
            return line[2:].strip()
    return fallback


def chapters():
    """[(标题, 文件路径)]：00-前言 + 01–31 章，按编号排序。"""
    out = []
    chdir = f'{BOOK}/chapters'
    for f in sorted(os.listdir(chdir)):
        if not f.endswith('.md'):
            continue
        path = os.path.join(chdir, f)
        out.append((_h1_title(path, f[:-3]), path))
    return out


def to_html(md_text, base_dir):
    def resolve(m):
        alt, src = m.group(1), m.group(2)
        if src.startswith('http'):
            return m.group(0)
        for base in (base_dir, BOOK):
            cand = os.path.normpath(os.path.join(base, src))
            if os.path.exists(cand):
                return f'![{alt}](file://{cand})'
        return f'![{alt}]({src})'
    md_text = re.sub(r'!\[([^\]]*)\]\(([^)]+)\)', resolve, md_text)
    return markdown.markdown(md_text, extensions=['tables', 'sane_lists', 'fenced_code'])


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


def _terrain_svg():
    """第三款封面底图：等高线 + 一条经 spec/构建 两个节点到上线旗的路线。"""
    contours = []
    for j, r in enumerate((18, 32, 46)):
        contours.append(f'<path d="{_blob(52, 92, r, 1.2 + j * 0.5, seed=110 + j)}" '
                        f'opacity="{0.05 + j * 0.028}"/>')
    for j, r in enumerate((18, 32, 46, 60)):
        contours.append(f'<path d="{_blob(158, 236, r, 0.6 + j * 0.6, seed=130 + j)}" '
                        f'opacity="{0.05 + j * 0.025}"/>')
    wp = [(26, 170), (62, 140), (104, 152), (146, 110), (172, 88)]
    nodes = ((62, 140), (104, 152))
    node_svg = ''
    for nx, ny in nodes:
        node_svg += f'<circle cx="{nx}" cy="{ny}" r="4.5" fill="#0c2135" stroke="#f2a33c" stroke-width="1.2"/>'
    return f"""<svg class="bg" viewBox="0 0 210 297" width="210mm" height="297mm" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#0c2135"/><stop offset="1" stop-color="#123351"/>
    </linearGradient>
  </defs>
  <rect width="210" height="297" fill="url(#bg)"/>
  <g fill="none" stroke="#ffffff" stroke-width="0.45">{''.join(contours)}</g>
  <path d="{_route(wp)}" fill="none" stroke="#f2a33c" stroke-width="1.5" opacity="0.95"/>
  <circle cx="26" cy="170" r="1.8" fill="none" stroke="#ffffff" stroke-width="0.8" opacity="0.85"/>
  {node_svg}
  <line x1="172" y1="88" x2="172" y2="75" stroke="#ffffff" stroke-width="0.9"/>
  <path d="M 172,75 L 181,78 L 172,81 Z" fill="#f2a33c"/>
</svg>"""


def cover_html():
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><style>{COVER_CSS}</style></head>
<body>
<div class="cover">
  {_terrain_svg()}
  <div class="bar"></div>
  <div class="fde">AI Coding<br/>人人都是程序员</div>
  <div class="en">DEEPSEEK&nbsp;HARNESS&nbsp;·&nbsp;FOR&nbsp;NON-CODERS</div>
  <div class="subtitle">让 AI 替你交付真实的产品</div>
  <div class="vol">从想法到收款，从安全到维护</div>
  <div class="author-rule"></div>
  <div class="author">施可&nbsp;&nbsp;著</div>
  <div class="imprint">水滴跃动&nbsp;&nbsp;DROPLEAP</div>
</div>
</body></html>"""


def author_html():
    photo = f'file://{BOOK}/images/author.jpg'
    qr = f'file://{BOOK}/images/qr-wechat.png'
    return f"""
<div class="authorpage">
  <h1>作者介绍</h1>
  <img class="photo" src="{photo}"/>
  <p><strong>施可</strong>，水滴跃动（Dropleap）创始人，中国科学技术大学软件工程硕士，拥有 16 年以上软件工程、产品与商业经营的跨界经历。做过工程师，担任过产品与技术负责人、公司 COO，是懂产品与经营的 AI 落地实战派——带企业把 AI 用进真实业务流程。</p>
  <p>2009 年入行，任新加坡电信 NCS 工程师，多次赴新加坡负责项目交付；回国后加入方正国际，主导大型企业级系统的实施。此后转向产品方向，先后担任同程艺龙（0780.HK）国际酒店事业部产品与技术负责人、哈啰酒店产品负责人。2022 年起任邻汇吧 COO，负责公司战略与全面经营；2026 年创立水滴跃动（Dropleap），专注企业级 AI 落地服务。</p>
  <h2>实战：把 AI 推进真实业务</h2>
  <p>过去数年，为数十家企业提供 AI 改造驻场交付，覆盖零售、制造、金融；自研 FDE 敏捷交付方法论，平均项目周期 2–4 周；作为 WorkBuddy 官方代理，已为 20 多家企业实施企业级落地。本书里的工作流，是他自己用 AI Coding 做产品的日常方法。以下几个数字可以直接核对：</p>
  <table>
    <tr><th>场景</th><th>结果</th></tr>
    <tr><td>工业零部件销售企业：梳理报价规则，建库存与客户流失预警</td><td>报价周期从三天到十五分钟；呆滞库存下降 25%，客户流失减少 30%</td></tr>
    <tr><td>制造企业：岗位知识库沉淀资深员工经验</td><td>新员工独立上岗时间从三个月到三天</td></tr>
    <tr><td>制造业驻场交付项目</td><td>非计划停机减少 45%</td></tr>
  </table>
  <h2>培训与著作</h2>
  <p>AI 落地培训累计 30 余场、学员 500 余人，客户包括中国电信苏州研究院、元和控股、东吴财险。著有《AI Coding：人人都是程序员》（本书）、《FDE：AI 的胜负不在模型》与《WorkBuddy：企业 AI 落地三部曲》。</p>
  <div class="contactrow">
    <p class="contact">邮箱：shike@dropleap.cn ｜ 官网：dropleap.cn ｜ 公众号：施可 ｜ GitHub：github.com/shike</p>
    <div class="qr"><img src="{qr}"/><span>微信扫码加我</span></div>
  </div>
</div>"""


def body_html(toc_pages=None):
    parts = []
    parts.append(author_html())
    if toc_pages is not None:
        rows = ''.join(
            f'<div class="row"><span class="t">{t}</span>'
            f'<span class="dots"></span><span class="pg">{p}</span></div>'
            for t, p in toc_pages)
        parts.append(f'<div class="toc"><div class="toc-title">目&nbsp;&nbsp;录</div>{rows}</div>')

    for title, path in chapters():
        parts.append(f'<div class="chapter">{to_html(read(path), os.path.dirname(path))}</div>')
    parts.append(f'<div class="chapter">{to_html(read(f"{BOOK}/promotion/epilogue.md"), f"{BOOK}/promotion")}</div>')

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><style>{BODY_CSS}</style></head>
<body>{''.join(parts)}</body></html>"""


def render(html, out_pdf, workdir):
    html_path = os.path.join(workdir, 'page.html')
    with open(html_path, 'w', encoding='utf-8') as f:
        f.write(html)
    subprocess.run(
        [CHROME, '--headless', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
         '--no-pdf-header-footer', '--virtual-time-budget=30000',
         f'--user-data-dir={workdir}/profile', f'--print-to-pdf={out_pdf}', f'file://{html_path}'],
        check=True, capture_output=True, timeout=300)


def normalize(s):
    s = unicodedata.normalize('NFKC', s)
    return re.sub(r'[\s\x00-\x1f\x7f]+', '', s)


def find_start_pages(pdf_path, titles):
    reader = PdfReader(pdf_path)
    norm_pages = [normalize(p.extract_text() or '') for p in reader.pages]
    result = {}
    for t in titles:
        nt = normalize(t)
        for i, np in enumerate(norm_pages, start=1):
            if np.startswith(nt):
                result[t] = i
                break
        else:
            raise RuntimeError(f'未找到起始页: {t}')
    return result


def build(out_pdf, workdir):
    cover_pdf = os.path.join(workdir, 'cover.pdf')
    render(cover_html(), cover_pdf, workdir)

    ep_title = _h1_title(f'{BOOK}/promotion/epilogue.md', '后记')
    titles = [t for t, _ in chapters()] + [ep_title]
    probe_pdf = os.path.join(workdir, 'probe.pdf')
    render(body_html(toc_pages=None), probe_pdf, workdir)
    starts = find_start_pages(probe_pdf, titles)
    toc_pages = [(t, starts[t] + 2) for t in titles]

    for _ in range(3):
        body_pdf = os.path.join(workdir, 'body.pdf')
        render(body_html(toc_pages=toc_pages), body_pdf, workdir)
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


def main():
    with tempfile.TemporaryDirectory() as workdir:
        out = f'{BOOK}/AI Coding：人人都是程序员.pdf'
        build(out, workdir)
        print(f'{os.path.basename(out)} 已生成（{len(PdfReader(out).pages)} 页）')


if __name__ == '__main__':
    main()
