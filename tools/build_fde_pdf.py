#!/usr/bin/env python3
"""FDE 书 PDF 构建脚本。

产出两个版本（覆盖 fde/ 下同名文件）：
  - FDE：AI的胜负不在模型.pdf            配图版（30 张章节 SVG，正式书）
  - FDE：AI的胜负不在模型（无图版）.pdf  无图版

用法: python3 tools/build_fde_pdf.py
依赖: python3 (markdown, pypdf), 本机 Google Chrome。
封面只含读者需要的内容：书名/副书名/作者/出品方，不放章数、字数、日期等流水线信息。
封面与正文分两次渲染再合并，避免 Chrome 对首页边距的缩放干扰。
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

BOOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/fde'
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'

NAVY = '#0e2a47'

COVER_CSS = """
@page { size: A4; margin: 0; }
* { print-color-adjust: exact; -webkit-print-color-adjust: exact; }
html, body { margin: 0; padding: 0; }
.cover { position: relative; width: 210mm; height: 297mm; overflow: hidden; }
.cover svg.bg { position: absolute; top: 0; left: 0; width: 210mm; height: 297mm; }
.cover .bar { position: absolute; top: 40mm; left: 22.5mm; width: 13mm; height: 2.4mm; background: #f2a33c; }
.cover .fde { position: absolute; top: 45mm; left: 20mm; font-family: 'Hiragino Sans GB', 'PingFang SC', sans-serif; font-weight: 800; font-size: 104pt; letter-spacing: 0.01em; color: #fff; line-height: 0.95; }
.cover .en { position: absolute; top: 88mm; left: 23mm; font-family: 'Hiragino Sans GB', sans-serif; font-size: 12.5pt; letter-spacing: 0.32em; color: rgba(255,255,255,0.62); }
.cover .subtitle { position: absolute; top: 97mm; left: 22.5mm; font-family: 'Hiragino Sans GB', sans-serif; font-size: 24pt; letter-spacing: 0.06em; color: rgba(255,255,255,0.94); }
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
.chapter { page-break-before: always; }
.toc .toc-title { text-align: center; font-family: 'Hiragino Sans GB', 'PingFang SC', sans-serif; font-size: 18pt; letter-spacing: 0.6em; text-indent: 0.6em; margin: 10pt 0 22pt; color: #1c1c1c; }
.toc .row { display: flex; align-items: baseline; font-size: 10.5pt; line-height: 1.85; }
.toc .t { color: #1c1c1c; }
.toc .dots { flex: 1; margin: 0 7px; border-bottom: 1pt dotted #9aa4ae; height: 0.72em; min-width: 18px; }
.toc .pg { font-family: 'Hiragino Sans GB', sans-serif; font-size: 10.5pt; color: #333; min-width: 2.6em; text-align: right; }

/* ---------- 作者介绍页 ---------- */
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


def chapter_list():
    """按 SUMMARY 顺序取 (标题, 文件路径)。"""
    out = []
    for m in re.finditer(r'\[([^\]]+)\]\((chapters/[^)]+)\)', read(f'{BOOK}/SUMMARY.md')):
        out.append((m.group(1), os.path.join(BOOK, m.group(2))))
    return out


def to_html(md_text, base_dir, keep_images):
    if not keep_images:
        md_text = re.sub(r'!\[[^\]]*\]\([^)]*\)\s*', '', md_text)

    def resolve(m):
        alt, src = m.group(1), m.group(2)
        if src.startswith('http'):
            return m.group(0)
        abs_path = os.path.normpath(os.path.join(base_dir, src))
        return f'![{alt}](file://{abs_path})'

    if keep_images:
        md_text = re.sub(r'!\[([^\]]*)\]\(([^)]+)\)', resolve, md_text)

    return markdown.markdown(md_text, extensions=['tables', 'sane_lists'])


def _smooth_closed(points):
    """闭合 Catmull-Rom → 三次贝塞尔路径。"""
    n = len(points)
    d = f'M {points[0][0]:.1f},{points[0][1]:.1f} '
    for i in range(n):
        p0, p1, p2, p3 = (points[(i + k) % n] for k in (-1, 0, 1, 2))
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f'C {c1[0]:.1f},{c1[1]:.1f} {c2[0]:.1f},{c2[1]:.1f} {p2[0]:.1f},{p2[1]:.1f} '
    return d + 'Z'


def _blob(cx, cy, r, phase, seed, irregular=0.15, n=18):
    """等高线式不规则闭合曲线。"""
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
    """开放 Catmull-Rom 平滑曲线。"""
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
    """作战地图底图：夜色渐变 + 等高线 + 一条到山顶插旗的部署路线。"""
    contours = []
    for j, r in enumerate((20, 34, 48, 62)):
        contours.append(f'<path d="{_blob(148, 88, r, 0.9 + j * 0.5, seed=10 + j)}" '
                        f'opacity="{0.05 + j * 0.025}"/>')
    for j, r in enumerate((16, 30, 44)):
        contours.append(f'<path d="{_blob(150, 240, r, 1.6 + j * 0.7, seed=40 + j)}" '
                        f'opacity="{0.05 + j * 0.03}"/>')
    wp = [(30, 158), (72, 126), (110, 138), (148, 102), (167, 90)]
    return f"""<svg class="bg" viewBox="0 0 210 297" width="210mm" height="297mm" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#0c2135"/><stop offset="1" stop-color="#123351"/>
    </linearGradient>
  </defs>
  <rect width="210" height="297" fill="url(#bg)"/>
  <g fill="none" stroke="#ffffff" stroke-width="0.45">{''.join(contours)}</g>
  <g stroke="#ffffff" opacity="0.25" stroke-width="0.5">
    <line x1="145.5" y1="88" x2="150.5" y2="88"/><line x1="148" y1="85.5" x2="148" y2="90.5"/>
  </g>
  <circle cx="167" cy="90" r="13" fill="#f2a33c" opacity="0.12"/>
  <circle cx="167" cy="90" r="7.5" fill="#f2a33c" opacity="0.16"/>
  <path d="{_route(wp)}" fill="none" stroke="#f2a33c" stroke-width="1.5" opacity="0.95"/>
  <circle cx="30" cy="158" r="1.8" fill="none" stroke="#ffffff" stroke-width="0.8" opacity="0.85"/>
  <circle cx="110" cy="138" r="1.5" fill="#f2a33c"/>
  <line x1="167" y1="94" x2="167" y2="80.5" stroke="#ffffff" stroke-width="0.9"/>
  <path d="M 167,80.5 L 175.5,83.4 L 167,86.3 Z" fill="#f2a33c"/>
</svg>"""


def cover_html():
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><style>{COVER_CSS}</style></head>
<body>
<div class="cover">
  {_terrain_svg()}
  <div class="bar"></div>
  <div class="fde">FDE</div>
  <div class="en">FORWARD&nbsp;DEPLOYED&nbsp;ENGINEER</div>
  <div class="subtitle">AI 的胜负不在模型</div>
  <div class="author-rule"></div>
  <div class="author">施可&nbsp;&nbsp;著</div>
  <div class="imprint">水滴跃动&nbsp;&nbsp;DROPLEAP</div>
</div>
</body></html>"""


def author_html():
    """作者介绍页（第 2 页）。素材来自 workshop/20-公司公共/01-讲师介绍，实战为主、培训从简。"""
    photo = f'file://{BOOK}/images/author.jpg'
    return f"""
<div class="authorpage">
  <h1>作者介绍</h1>
  <img class="photo" src="{photo}"/>
  <p class="lead"><strong>施可</strong>，水滴跃动（Dropleap）创始人，中国科学技术大学软件工程硕士，拥有 16 年以上软件工程、产品与商业经营的跨界经历。做过工程师，担任过产品与技术负责人、公司 COO，是懂产品与经营的 AI 落地实战派——带企业把 AI 用进真实业务流程。</p>
  <p>2009 年入行，任新加坡电信 NCS 工程师，多次赴新加坡负责项目交付；回国后加入方正国际，主导大型企业级系统的实施。此后转向产品方向，先后担任同程艺龙（0780.HK）国际酒店事业部产品与技术负责人、哈啰酒店产品负责人。2022 年起任邻汇吧 COO，负责公司战略与全面经营；2026 年创立水滴跃动（Dropleap），专注企业级 AI 落地服务。</p>
  <h2>实战：把 AI 推进真实业务</h2>
  <p>过去数年，为数十家企业提供 AI 改造驻场交付，覆盖零售、制造、金融；自研 FDE 敏捷交付方法论，平均项目周期 2–4 周；作为 WorkBuddy 官方代理，已为 20 多家企业实施企业级落地。本书中的方法，全部来自这些驻场交付。以下几个数字可以直接核对：</p>
  <table>
    <tr><th>场景</th><th>结果</th></tr>
    <tr><td>工业零部件销售企业：梳理报价规则，建库存与客户流失预警</td><td>报价周期从三天到十五分钟；呆滞库存下降 25%，客户流失减少 30%</td></tr>
    <tr><td>制造企业：岗位知识库沉淀资深员工经验</td><td>新员工独立上岗时间从三个月到三天</td></tr>
    <tr><td>制造业驻场交付项目</td><td>非计划停机减少 45%</td></tr>
  </table>
  <h2>培训与著作</h2>
  <p>AI 落地培训累计 30 余场、学员 500 余人，客户包括中国电信苏州研究院、元和控股、东吴财险。此前著有《AI Coding：人人都是程序员》与《WorkBuddy：企业 AI 落地三部曲》，本书《FDE》为第三本。</p>
  <div class="contactrow">
    <p class="contact">邮箱：shike@dropleap.cn ｜ 官网：dropleap.cn ｜ 公众号：施可 ｜ GitHub：github.com/shike</p>
    <div class="qr"><img src="file://{BOOK}/images/qr-wechat.png"/><span>微信扫码加我</span></div>
  </div>
</div>"""


def body_html(keep_images, toc_pages=None):
    """toc_pages: [(标题, 页码)] 或 None（无目录页，用于第一次探测渲染）。"""
    parts = []
    parts.append(author_html())  # 第 2 页：作者介绍（封面之后、目录之前）
    if toc_pages is not None:
        rows = ''.join(
            f'<div class="row"><span class="t">{t}</span>'
            f'<span class="dots"></span><span class="pg">{p}</span></div>'
            for t, p in toc_pages)
        parts.append(f'<div class="toc"><div class="toc-title">目&nbsp;&nbsp;录</div>{rows}</div>')

    for title, path in chapter_list():
        parts.append(f'<div class="chapter">{to_html(read(path), os.path.dirname(path), keep_images)}</div>')
    parts.append(f'<div class="chapter">{to_html(read(f"{BOOK}/appendices/00-main.md"), f"{BOOK}/appendices", keep_images)}</div>')
    parts.append(f'<div class="chapter">{to_html(read(f"{BOOK}/promotion/epilogue.md"), f"{BOOK}/promotion", keep_images)}</div>')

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
    # NFKC 把康熙部首码位（⼯→工）折算回常用汉字；再剥掉空白与控制符（空格常被提取成 \x01）
    s = unicodedata.normalize('NFKC', s)
    return re.sub(r'[\s\x00-\x1f\x7f]+', '', s)


def entry_titles():
    titles = [t for t, _ in chapter_list()]
    titles += ['附录', '尾声']
    return titles


def find_start_pages(pdf_path, titles):
    """找每个标题在 PDF 中的起始页（页面文本以标题开头）。"""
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


def build(keep_images, out_pdf, workdir):
    cover_pdf = os.path.join(workdir, 'cover.pdf')
    render(cover_html(), cover_pdf, workdir)

    titles = entry_titles()
    # 第一遍：无目录渲染，探测各章起始页（目录固定占 1 页，最终页码 = 探测页 + 2）
    probe_pdf = os.path.join(workdir, 'probe.pdf')
    render(body_html(keep_images, toc_pages=None), probe_pdf, workdir)
    starts = find_start_pages(probe_pdf, titles)
    toc_pages = [(t, starts[t] + 2) for t in titles]

    # 第二遍：带目录渲染 + 合并封面，并校验页码与目录一致
    for _ in range(3):
        body_pdf = os.path.join(workdir, 'body.pdf')
        render(body_html(keep_images, toc_pages=toc_pages), body_pdf, workdir)
        writer = PdfWriter()
        for src in (cover_pdf, body_pdf):
            for page in PdfReader(src).pages:
                writer.add_page(page)
        with open(out_pdf, 'wb') as f:
            writer.write(f)
        actual = find_start_pages(out_pdf, titles)
        if all(actual[t] == p for t, p in toc_pages):
            return
        toc_pages = [(t, actual[t]) for t in titles]  # 页码有偏差时用实测值重排一次
    raise RuntimeError('目录页码校验未收敛')


def main():
    with tempfile.TemporaryDirectory() as workdir:
        build(keep_images=False, out_pdf=f'{BOOK}/FDE：AI的胜负不在模型（无图版）.pdf', workdir=workdir)
        print('无图版已生成')
        build(keep_images=True, out_pdf=f'{BOOK}/FDE：AI的胜负不在模型.pdf', workdir=workdir)
        print('配图版已生成')


if __name__ == '__main__':
    main()
