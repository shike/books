#!/usr/bin/env python3
"""《WorkBuddy：企业 AI 落地三部曲》三卷（薄配置层；公共逻辑见 bookbuild_common.py）。"""
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bookbuild_common import (BODY_CSS, author_html, find_start_pages, h1_title,
                              read, render, terrain_svg, to_html, toc_html,
                              two_pass_build)

BOOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/workbuddy'
COVER_CSS = """

@page { size: A4; margin: 0; }
* { print-color-adjust: exact; -webkit-print-color-adjust: exact; }
html, body { margin: 0; padding: 0; }
.cover { position: relative; width: 210mm; height: 297mm; overflow: hidden; }
.cover svg.bg { position: absolute; top: 0; left: 0; width: 210mm; height: 297mm; }
.cover .bar { position: absolute; top: 38mm; left: 22.5mm; width: 13mm; height: 2.4mm; background: #f2a33c; }
.cover .fde { position: absolute; top: 43mm; left: 20mm; font-family: 'Hiragino Sans GB', 'PingFang SC', sans-serif; font-weight: 800; font-size: 52pt; letter-spacing: 0.01em; color: #fff; line-height: 1.05; }
.cover .series { position: absolute; top: 88mm; left: 23mm; font-family: 'Hiragino Sans GB', sans-serif; font-size: 13pt; letter-spacing: 0.26em; color: rgba(255,255,255,0.66); }
.cover .subtitle { position: absolute; top: 97mm; left: 22.5mm; font-family: 'Hiragino Sans GB', sans-serif; font-size: 21pt; letter-spacing: 0.06em; color: rgba(255,255,255,0.94); }
.cover .vol { position: absolute; top: 112mm; left: 23mm; font-family: 'Hiragino Sans GB', sans-serif; font-size: 14pt; letter-spacing: 0.14em; color: #f2a33c; }
.cover .author-rule { position: absolute; top: 243mm; left: 22.5mm; width: 13mm; height: 2mm; background: #f2a33c; }
.cover .author { position: absolute; top: 249mm; left: 22.5mm; font-size: 15.5pt; color: rgba(255,255,255,0.92); letter-spacing: 0.12em; }
.cover .imprint { position: absolute; bottom: 14mm; left: 23mm; font-family: 'Hiragino Sans GB', sans-serif; font-size: 9.5pt; letter-spacing: 0.30em; color: rgba(255,255,255,0.45); }
"""

def _terrain():
    return terrain_svg(
        clusters=[(160, 86, [20, 34, 48], 0.9, 70), (58, 250, [16, 30, 44], 1.6, 90)],
        route_wp=[(26, 168), (76, 132), (118, 148), (160, 92), (172, 82)],
        start=(26, 168), flags=[(76, 132), (118, 148), (160, 92)])

def cover_html(vol_no, vol_sub):
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><style>{COVER_CSS}</style></head>
<body>
<div class="cover">
  {_terrain()}
  <div class="bar"></div>
  <div class="fde">WorkBuddy<br/>企业 AI 落地三部曲</div>
  <div class="series">WORKBUDDY&nbsp;·&nbsp;FOR&nbsp;MANAGERS</div>
  <div class="subtitle">给管理者的桌面 AI 实战书</div>
  <div class="vol">{vol_no} · {vol_sub}</div>
  <div class="author-rule"></div>
  <div class="author">施可&nbsp;&nbsp;著</div>
  <div class="imprint">水滴跃动&nbsp;&nbsp;DROPLEAP</div>
