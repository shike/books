#!/usr/bin/env python3
"""《FDE：AI的胜负不在模型》（薄配置层；公共逻辑见 bookbuild_common.py）。"""
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bookbuild_common import (BODY_CSS, author_html, find_start_pages, h1_title,
                              read, render, terrain_svg, to_html, toc_html,
                              two_pass_build)

BOOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/fde'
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

def _terrain():
    return terrain_svg(
        clusters=[(148, 88, [20, 34, 48, 62], 0.9, 10), (150, 240, [16, 30, 44], 1.6, 40)],
        route_wp=[(30, 158), (72, 126), (110, 138), (148, 102), (167, 90)],
        start=(30, 158), dot_nodes=[(110, 138)], flags=[(167, 90)],
        halos=[(167, 90, 13, 7.5)], crosshairs=[(148, 88)])

def cover_html():
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><style>{COVER_CSS}</style></head>
<body>
<div class="cover">
  {_terrain()}
  <div class="bar"></div>
  <div class="fde">FDE</div>
  <div class="en">FORWARD&nbsp;DEPLOYED&nbsp;ENGINEER</div>
  <div class="subtitle">AI 的胜负不在模型</div>
  <div class="author-rule"></div>
  <div class="author">施可&nbsp;&nbsp;著</div>
  <div class="imprint">水滴跃动&nbsp;&nbsp;DROPLEAP</div>
</div>
</body></html>"""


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
                    '此前著有《AI Coding：人人都是程序员》与《WorkBuddy：企业 AI 落地三部曲》，本书《FDE》为第三本。')


def chapter_list():
    """按 SUMMARY 顺序取 (标题, 文件路径)。"""
    out = []
    for m in re.finditer(r'\[([^\]]+)\]\((chapters/[^)]+)\)', read(BOOK + '/SUMMARY.md')):
        out.append((m.group(1), os.path.join(BOOK, m.group(2))))
    return out


def body_html(toc_pages=None):
    parts = [author_html('fde', _PHOTO, _QR, _AUTHOR_INTRO, _AUTHOR_TABLE, _AUTHOR_TRAINING)]
    if toc_pages is not None:
        parts.append(toc_html(toc_pages))
    for _, path in chapter_list():
        parts.append('<div class="chapter">' + to_html(read(path), os.path.dirname(path), BOOK) + '</div>')
    parts.append('<div class="chapter">' + to_html(read(BOOK + '/appendices/00-main.md'), BOOK + '/appendices', BOOK) + '</div>')
    parts.append('<div class="chapter">' + to_html(read(BOOK + '/promotion/epilogue.md'), BOOK + '/promotion', BOOK) + '</div>')
    return ('<!DOCTYPE html>\n<html lang="zh-CN"><head><meta charset="utf-8"><style>'
            + BODY_CSS + '</style></head>\n<body>' + ''.join(parts) + '</body></html>')


def main():
    with tempfile.TemporaryDirectory() as workdir:
        titles = [t for t, _ in chapter_list()] + ['附录', '尾声']
        out = BOOK + '/FDE：AI的胜负不在模型.pdf'
        two_pass_build(out, workdir, cover_html, body_html, titles)
        from pypdf import PdfReader
        print(os.path.basename(out) + ' 已生成（%d 页）' % len(PdfReader(out).pages))


if __name__ == '__main__':
    main()