</div>
</body></html>"""


VOLS = [
    ('第一卷', '自己先用明白'),
    ('第二卷', '团队跟上来'),
    ('第三卷', '组织换过来'),
]
APPENDIX_LETTERS = ['A', 'B', 'C', 'D', 'E', 'F']

_PHOTO = BOOK + '/images/author.jpg'
_QR = BOOK + '/images/qr-wechat.png'
_AUTHOR_INTRO = [
    '<strong>施可</strong>，水滴跃动（Dropleap）创始人，中国科学技术大学软件工程硕士，拥有 16 年以上软件工程、产品与商业经营的跨界经历。做过工程师，担任过产品与技术负责人、公司 COO，是懂产品与经营的 AI 落地实战派——带企业把 AI 用进真实业务流程。',
    '2009 年入行，任新加坡电信 NCS 工程师，多次赴新加坡负责项目交付；回国后加入方正国际，主导大型企业级系统的实施。此后转向产品方向，先后担任同程艺龙（0780.HK）国际酒店事业部产品与技术负责人、哈啰酒店产品负责人。2022 年起任邻汇吧 COO，负责公司战略与全面经营；2026 年创立水滴跃动（Dropleap），专注企业级 AI 落地服务。',
]
_AUTHOR_TABLE = (
    '<table><tr><th>场景</th><th>结果</th></tr>'
    '<tr><td>工业零部件销售企业：梳理报价规则，建库存与客户流失预警</td>'
    '<td>报价周期从三天到十五分钟；呆滞库存下降 25%，客户流失减少 30%</td></tr>'
    '<tr><td>制造企业：岗位知识库沉淀资深员工经验</td><td>新员工独立上岗时间从三个月到三天</td></tr>'
    '<tr><td>制造业驻场交付项目</td><td>非计划停机减少 45%</td></tr></table>')
_AUTHOR_TRAINING = ('AI 落地培训累计 30 余场、学员 500 余人，客户包括中国电信苏州研究院、元和控股、东吴财险。'
                    '此前著有《AI Coding：人人都是程序员》与《FDE：AI 的胜负不在模型》，本书《WorkBuddy：企业 AI 落地三部曲》为第三本。')


def _one_file(directory, prefix):
    cands = [f for f in os.listdir(directory) if f.startswith(prefix + '-') and f.endswith('.md')]
    assert len(cands) == 1, (directory, prefix, cands)
    return os.path.join(directory, cands[0])


def vol_chapters(vol_no):
    chdir = BOOK + '/' + vol_no + '/chapters'
    return [(h1_title(os.path.join(chdir, f)), os.path.join(chdir, f))
            for f in sorted(os.listdir(chdir)) if f.endswith('.md')]


def vol_appendices(vol_no):
    adir = BOOK + '/' + vol_no + '/appendices'
    return [(h1_title(_one_file(adir, L)), _one_file(adir, L)) for L in APPENDIX_LETTERS]


def body_html(vol_no, toc_pages=None):
    parts = [author_html('workbuddy', _PHOTO, _QR, _AUTHOR_INTRO, _AUTHOR_TABLE, _AUTHOR_TRAINING)]
    if toc_pages is not None:
        parts.append(toc_html(toc_pages))
    parts.append('<div class="chapter">' + to_html(read(BOOK + '/' + vol_no + '/序.md'), BOOK + '/' + vol_no, BOOK) + '</div>')
    for _, path in vol_chapters(vol_no):
        parts.append('<div class="chapter">' + to_html(read(path), os.path.dirname(path), BOOK) + '</div>')
    for _, path in vol_appendices(vol_no):
        parts.append('<div class="chapter">' + to_html(read(path), os.path.dirname(path), BOOK) + '</div>')
    return ('<!DOCTYPE html>\n<html lang="zh-CN"><head><meta charset="utf-8"><style>'
            + BODY_CSS + '</style></head>\n<body>' + ''.join(parts) + '</body></html>')


def build_volume(vol_no, vol_sub, out_pdf, workdir):
    cover_pdf = os.path.join(workdir, 'cover_' + vol_no + '.pdf')
    render(cover_html(vol_no, vol_sub), cover_pdf, workdir)

    xu_title = h1_title(BOOK + '/' + vol_no + '/序.md', '序')
    titles = [xu_title] + [t for t, _ in vol_chapters(vol_no)] + [t for t, _ in vol_appendices(vol_no)]

    probe_pdf = os.path.join(workdir, 'probe_' + vol_no + '.pdf')
    render(body_html(vol_no, None), probe_pdf, workdir)
    starts = find_start_pages(probe_pdf, titles)
    toc_pages = [(t, starts[t] + 2) for t in titles]

    for _ in range(3):
        body_pdf = os.path.join(workdir, 'body_' + vol_no + '.pdf')
        render(body_html(vol_no, toc_pages), body_pdf, workdir)
        from pypdf import PdfReader, PdfWriter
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
    raise RuntimeError(vol_no + ' 目录页码校验未收敛')


def main():
    with tempfile.TemporaryDirectory() as workdir:
        from pypdf import PdfReader
        for vol_no, vol_sub in VOLS:
            out = BOOK + '/WorkBuddy：企业AI落地三部曲（' + vol_no + '）.pdf'
            build_volume(vol_no, vol_sub, out, workdir)
            print(os.path.basename(out) + ' 已生成（%d 页）' % len(PdfReader(out).pages))


if __name__ == '__main__':
    main()
