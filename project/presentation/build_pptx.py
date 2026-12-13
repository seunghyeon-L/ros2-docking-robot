#!/usr/bin/env python3
"""결과발표 슬라이드(.pptx)를 과목 양식(5장, 16:9)에 채워 만든다.

내용 출처: project/presentation/슬라이드_초안.md (칸마다 넣을 문장, 그림 배치, 발표자 메모)
그림: project/presentation/figs/*.png, project/learning/results/success_rates.png,
      project/sw/figs/membership.png

사용법 (저장소 루트에서):
    python project/presentation/build_pptx.py --template "<양식.pptx>" --out "submit/결과발표_초안.pptx"
    (부록 슬라이드를 빼려면 --no-appendix)

지키는 것
- 양식 파일은 개인정보가 있어 저장소에 넣지 않는다. 경로는 인자로만 받는다.
- 표지의 팀명, 학과·학번, 이름은 submit/제출정보.json(저장소에 없음)에 있으면 채우고, 없으면 비워 둔다. 지도교수 칸은 양식 그대로 둔다.
- 실제 사진은 submit/사진/(저장소에 없음)에서 찾아 넣는다. 없으면 빈칸으로 둔다.
- 실물 결과는 project/experiments/real_1214/결과_실물도킹.md의 값만 쓴다. 시뮬레이션 숫자에는 "2D 시뮬레이션"을 붙인다.
- 글자 크기는 칸 크기에 맞춰 고른다(맑은 고딕 글자 폭으로 줄 수를 추정, PowerPoint 줄 높이 = 글자 크기 x 1.2).
  추정이 칸을 넘으면 WARNING을 찍는다. 만든 뒤 PowerPoint에서 한 번 열어 확인한다.

필요: python-pptx, Pillow
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from pathlib import Path

from lxml import etree
from PIL import Image, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt

import sim_numbers as N2D   # 2D 시뮬레이션 숫자를 결과 파일에서 읽음

LAYOUT_OLD, LAYOUT_NEW = N2D.layout("C_old"), N2D.layout("C_sim")   # 실물 실험과 같은 물건 배치 (2D)

REPO = Path(__file__).resolve().parents[2]
FIGS = REPO / "project" / "presentation" / "figs"
RESULTS = REPO / "project" / "learning" / "results"
SW_FIGS = REPO / "project" / "sw" / "figs"

FONT = "맑은 고딕"   # 양식 테마의 한글 글꼴. 어느 Windows에나 있어 글자 폭이 바뀌지 않는다.
MONO = "Consolas"
BLUE = "0000CC"      # 양식의 제목 파랑(양식이 쓰는 곳에만)
HEAD = "111111"      # 본문 소제목: 단색
NAVY = "00002F"      # 양식의 칸 제목 남색
TEXT = "333333"      # 양식의 본문 회색
GRAY = "595959"
RED = "C00000"
LH = 1.2             # PowerPoint 줄 높이 / 글자 크기 (맑은 고딕, 줄 간격 100%에서 실측)
WARN: list[str] = []
INFO: dict = {}
PHOTOS = REPO / "submit" / "사진"


def photo(*names):
    """앞에서부터 있는 사진을 고른다. 없으면 None."""
    for n in names:
        for ext in (".jpg", ".jpeg", ".png", ".webp"):
            if (PHOTOS / (n + ext)).is_file():
                return PHOTOS / (n + ext)
    return None


def emu(inch: float) -> Emu:
    return Emu(int(round(inch * 914400)))


def inch(e) -> float:
    return int(e) / 914400


# ---------------------------------------------------------------- 글자 폭 추정
class Measure:
    def __init__(self):
        self.fonts = {}
        cands = {
            "r": [r"C:\Windows\Fonts\malgun.ttf", "/mnt/c/Windows/Fonts/malgun.ttf"],
            "b": [r"C:\Windows\Fonts\malgunbd.ttf", "/mnt/c/Windows/Fonts/malgunbd.ttf"],
            "m": [r"C:\Windows\Fonts\consola.ttf", "/mnt/c/Windows/Fonts/consola.ttf"],
        }
        for k, paths in cands.items():
            for p in paths:
                if Path(p).exists():
                    self.fonts[k] = ImageFont.truetype(p, 1000)
                    break
        if not self.fonts:
            print("참고: 맑은 고딕 파일을 못 찾아 글자 폭을 어림값으로 쓴다.", file=sys.stderr)

    def width(self, text: str, size: float, bold=False, mono=False) -> float:
        key = "m" if mono else ("b" if bold else "r")
        f = self.fonts.get(key) or self.fonts.get("r")
        if f is not None:
            return f.getlength(text) * size / 1000 * 1.03
        return sum(1.0 if ord(c) > 0x2E80 else 0.58 for c in text) * size

    def lines(self, runs, size: float, avail: float) -> int:
        """runs = [(text, style)] 를 폭 avail(pt)에 단어 단위로 접었을 때 줄 수."""
        n, cur = 1, 0.0
        for text, st in runs:
            b, m = st.get("b", False), st.get("mono", False)
            for k, seg in enumerate(text.split("\n")):
                if k:
                    n, cur = n + 1, 0.0
                for tok in re.findall(r"\S+|\s+", seg):
                    tw = self.width(tok, size, b, m)
                    if tok.isspace():
                        cur += tw
                        continue
                    if cur + tw <= avail:
                        cur += tw
                        continue
                    if cur > 0:
                        n, cur = n + 1, 0.0
                    if tw <= avail:
                        cur = tw
                        continue
                    for ch in tok:   # 칸보다 긴 낱말은 글자 단위로 끊긴다
                        cw = self.width(ch, size, b, m)
                        if cur + cw > avail and cur > 0:
                            n, cur = n + 1, 0.0
                        cur += cw
        return n


M = Measure()


# ---------------------------------------------------------------- 문단 정의
class Para:
    """문단 하나. runs = [(text, style)], style 키: b(굵게), color, mono, i."""

    INDENT = {"dot": 0.24, "dash": 0.17, "num": 0.27, "sq": 0.17, None: 0.0}

    def __init__(self, *runs, role="body", bullet=None, sb=0.0, align=None,
                 color=None, bold=False, ls=1.0, bullet_color=None, level_indent=None):
        self.runs = []
        for r in runs:
            if isinstance(r, tuple):
                t, st = r
                st = dict(st)
            else:
                t, st = r, {}
            st.setdefault("b", bold)
            if color and "color" not in st:
                st["color"] = color
            self.runs.append((t, st))
        self.role, self.bullet, self.sb, self.align, self.ls = role, bullet, sb, align, ls
        self.bullet_color = bullet_color
        self.indent = self.INDENT[bullet] if level_indent is None else level_indent

    def height(self, sizes, avail_in) -> float:
        size = sizes[self.role]
        avail = (avail_in - self.indent) * 72
        n = M.lines(self.runs, size, avail)
        return n * size * LH * self.ls + self.sb


def B(t, **kw):
    return (t, dict(b=True, **kw))


def C(t, **kw):    # 코드(경로·토픽)
    return (t, dict(mono=True, **kw))


def H(text, **kw):      # 소제목 (양식의 ● 파랑 제목)
    kw.setdefault("sb", 4)
    return Para((text, {"b": True, "color": HEAD}), role="head", bullet="dot",
                bullet_color=HEAD, **kw)


def D(*runs, **kw):     # "-" 글머리 본문
    return Para(*runs, role=kw.pop("role", "body"), bullet="dash", **kw)


def N(*runs, **kw):     # 번호 글머리
    return Para(*runs, role=kw.pop("role", "body"), bullet="num", **kw)


def T(*runs, **kw):     # 글머리 없는 문단
    return Para(*runs, role=kw.pop("role", "body"), **kw)


def size_map(body, head_delta=2.0, small_delta=1.5, small_min=10.0, extra=None):
    m = {"body": body, "head": body + head_delta, "small": max(small_min, body - small_delta),
         "code": max(10.0, body - 2.0)}
    if extra:
        m.update(extra(body))
    return m


def fit_sizes(paras, w_in, h_in, sizes_for, start, stop, step=0.5, label=""):
    """가장 큰 본문 크기를 골라 (sizes, 추정 높이 in) 를 돌려준다."""
    s = start
    best = None
    while s >= stop - 1e-6:
        sizes = sizes_for(s)
        h = sum(p.height(sizes, w_in) for p in paras) / 72
        if h <= h_in:
            return sizes, h
        best = (sizes, h)
        s -= step
    WARN.append(f"{label}: 최소 크기에서도 넘침 (추정 {best[1]:.2f} in > 칸 {h_in:.2f} in)")
    return best


# ---------------------------------------------------------------- XML 쓰기
def _set_rpr(rPr, size, st, default_color):
    rPr.set("lang", "ko-KR")
    rPr.set("altLang", "en-US")
    rPr.set("sz", str(int(round(size * 100))))
    rPr.set("b", "1" if st.get("b") else "0")
    if st.get("i"):
        rPr.set("i", "1")
    rPr.set("dirty", "0")
    fill = etree.SubElement(rPr, qn("a:solidFill"))
    etree.SubElement(fill, qn("a:srgbClr"), val=st.get("color", default_color))
    face = MONO if st.get("mono") else FONT
    etree.SubElement(rPr, qn("a:latin"), typeface=face)
    etree.SubElement(rPr, qn("a:ea"), typeface=FONT)
    etree.SubElement(rPr, qn("a:cs"), typeface=face)


def write_paras(txBody, paras, sizes, default_color=TEXT):
    for p in txBody.findall(qn("a:p")):
        txBody.remove(p)
    for spec in paras:
        size = sizes[spec.role]
        p = etree.SubElement(txBody, qn("a:p"))
        pPr = etree.SubElement(p, qn("a:pPr"))
        if spec.indent:
            pPr.set("marL", str(int(emu(spec.indent))))
            pPr.set("indent", str(-int(emu(spec.indent))))
        else:
            pPr.set("marL", "0")
            pPr.set("indent", "0")
        pPr.set("algn", {"c": "ctr", "r": "r"}.get(spec.align, "l"))
        # 한글을 낱말(띄어쓰기) 단위로 줄바꿈 (없으면 PowerPoint가 '데이|터'처럼 글자 중간에서 끊는다)
        pPr.set("latinLnBrk", "0")
        ln = etree.SubElement(pPr, qn("a:lnSpc"))
        etree.SubElement(ln, qn("a:spcPct"), val=str(int(spec.ls * 100000)))
        sb = etree.SubElement(pPr, qn("a:spcBef"))
        etree.SubElement(sb, qn("a:spcPts"), val=str(int(round(spec.sb * 100))))
        sa = etree.SubElement(pPr, qn("a:spcAft"))
        etree.SubElement(sa, qn("a:spcPts"), val="0")
        if spec.bullet:
            if spec.bullet_color:
                bc = etree.SubElement(pPr, qn("a:buClr"))
                etree.SubElement(bc, qn("a:srgbClr"), val=spec.bullet_color)
            if spec.bullet == "dot":
                etree.SubElement(pPr, qn("a:buSzPct"), val="80000")
                etree.SubElement(pPr, qn("a:buFont"), typeface="Wingdings", pitchFamily="2", charset="2")
                etree.SubElement(pPr, qn("a:buChar"), char="l")
            elif spec.bullet == "num":
                etree.SubElement(pPr, qn("a:buFont"), typeface="+mj-lt")
                etree.SubElement(pPr, qn("a:buAutoNum"), type="arabicPeriod")
            elif spec.bullet == "sq":
                etree.SubElement(pPr, qn("a:buFont"), typeface="Wingdings", pitchFamily="2", charset="2")
                etree.SubElement(pPr, qn("a:buChar"), char="§")
            else:
                etree.SubElement(pPr, qn("a:buFont"), typeface=FONT)
                etree.SubElement(pPr, qn("a:buChar"), char="-")
        else:
            etree.SubElement(pPr, qn("a:buNone"))
        for text, st in spec.runs:
            for k, seg in enumerate(text.split("\n")):
                if k:
                    br = etree.SubElement(p, qn("a:br"))
                    _set_rpr(etree.SubElement(br, qn("a:rPr")), size, st, default_color)
                if not seg:
                    continue
                r = etree.SubElement(p, qn("a:r"))
                _set_rpr(etree.SubElement(r, qn("a:rPr")), size, st, default_color)
                t = etree.SubElement(r, qn("a:t"))
                t.text = seg
        end = etree.SubElement(p, qn("a:endParaRPr"), lang="ko-KR", altLang="en-US",
                               sz=str(int(round(size * 100))), dirty="0")
        etree.SubElement(end, qn("a:latin"), typeface=FONT)
        etree.SubElement(end, qn("a:ea"), typeface=FONT)


MARG = (0.08, 0.05, 0.08, 0.05)   # 글상자 안쪽 여백 (왼, 위, 오른, 아래) in


def setup_box(shape, x, y, w, h, marg=MARG, anchor=MSO_ANCHOR.TOP):
    shape.left, shape.top, shape.width, shape.height = emu(x), emu(y), emu(w), emu(h)
    tf = shape.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left, tf.margin_top, tf.margin_right, tf.margin_bottom = (emu(m) for m in marg)
    tf.vertical_anchor = anchor
    return tf


def fill_box(shape, x, y, w, h, paras, sizes_for, start, stop, label, marg=MARG,
             anchor=MSO_ANCHOR.TOP, color=TEXT):
    tf = setup_box(shape, x, y, w, h, marg, anchor)
    sizes, est = fit_sizes(paras, w - marg[0] - marg[2], h - marg[1] - marg[3],
                           sizes_for, start, stop, label=label)
    write_paras(tf._txBody, paras, sizes, color)
    return sizes, est + marg[1] + marg[3]


def add_box(slide, x, y, w, h, paras, sizes_for, start, stop, label, name=None, **kw):
    shape = slide.shapes.add_textbox(emu(x), emu(y), emu(w), emu(h))
    if name:
        shape.name = name
    sizes, used = fill_box(shape, x, y, w, h, paras, sizes_for, start, stop, label, **kw)
    return shape, sizes, used


def remove_shape(shape):
    el = shape._element
    el.getparent().remove(el)


def find(slide, name, text_part=None):
    for sh in slide.shapes:
        if sh.name == name and (text_part is None or (sh.has_text_frame and text_part in sh.text_frame.text)):
            return sh
    raise KeyError(f"양식에서 '{name}' ({text_part}) 를 찾지 못함 — 양식이 바뀌었는지 확인")


def remove_guides(slide, *phrases):
    """양식의 빨간 안내 글상자('~작성')를 지운다."""
    for sh in list(slide.shapes):
        if sh.has_text_frame and any(ph in sh.text_frame.text for ph in phrases):
            remove_shape(sh)


# ---------------------------------------------------------------- 그림
def add_picture_fit(slide, path: Path, x, y, w, h, crop=None, valign="top", halign="center"):
    """그림을 (x,y,w,h) 칸 안에 비율을 지켜 넣는다. crop = (l,t,r,b) 비율."""
    if not path.exists():
        raise FileNotFoundError(path)
    pw, ph = Image.open(path).size
    if crop:
        l, t, r, b = crop
        pw, ph = pw * (1 - l - r), ph * (1 - t - b)
    ar = pw / ph
    if w / h > ar:
        ph_in, pw_in = h, h * ar
    else:
        pw_in, ph_in = w, w / ar
    px = x + {"center": (w - pw_in) / 2, "left": 0, "right": w - pw_in}[halign]
    py = y + {"top": 0, "middle": (h - ph_in) / 2, "bottom": h - ph_in}[valign]
    pic = slide.shapes.add_picture(str(path), emu(px), emu(py), emu(pw_in), emu(ph_in))
    if crop:
        pic.crop_left, pic.crop_top, pic.crop_right, pic.crop_bottom = crop
    return px, py, pw_in, ph_in


def add_slot(slide, x, y, w, h, paras, sizes_for, start, stop, label):
    """실물 결과·사진처럼 아직 없는 내용을 위한 점선 빈칸."""
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, emu(x), emu(y), emu(w), emu(h))
    sh.name = "빈칸: " + label
    sh.fill.solid()
    sh.fill.fore_color.rgb = RGBColor.from_string("F5F5F5")
    sh.line.color.rgb = RGBColor.from_string(RED)
    sh.line.width = Pt(1.25)
    sh.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    sh.shadow.inherit = False
    fill_box(sh, x, y, w, h, paras, sizes_for, start, stop, label,
             marg=(0.06, 0.04, 0.06, 0.04), anchor=MSO_ANCHOR.MIDDLE)
    return sh


# ---------------------------------------------------------------- 표
def _cell_border_fill(tc, fill=None, line="000000", w_pt=0.75, marg=(0.05, 0.03, 0.05, 0.03),
                      anchor="ctr"):
    tcPr = tc.get_or_add_tcPr()
    for child in list(tcPr):
        tcPr.remove(child)
    tcPr.set("marL", str(int(emu(marg[0]))))
    tcPr.set("marT", str(int(emu(marg[1]))))
    tcPr.set("marR", str(int(emu(marg[2]))))
    tcPr.set("marB", str(int(emu(marg[3]))))
    tcPr.set("anchor", anchor)
    for side in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
        ln = etree.SubElement(tcPr, qn(side), w=str(int(Pt(w_pt))), cap="flat", cmpd="sng", algn="ctr")
        sf = etree.SubElement(ln, qn("a:solidFill"))
        etree.SubElement(sf, qn("a:srgbClr"), val=line)
        etree.SubElement(ln, qn("a:prstDash"), val="solid")
    if fill:
        sf = etree.SubElement(tcPr, qn("a:solidFill"))
        etree.SubElement(sf, qn("a:srgbClr"), val=fill)
    else:
        etree.SubElement(tcPr, qn("a:noFill"))


TBL_MARG = (0.05, 0.03, 0.05, 0.03)


def table_heights(rows, col_w, sizes, marg=TBL_MARG):
    hs = []
    for row in rows:
        h = 0.0
        for paras, w in zip(row, col_w):
            ph = sum(p.height(sizes, w - marg[0] - marg[2]) for p in paras) / 72
            h = max(h, ph + marg[1] + marg[3])
        hs.append(h + 0.01)
    return hs


def add_table(slide, x, y, col_w, rows, sizes_for, start, stop, max_h, label,
              header_fill="F2F2F2", first_col_fill=None, name=None, marg=TBL_MARG):
    """rows: [[ [Para,...] per cell ] per row]. 첫 줄은 머리글."""
    s = start
    while True:
        sizes = sizes_for(s)
        hs = table_heights(rows, col_w, sizes, marg)
        if sum(hs) <= max_h or s - 0.5 < stop - 1e-6:
            break
        s -= 0.5
    if sum(hs) > max_h:
        WARN.append(f"{label}: 표가 칸을 넘침 (추정 {sum(hs):.2f} in > {max_h:.2f} in)")
    gf = slide.shapes.add_table(len(rows), len(col_w), emu(x), emu(y), emu(sum(col_w)), emu(sum(hs)))
    if name:
        gf.name = name
    tbl = gf.table
    tblPr = tbl._tbl.tblPr
    for child in list(tblPr):
        tblPr.remove(child)
    for attr in ("firstRow", "bandRow"):
        if attr in tblPr.attrib:
            del tblPr.attrib[attr]
    for i, w in enumerate(col_w):
        tbl.columns[i].width = emu(w)
    for r, (row, h) in enumerate(zip(rows, hs)):
        tbl.rows[r].height = emu(h)
        for c, paras in enumerate(row):
            cell = tbl.cell(r, c)
            fill = header_fill if r == 0 else (first_col_fill if c == 0 else None)
            _cell_border_fill(cell._tc, fill=fill, marg=marg)
            write_paras(cell._tc.txBody, paras, sizes, "000000")
    return gf, sizes, sum(hs)


# ---------------------------------------------------------------- 슬라이드 공통
def set_notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text.strip()


def clone_shape(src_shape, dst_slide):
    el = copy.deepcopy(src_shape._element)
    dst_slide.shapes._spTree.append(el)
    return dst_slide.shapes[-1]


def new_appendix_slide(prs, header_src, title_src, title):
    slide = prs.slides.add_slide(prs.slides[1].slide_layout)
    for ph in list(slide.placeholders):
        remove_shape(ph)
    clone_shape(header_src, slide)
    t = clone_shape(title_src, slide)
    t.name = "부록 제목"
    tf = setup_box(t, 0.15, 0.42, 12.9, 0.62, marg=(0.1, 0.03, 0.1, 0.03), anchor=MSO_ANCHOR.MIDDLE)
    tf.word_wrap = False
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT
    runs = p.runs
    runs[0].text = title
    runs[0].font.size = Pt(24)
    for r in runs[1:]:
        r._r.getparent().remove(r._r)
    return slide


# ================================================================ 슬라이드 1
def slide1(s):
    remove_guides(s, "작성")
    # 제목
    t = find(s, "TextBox 10", "제목")
    p = t.text_frame.paragraphs[0]
    runs = p.runs
    title = "ROS 2 기반 모방학습 데이터 루프를 이용한 자율 도킹 로봇"
    runs[0].text = title
    for r in runs[1:]:
        r._r.getparent().remove(r._r)
    tf = setup_box(t, 0.12, 0.58, 5.95, 1.25, anchor=MSO_ANCHOR.MIDDLE)
    size = 24
    while size > 16 and M.lines([(title, {"b": True})], size, (5.95 - 0.16) * 72) > 2:
        size -= 1
    runs[0].font.size = Pt(size)

    # 표지 표: 제출일만 채운다. 팀명·학과·학번·이름은 비워 둔다.
    tbl = [sh for sh in s.shapes if sh.has_table][0].table
    date_cell = tbl.cell(7, 1)
    assert "년" in date_cell.text and "월" in date_cell.text, "표지 표의 제출일 칸 위치가 다름"
    druns = date_cell.text_frame.paragraphs[0].runs
    druns[0].text = "2026"
    druns[1].text = "년 "
    druns[2].text = "12"
    druns[3].text = "월 14일"
    for r in druns[4:]:
        r._r.getparent().remove(r._r)
    people = [m for m in INFO.get("팀원", []) if m.get("성명")]
    lines = {2: INFO.get("팀명") or ""}
    for k, m in enumerate(people[:3]):
        lines[3 + k] = " ".join(v for v in (m.get("학과"), str(m.get("학번학년") or "").split("/")[0].strip(), m["성명"]) if v)
    for row, v in lines.items():
        if v:
            c = tbl.cell(row, 1)
            q = c.text_frame.paragraphs[0]
            if q.runs:
                q.runs[0].text = v
            else:
                rr = q.add_run()
                rr.text = v
                rr.font.size = Pt(13)

    # 오른쪽 큰 칸 (다섯 묶음)
    box = find(s, "직사각형 17")
    paras = [
        H("개발 목적 및 의의", sb=0),
        D("로봇이 스스로 충전대에 붙는 ", B("마지막 1 m 도킹"), "을 2D 라이다만으로 해결"),
        D("규칙으로 다 적기 어려운 상황(충전대 주변이 어지러움)을 ", B("데이터로 배워"), " 대응할 수 있는지 확인"),
        H("독창성(차별성)"),
        D("같은 문제를 ", B("사람이 쓴 규칙(V자 인식 + 퍼지 규칙 15개)"), "과 ",
          B("데이터로 배운 정책(라이다 → 신경망)"), "으로 풀어 같은 조건에서 비교"),
        D("정책이 직접 지나간 장면에 정답을 붙여 다시 배우는 ", B("데이터 루프"),
          "(DAgger 방식). 실물에서 사람이 키보드로 고치는 기능은 만들었으나 아직 못 써 봄"),
        D("저가 구성: Raspberry Pi 5 + ESP32(micro-ROS: 작은 보드를 ROS 2에 잇는 도구), 라이다 1개, 전자부품 없는 폼보드 충전대"),
        H("주요 기능"),
        N("ESP32(FreeRTOS): 바퀴 속도 PI 100 Hz, 명령이 0.2 s 끊기면 스스로 정지하도록 설계, 엔코더·기울기·접점 읽기"),
        N("Pi 5(ROS 2 Jazzy): 라이다 → [퍼지 또는 학습 정책] → twist_mux(사람 명령을 자동 명령보다 우선) → micro-ROS → ESP32"),
        N("2D 시뮬레이터: 선생 시연 → 정책 A(행동 복제 BC: 시연을 그대로 따라 배움) → 자동 선생 교정(4회차) → C_sim. "
          "실물용: A + 사람 키보드 개입 → C_real(프로그램만 준비)"),
        H("주요 결과"),
        D("실물 완성: 2층 로봇과 폼보드 충전대를 직접 제작, 배터리로만 주행"),
        D("실제 ESP32 시험(모터 전원 없이): 명령이 끊기면 20번 모두 약 0.24초에 출력 0, 바퀴가 안 돌면 5번 모두 스스로 꺼짐"),
        D("바닥 주행(배터리로만, 0.10 m/s × 10초): 로봇 계산 100.5 cm, 줄자 약 102.5 cm → 바퀴 값 보정"),
        D("전원 실측(멀티미터): 배터리 12.53 V, 모터용 5.97 V, Pi용 5.09 V, 신호용 3.28 V. 배터리로 켠 Pi 전압은 4.81~4.85 V로 목표 4.9 V에 못 미침"),
        D(B("2D 시뮬레이션"), "(조건마다 300회, 깨끗함 / 어지러움): 시연만 배운 A ", N2D.pair("A_rooms", "near", 0),
          " → 지나간 장면에 정답을 붙여 다시 배운 C_sim ", B(N2D.pair("C_rooms", "near", 0)), ", 고전 방식 ", B(N2D.pair("fuzzy", "near", 0))),
        D("한 종류 방에서만 배우면 벽 위치가 바뀔 때 ", B(N2D.pair("C_sim", "far", 0)), "로 무너지고, 여러 방에서 배우면 ",
          N2D.pair("C_rooms", "far", 0), "로 버팀. 고전 방식은 그대로 ", N2D.pair("fuzzy", "far", 0), ". ", B("실제 로봇 성능 아님")),
        D(B(INFO.get("실물결과_한줄") or "[실물 결과: 12/13 측정 후 기입]", color="000000" if INFO.get("실물결과_한줄") else RED)),
        H("기대 효과"),
        D("사람 시간을 적게 들여 로봇 데이터를 모으는 방법(실물 확인은 추후 과제) → 서빙·물류 로봇의 충전 자동화에 응용"),
        D("같은 데이터 루프를 다른 작업(예: 로봇팔)에 다시 사용"),
    ]
    fill_box(box, 6.28, 0.12, 6.95, 7.28, paras, lambda b: size_map(b, 2.0), 14, 10.5, "1장 요약 칸")

    set_notes(s, """
충전대에 스스로 붙는 도킹은 로봇청소기부터 물류 로봇까지 꼭 필요한 기능입니다. 저희는 같은 도킹을 사람이 쓴 퍼지 규칙과 데이터로 배운 신경망 두 가지로 풀고, 같은 조건에서 어느 쪽이 어떤 환경에서 강한지 비교합니다. 학습 정책이 직접 지나간 장면에 정답을 붙여 다시 배우는 데이터 루프가 핵심입니다. 2D 시뮬레이터에서는 정답을 아는 자동 선생이 정답을 붙였고(C_sim), 실물에서는 사람이 키보드로 고치도록 만들었지만 아직 해 보지 못했습니다(C_real). 결과는 2D 시뮬레이션과 실물을 구분해서 말씀드리겠습니다.
(약 40초)
""")


# ================================================================ 슬라이드 2
def slide2(s):
    remove_guides(s, "작성")
    hdr = lambda t: [T(B(t), align="c", color="000000")]
    cell = lambda *r: [T(*r, color="000000")]
    rows = [
        [hdr("사례"), hdr("방식"), hdr("한계"), hdr("이 프로젝트")],
        [cell("로봇청소기 [1], Kobuki [2]"), cell("충전대의 적외선 신호를 따라감"),
         cell("충전대에 발신기 필요, 거리 구분이 거침"), cell("전자부품 없는 V자 폼보드 + 2D 라이다")],
        [cell("Nav2 Docking Server [3][4]"), cell("검출 → 접근 → 접촉 확인 틀 (ROS 2)"),
         cell("충전대 인식은 따로 만들어야 함"), cell("V자 인식 직접 작성 + 학습 정책과 비교")],
        [cell("라이다 V자 도킹 [5], 산업용 AMR [6]"), cell("V자 모양을 라이다로 찾아 경로 추종"),
         cell("손으로 만든 규칙, 특수 충전대"), cell("어지러운 환경에서 규칙 대 학습 비교")],
        [cell("퍼지 도킹 [7][8]"), cell("거리·방향 오차 → 퍼지 규칙"),
         cell("규칙을 사람이 설계·조정"), cell("퍼지는 기준선(규칙 15개)")],
        [cell("모방학습 BC [10], DAgger [11], HG-DAgger [12], sim-to-real [13][14]"),
         cell("시연 따라 하기, 정책이 틀린 곳에서 전문가 교정"),
         cell("시연에 없는 상황에 약함, 사람 시간"),
         cell("강화학습 [9] 대신 시뮬 선생의 정답으로 배움(사람 개입은 추후)")],
    ]
    col_w = [1.95, 1.95, 1.85, 2.05]
    gf, sizes, h = add_table(s, 0.3, 1.62, col_w, rows, lambda b: size_map(b), 14, 10.5, 4.75,
                             "2장 사례 표", name="사례 표", marg=(0.07, 0.05, 0.07, 0.05))
    add_box(s, 0.3, 1.62 + h + 0.08, sum(col_w), 0.6,
            [T(B("용어  "), "HG-DAgger = 사람이 넘겨받을 때를 스스로 정하는 DAgger · "
               "sim-to-real = 시뮬레이션에서 배운 것을 실제 로봇으로 옮기기", color=GRAY)],
            lambda b: size_map(b), 12, 10, "2장 용어", name="용어 설명")

    refs = [
        "iRobot, US 8,749,196 B2 (2014)",
        "Kobuki Docking 문서 / kobuki_auto_docking",
        "Nav2 Using Docking Server (Jazzy)",
        "Macenski, Nav2 Docking Server (2024)",
        "Tekkök 외, EJOSAT 26 (2021)",
        "Jia 외, Applied Sciences 13 (2023)",
        "Grzechca 외, Sensors 25 (2025)",
        "Saffiotti, Soft Computing 1 (1997)",
        "Burgueño-Romero 외, IWANN (2021)",
        "Pomerleau, ALVINN, NIPS 1 (1989)",
        "Ross·Gordon·Bagnell, DAgger, AISTATS (2011)",
        "Kelly 외, HG-DAgger, ICRA (2019)",
        "Tai 외, IROS (2017)",
        "Tobin 외, Domain Randomization, arXiv (2017, IROS 2017 제출본)",
    ]
    paras = [Para(f"[{i}]  {r}", bullet=None, level_indent=0.0, sb=3 if i > 1 else 0)
             for i, r in enumerate(refs, 1)]
    for p in paras:   # [n] 뒤 줄바꿈이 맞도록 내어쓰기
        p.indent = 0.42
    paras.append(T("전체 서지는 지산학 결과보고서 4장 끝의 참고 문헌에 적었다.", role="small", color=GRAY, sb=8))
    add_box(s, 8.3, 1.78, 4.9, 5.55, paras, lambda b: size_map(b), 14, 10.5, "2장 참고문헌",
            name="참고문헌 목록")

    set_notes(s, """
상용 로봇청소기와 교육용 Kobuki는 충전대가 적외선 신호를 쏘고 로봇이 그 신호를 따라갑니다. ROS 2의 Nav2 도킹 서버는 도킹 절차의 틀을 주지만 충전대를 찾는 인식은 따로 만들어야 하고, 라이다로 V자를 찾는 논문들도 사람이 만든 규칙을 씁니다. 저희는 같은 V자 충전대를 사람이 쓴 퍼지 규칙과 데이터로 배운 정책으로 각각 풀고, 정책이 지나간 장면에 정답을 붙여 다시 배우는 DAgger 방식으로 데이터를 보충합니다. 실패 순간에 사람이 넘겨받는 HG-DAgger 방식도 프로그램은 만들었지만 실물에서는 아직 해 보지 못했습니다.
(약 40초)
""")


# ================================================================ 슬라이드 3
def slide3(s):
    remove_guides(s, "작성")
    lab = lambda t: [T(B(t, color=NAVY))]
    add_box(s, 0.25, 1.1, 4.5, 0.36, lab("흐름도 — 도킹 한 번(에피소드)"),
            lambda b: size_map(b), 14, 12, "3장 흐름도 제목", name="흐름도 제목")
    fx, fy, fw, fh = add_picture_fit(s, FIGS / "docking_flowchart.png", 0.25, 1.5, 4.5, 4.95)
    add_box(s, 0.25, fy + fh + 0.05, 4.5, 7.42 - (fy + fh + 0.05),
            [T("도킹 한 번(에피소드). 0.1 s마다 라이다 → 제어 → 바퀴. 키보드를 누르면 사람 명령이 우선하고 "
               "그 구간이 기록된다.", color=GRAY)],
            lambda b: size_map(b), 12, 10.5, "3장 흐름도 설명", name="흐름도 설명")

    add_box(s, 4.95, 1.1, 8.2, 0.36, lab("시퀀스 다이어그램 — 한 제어 주기와 사람 개입"),
            lambda b: size_map(b), 14, 12, "3장 시퀀스 제목", name="시퀀스 제목")
    sx, sy, sw, sh = add_picture_fit(s, FIGS / "sequence_diagram.png", 4.95, 1.5, 8.2, 4.4)
    paras = [
        T("policy_node 자리에 고전 방식이면 dock_detector → fuzzy_dock이 들어간다. "
          "노드 이름은 Pi용 패키지 dock_robot 기준.", color=GRAY, role="small"),
        D(B("고전: "), "V자 인식(거리 d, 방향 α) → 퍼지 규칙 15개(d 3단계 × α 5단계, 0차 스게노: 규칙마다 출력이 정해진 숫자) → v, ω", sb=3),
        D(B("학습: "), "라이다 360°를 2° 간격 180칸(0.05~3.0 m → 0~1) → MLP(층을 쌓은 기본 신경망) 180-256-256-2 → v, ω"),
        D(B("공통: "), C("/cmd_vel_auto"), " → twist_mux(사람 > 자동) → ", C("/cmd_vel"),
          " → micro-ROS(USB 921600 bps) → ESP32 → TB6612 → 모터"),
        D(B("종료: "), "성공 = 접점이 닿고(", C("/dock_contact"), "), 그때 옆 어긋남 ≤ 2 cm·각도 ≤ 10°(실물은 옆은 자로, 각도는 로봇이 계산한 값으로 봄). "
          "30초 초과·충돌이면 실패(원인 기록)"),
    ]
    add_box(s, 4.95, sy + sh + 0.05, 8.2, 7.45 - (sy + sh + 0.05), paras,
            lambda b: size_map(b, small_delta=0.5), 12, 10, "3장 설명", name="설계 설명")

    set_notes(s, """
왼쪽은 도킹 한 번의 흐름입니다. 0.1초마다 라이다 스캔을 받아 고전 방식은 V자를 찾아 거리와 방향을 퍼지 규칙 15개에 넣고, 학습 방식은 스캔 180칸을 신경망에 바로 넣습니다. 두 방식 모두 같은 우선순위 선택기(twist_mux)를 거치므로, 사람이 키보드를 누르면 바로 사람 명령이 이기고 그 구간이 기록되도록 했습니다. 성공은 접점이 닿았을 때 옆 어긋남 2 cm, 각도 10° 안인 경우입니다. 오른쪽 시퀀스처럼 명령은 USB로 ESP32까지 가고, 명령이 0.2초 끊기면 ESP32가 스스로 멈추도록 만들었습니다. 이 정지 기능은 실제 ESP32에서 20번 모두 작동했습니다.
(약 50초)
""")


# ================================================================ 슬라이드 4
def slide4(s):
    remove_guides(s, "작성")
    # 왼쪽: 시스템 구성도 + 3D 조립도 + 실물 사진 빈칸 + 설명
    ax, ay, aw, ah = add_picture_fit(s, FIGS / "system_architecture.png", 0.22, 1.8, 5.4, 3.85,
                                     halign="left")
    col_x, col_w = ax + aw + 0.12, 7.45 - (ax + aw + 0.12)
    crop = (0.07, 0.09, 0.0, 0.10)
    px, py, pw, ph = add_picture_fit(s, FIGS / "robot_3d_assembled.png", col_x, 1.8, col_w, 1.7, crop=crop)
    _, _, cap_h = add_box(s, col_x, py + ph + 0.02, col_w, 0.84,
                          [T("3D 설계 그림(실물 사진 아님)",
                             color=GRAY, role="small")],
                          lambda b: size_map(b, small_delta=0), 10, 10, "4장 3D 설명", name="3D 설명")
    slot_y = py + ph + 0.02 + cap_h + 0.04
    ph_img = photo("로봇_앞", "로봇_옆", "18_자름_도킹_옆에서", "15_아래층전체")
    if ph_img:
        _, qy, _, qh = add_picture_fit(s, ph_img, col_x, slot_y, col_w, ay + ah - slot_y - 0.26)
        add_box(s, col_x, qy + qh + 0.01, col_w, 0.25,
                [T("실물 로봇" if ph_img.stem.startswith(("로봇", "18")) else "실물 아래층(12/13)", color="000000", align="c", role="small")],
                lambda b: size_map(b, small_delta=0), 10, 9, "4장 사진 설명", name="실물 사진 설명", marg=(0, 0, 0, 0))
    else:
        add_slot(s, col_x, slot_y, col_w, ay + ah - slot_y,
                 [T(B("[실물 로봇\n사진 자리]", color=RED), align="c"),
                  T("직접 찍은 사진만", align="c", color=GRAY, role="small")],
                 lambda b: size_map(b, small_delta=1), 12, 10, "4장 사진 빈칸")
    paras = [
        D("판단은 Pi 5(ROS 2), 실시간 제어는 ESP32(FreeRTOS). Pi가 멈춰도 ESP32가 스스로 모터를 세우도록 설계"
          "(12/13 펌웨어 올림)"),
        D("Pi에는 USB 3개만(라이다·ESP32·전원), 빌린 Pi라 GPIO·납땜 없음"),
        D("전원: 배터리 → 퓨즈 5 A → 스위치 → XL4016 6.0 V(모터) / DFR0884 5.1 V(Pi), "
          "배터리 전압 분압(1/8.5) → ESP32 GPIO34(분압은 아직 연결 전)"),
    ]
    add_box(s, 0.22, ay + ah + 0.08, 7.25, 7.45 - (ay + ah + 0.08), paras,
            lambda b: size_map(b), 13, 10.5, "4장 왼쪽 설명", name="구성 설명")

    # 오른쪽: 소스 표
    hdr = lambda t: [T(B(t), align="c", color="000000")]
    path = lambda t: [T(C(t), role="code")]
    rows = [
        [hdr("소스 (저장소 경로)"), hdr("기능")],
        [path("project/sw/esp32_pio/\nsrc/main.cpp"),
         [T("ESP32 펌웨어: FreeRTOS 태스크 3개(motor 10 ms: 바퀴 PI·명령 끊김 감시·폭주 감지 / imu 10 ms / "
            "comm 20 ms). 12/13 실물에 올림")]],
        [path("project/sw/\nfuzzy_docking.py"),
         [T("퍼지 도킹: 0차 스게노, 규칙 15개, 라이브러리 없이 작성")]],
        [path("project/ros2_ws/src/\ndock_robot/"),
         [T("Pi용 ROS 2 노드: V자 인식, 퍼지, 정책 실행, 에피소드 기록, 배터리 감시. 단위 시험 90개, Gazebo 시험 통과")]],
        [path("project/learning/"),
         [T("2D 시뮬레이터, 선생 시연, BC 학습, 자동 선생 교정(C_sim), 실물 개입 미세조정(C_real용), 평가")]],
        [path("project/sim/\nwiring_sim.py"),
         [T("배선·전원 계산(통과 26 / 주의 15 / 문제 7, 문제 4개는 일부러 넣은 고장)")]],
    ]
    add_table(s, 7.72, 1.8, [2.05, 3.38], rows, lambda b: size_map(b), 13, 10.5, 5.6,
              "4장 소스 표", name="소스 표", marg=(0.07, 0.05, 0.07, 0.05))

    set_notes(s, """
로봇 위에는 판단을 맡는 Raspberry Pi 5와 실시간 제어를 맡는 ESP32를 나눠 실었습니다. 리눅스는 실시간 운영체제가 아니어서, 바퀴 속도 제어와 정지는 ESP32의 FreeRTOS 태스크가 맡도록 나눴고 Pi와는 micro-ROS로 토픽을 주고받습니다. 펌웨어, 퍼지 제어기, V자 인식, 시뮬레이터와 학습 코드는 직접 작성했고, 전원 배선은 멀티미터로 단계마다 재면서 확인했습니다. 펌웨어는 12월 13일에 실제 ESP32에 올렸고, 배터리로만 바닥을 약 1미터 달리게 해서 로봇이 계산한 거리와 줄자로 잰 거리가 2센티미터쯤 다른 것을 확인하고 바퀴 값을 고쳤습니다. 12월 14일 새벽에는 로봇이 혼자 충전대 판까지 가는 것을 9번 확인했고, 접점은 그중 2번만 닿았습니다.
(약 50초)
""")


# ================================================================ 슬라이드 5
def slide5(s):
    remove_guides(s, "작성")
    # 왼쪽 규격 칸 3개
    hw = [sh for sh in s.shapes if sh.name == "직사각형 231"][0]
    fill_box(hw, 0.1, 2.5, 5.2, 2.45, [
        N("Raspberry Pi 5 8GB · ESP32 DevKitC (WROOM-32D)"),
        N("RPLIDAR C1 (360° 2D, 최대 12 m)", sb=3),
        N("엔코더 TT 모터 SFB-049 ×2 (1:90, 6 V) · TB6612FNG · MPU-6050", sb=3),
        N("3S 리튬이온 10.8 V 2500 mAh · XL4016(6.0 V) · DFR0884(5.1 V)", sb=3),
    ], lambda b: size_map(b), 14, 11, "5장 하드웨어 규격")
    small = [sh for sh in s.shapes if sh.name == "직사각형 233"]
    small.sort(key=lambda sh: sh.top)
    fill_box(small[0], 0.17, 5.47, 5.15, 0.55, [
        D("Ubuntu 24.04 · ROS 2 Jazzy · micro-ROS(PlatformIO) · Python · PyTorch · numpy"),
    ], lambda b: size_map(b), 13, 10.5, "5장 소프트웨어 규격")
    fill_box(small[1], 0.17, 6.47, 5.15, 0.9, [
        D("데스크탑 i5-13600K · RAM 64GB · RTX 4070 SUPER 12GB · Windows 11 + WSL2 Ubuntu 24.04"),
    ], lambda b: size_map(b), 13, 10.5, "5장 컴퓨터 규격")

    # 오른쪽 양식 표 (실험 과정 | 설명 / 최종 결과물)
    gf = [sh for sh in s.shapes if sh.has_table][0]
    tbl = gf.table
    X0, Y0, BOTTOM = inch(gf.left), 1.87, 7.42
    col_w = [4.5, 7.72 - 4.5]
    tbl.columns[0].width, tbl.columns[1].width = emu(col_w[0]), emu(col_w[1])
    gf.top = emu(Y0)
    # 머리글 칸(실험 과정 / 설명 / 최종 결과물)은 글자는 그대로 두고 줄 간격만 줄인다
    for (r, c) in ((0, 0), (0, 1), (2, 0)):
        for p in tbl.cell(r, c).text_frame.paragraphs:
            lnSpc = p._p.pPr.find(qn("a:lnSpc"))
            if lnSpc is not None:
                lnSpc[0].set("val", "100000")
        tbl.cell(r, c).margin_top = tbl.cell(r, c).margin_bottom = emu(0.03)
    head_h = 0.3
    cm = (0.08, 0.05, 0.08, 0.05)
    for r in range(4):
        for c in range(2):
            cell = tbl.cell(r, c)
            cell.margin_left, cell.margin_top, cell.margin_right, cell.margin_bottom = (
                emu(cm[0]), emu(cm[1] if r % 2 else 0.03), emu(cm[2]), emu(cm[3] if r % 2 else 0.03))

    proc = [
        N(B("[완료]"), " 2D 시뮬레이션: 깨끗함·어지러움 두 조건, 고전·A·C_sim을 조건마다 300회, "
          "같은 평가 배치(학습에 쓰지 않은 씨앗)로 비교 + Gazebo에서 실제 ROS 노드로 확인"),
        N(B("[완료, 횟수 적음]"), " 실물(12/14): 퍼지 7번, 시뮬레이션에서만 배운 C_sim 2번. 속도와 접점을 고쳐 가며 시험", sb=2),
        N(B("[못 함]"), " 실물의 어지러운 조건과 정책 A, 사람 개입 데이터로 다시 배우기(C_real)", sb=2),
        N(B("측정:"), " 시뮬레이션은 성공률(95% 신뢰구간), 실물은 판 도달·접점 신호·걸린 시간, 옆 어긋남(접점이 닿은 2번만 자로 잼)", sb=2),
    ]
    sizes1, h1 = fit_sizes(proc, col_w[0] - cm[0] - cm[2], 1.75, lambda b: size_map(b), 12, 10, label="5장 실험 과정")
    write_paras(tbl.cell(1, 0)._tc.txBody, proc, sizes1)
    tbl.cell(1, 0).vertical_anchor = MSO_ANCHOR.TOP
    r1 = h1 + cm[1] + cm[3] + 0.02
    r3 = BOTTOM - Y0 - 2 * head_h - r1
    for r, h in enumerate((head_h, r1, head_h, r3)):
        tbl.rows[r].height = emu(h)

    expl = [
        T(B("실험 과정 설명", color=HEAD), role="head"),
        D("출발: 충전대 앞 0.5~1.2 m (시뮬레이션: 옆 ±0.3 m·방향 ±30° 무작위), 실물 0.53~0.86 m"),
        D("어지러움: 시뮬레이션 물건 1~4개(60%는 충전대 옆). 실물은 못 함"),
        D("성공: 접점이 닿고(/dock_contact) 그때 옆 어긋남 ≤ 2 cm·각도 ≤ 10°. 실물 각도는 로봇이 계산한 값"),
        D("시뮬레이터: 2D 직접 제작 + Gazebo 시험. Isaac Sim은 쓰지 않음(공식 최소 VRAM 16GB, 보유 GPU 12GB)"),
        T(B("결과 설명 (2D 시뮬레이션)", color=HEAD), role="head", sb=5),
        D(B("① 데이터 루프는 효과가 큼: "), "A → C_sim ", N2D.diff("C_rooms", "A_rooms", "near", "clean"), " / ",
          N2D.diff("C_rooms", "A_rooms", "near", "clutter"), " (여러 방에서 배움, 벽 가까이)"),
        D(B("② 고전 방식과 비슷해짐(이기지는 못함): "), "고전은 어지러워도 거의 안 떨어짐. 고전 ", N2D.pair("fuzzy", "near", 0), ", C_sim ",
          N2D.pair("C_rooms", "near", 0)),
        D(B("③ 배운 방과 다르면 무너짐: "), "한 종류 방에서만 배운 C_sim은 벽이 멀면 ", N2D.pair("C_sim", "far", 0),
          " → 여러 방에서 배우면 ", N2D.pair("C_rooms", "far", 0)),
        T(B("주의  "), "시뮬레이션 결과, 실제 로봇 아님 · C_sim을 고친 것은 사람이 아니라 정답을 아는 자동 선생 · "
          "물건이 길을 막지 않아 주로 인식 방해 · 고전 인식기는 충전대 치수를 정확히 앎 · 접점 위치는 0.12 m로 봄(실측 0.119 m)",
          role="small", color=GRAY, sb=5),
    ]
    right_h = r1 + head_h + r3 - cm[1] - cm[3]
    sizes2, _ = fit_sizes(expl, col_w[1] - cm[0] - cm[2], right_h,
                          lambda b: size_map(b, head_delta=0.5, small_delta=1.0), 12, 10, label="5장 설명 칸")
    write_paras(tbl.cell(1, 1)._tc.txBody, expl, sizes2)
    tbl.cell(1, 1).vertical_anchor = MSO_ANCHOR.TOP
    # [3,0] 최종 결과물 칸은 비우고 그 위에 결과 표와 실물 빈칸을 얹는다
    write_paras(tbl.cell(3, 0)._tc.txBody, [T("")], {"body": 10})
    cx, cy, cw = X0 + 0.07, Y0 + head_h + r1 + head_h + 0.05, col_w[0] - 0.14
    _, _, th = add_box(s, cx, cy, cw, 0.3,
                       [T(B("2D 시뮬레이션 성공률"), " — 칸마다 300회, 오차 ±6%p 안", color="000000")],
                       lambda b: size_map(b), 11, 10, "5장 결과 제목", name="결과 표 제목",
                       marg=(0.02, 0.02, 0.02, 0.02))
    hdr = lambda t: [T(B(t), align="c", color="000000")]
    num = lambda p, b=False: [[T((N2D.pct(p, *c), {"b": b}), align="c", color="000000")] for c in N2D.CELLS]
    name = lambda t: [T(t, color="000000")]
    rows = [
        [hdr("정책"), hdr("벽 가까이") + hdr("깨끗함"), hdr("벽 가까이") + hdr("어지러움"), hdr("벽 멀리") + hdr("깨끗함"), hdr("벽 멀리") + hdr("어지러움")],
        [name("선생 (정답 위치, 상한)")] + num("teacher"),
        [name(B("고전 (V자 인식+퍼지)"))] + num("fuzzy", True),
        [name("A · 한 종류 방")] + num("A"),
        [name("C_sim · 한 종류 방")] + num("C_sim"),
        [name("A · 여러 방")] + num("A_rooms"),
        [name(B("C_sim · 여러 방"))] + num("C_rooms", True),
    ]
    ty = cy + 0.3
    slot_h = 0.62
    gf2, _, tblh = add_table(s, cx, ty, [1.56, 0.71, 0.71, 0.71, 0.71], rows, lambda b: size_map(b), 11, 10,
                             BOTTOM - ty - slot_h - 0.12, "5장 결과 표", name="2D 시뮬레이션 결과 표")
    slot = add_slot(s, cx, ty + tblh + 0.07, cw, BOTTOM - 0.05 - (ty + tblh + 0.07),
             [T(B(INFO["실물결과_한줄"], color="000000"), align="c")] if INFO.get("실물결과_한줄") else
             [T(B("[실물 결과: 12/13 측정 후 기입]", color=RED), align="c"),
              T("고전·A·C_real — 실제로 잰 조건·횟수만(안 잰 칸은 \"—\"). 실물 사진·시연 영상 자리",
                align="c", color=GRAY, role="small")],
             lambda b: size_map(b, small_delta=1.5), 12, 10, "5장 실물 결과 빈칸")
    if INFO.get("실물결과_한줄"):                                         # 채워졌으면 빈칸 표시(빨간 점선)를 보통 테두리로
        slot.line.color.rgb = RGBColor.from_string(GRAY)
        slot.line.dash_style = MSO_LINE_DASH_STYLE.SOLID

    memo5 = (
        f"2D 시뮬레이션에서 조건마다 300회 시험해 세 가지를 알았습니다. 첫째, 데이터 루프는 효과가 컸습니다. 시연만 배운 A는 깨끗함 {N2D.pct('A_rooms', 'near', 'clean', 0)}, "
        f"어지러움 {N2D.pct('A_rooms', 'near', 'clutter', 0)}였는데, A가 직접 지나간 장면에 자동 선생이 정답을 붙여 다시 배운 C_sim은 {N2D.pct('C_rooms', 'near', 'clean', 0)}, "
        f"{N2D.pct('C_rooms', 'near', 'clutter', 0)}로 올랐습니다. 둘째, 잘 만든 고전 방식과 비슷한 수준까지 왔지만 이기지는 못했습니다. 로봇에 올릴 V자 인식기와 퍼지 규칙은 "
        f"{N2D.pct('fuzzy', 'near', 'clean', 0)}, {N2D.pct('fuzzy', 'near', 'clutter', 0)}였습니다. 예상과 달리 고전 방식은 어지러운 조건에서도 거의 떨어지지 않았습니다. 처음에는 시뮬레이터용으로 간단히 만든 인식기와 비교해서 학습이 크게 이기는 것처럼 보였는데, "
        f"실제로 쓸 인식기로 다시 재니 그 차이가 사라졌습니다. 셋째, 학습 정책은 배운 방에 기댑니다. 벽 앞 방에서만 배운 C_sim은 충전대를 벽에서 멀리 떼자 {N2D.pct('C_sim', 'far', 'clean', 0)}, "
        f"{N2D.pct('C_sim', 'far', 'clutter', 0)}로 무너졌고, 벽 거리와 가구를 다양하게 섞은 방에서 배우자 {N2D.pct('C_rooms', 'far', 'clean', 0)}, {N2D.pct('C_rooms', 'far', 'clutter', 0)}로 버텼습니다. "
        "이 숫자는 시뮬레이션 결과이고, C_sim을 고친 것은 사람이 아니라 정답을 아는 자동 선생입니다.")
    set_notes(s, f"""
실험은 2D 시뮬레이션과 실물로 나눠서 진행하고, 결과를 말할 때도 둘을 구분합니다. 시뮬레이터는 원래 Isaac Sim을 쓰려 했지만, 공식 최소 사양이 VRAM 16GB인데 저희 GPU는 12GB이고, Isaac Sim은 WSL2에서 사실상 지원되지 않는다는 NVIDIA 포럼 답변도 있었습니다(직접 확인은 안 했습니다). 그래서 일정과 위험을 고려해 2D 시뮬레이션과 실제 로봇 데이터를 쓰기로 했고, Isaac은 직접 돌려 보지 않고 공식 문서로 판단했습니다. {memo5} 실물에서는 퍼지를 7번, 시뮬레이션에서만 배운 정책을 2번 시험했습니다. 9번 모두 혼자 충전대 판까지 갔지만 접점은 마무리 동작 중에 2번만 닿았고, 정책은 2번 모두 접점이 닿지 않아 실패로 기록했습니다. 자세한 것은 실물 결과 장에서 보여 드리겠습니다.
(약 70초)
""")


# ================================================================ 시제품 사진 (실제 사진만)
def photo_slide(prs, header_src, title_src):
    items = [("01_부품", "① 부품 확인"), ("04_핀헤더납땜", "② 모터 드라이버 핀 16곳 납땜"), ("07_수축튜브", "③ 모터 케이블 12곳 납땜과 절연"),
             ("09_부품배치", "④ 실물에 맞춰 다시 정한 배치"), ("11_배터리밑면", "⑤ 판 밑에 단 배터리"), ("12_전원묶음", "⑥ 전원을 나누는 커넥터와 스위치"),
             ("15_아래층전체", "⑦ 전원 배선을 마친 아래층"), ("16_신호배선", "⑧ ESP32 신호 배선 16가닥")]
    late = [("로봇_앞", "완성된 로봇"), ("로봇_옆", "완성된 로봇(옆)"), ("충전대", "직접 만든 V자 충전대"), ("17_자름_도킹_뒤에서", "완성된 로봇과 충전대")]
    have = [(k, c) for k, c in late if photo(k)]                       # 새 사진이 생기면 앞의 과정 사진과 바꾼다
    items = [x for x in items if photo(x[0])]
    if len(have) + len(items) > 8:
        drop = ("01_부품", "11_배터리밑면", "12_전원묶음", "04_핀헤더납땜")
        for d in drop[:len(have) + len(items) - 8]:
            items = [x for x in items if x[0] != d]
    items = [(k, re.sub(r"^[①-⑧] ", "", c)) for k, c in items + have][:8]
    if not items:
        return
    s = new_appendix_slide(prs, header_src, title_src, "시제품 제작 과정 (직접 찍은 사진)")
    W, H, gx, gy = 3.05, 2.72, 0.16, 0.42
    for n, (k, cap) in enumerate(items):
        x, y = 0.33 + (n % 4) * (W + gx), 1.15 + (n // 4) * (H + gy)
        f = photo(k)
        with Image.open(f) as im:
            r = im.width / im.height
        # 칸에 꽉 차게 자른다
        cx = max(0, (1 - (W / H) / r) / 2) if r > W / H else 0
        cy = max(0, (1 - r / (W / H)) / 2) if r < W / H else 0
        pic = s.shapes.add_picture(str(f), emu(x), emu(y), emu(W), emu(H))
        pic.crop_left = pic.crop_right = cx
        pic.crop_top = pic.crop_bottom = cy
        add_box(s, x, y + H + 0.02, W, 0.34, [T(B("%s %s" % ("①②③④⑤⑥⑦⑧"[n], cap)), align="c", color="000000")],
                lambda b: size_map(b), 13, 10, "사진 설명", name="사진 설명 %d" % (n + 1), marg=(0, 0.02, 0, 0))
    set_notes(s, """
부품을 하나씩 재면서 만들었습니다. 모터 드라이버와 기울기 센서의 핀 24곳, 모터 케이블 12곳을 납땜했고, 납땜할 때마다 이웃 핀이 붙지 않았는지 쟀습니다. 설계한 자리에 부품이 안 들어가서 실물 치수로 배치를 다시 정했습니다. 모터용 강압 모듈은 출고 상태에서 10.8 V가 그대로 나왔는데, 연결 전에 재서 찾아 6 V로 맞췄습니다.
(약 30초)
""")


# ================================================================ 시연 영상 (submit/에만 있음)
def video_slide(prs, header_src, title_src):
    """영상 파일이 있을 때만 넣는다. 만드는 법: make_video.py --config submit/영상_원본/발표용.json --no-sim --no-title"""
    mv, poster = REPO / "submit/영상/발표용_영상_PPT용.mp4", REPO / "submit/영상/발표용_영상_첫화면.png"
    if not (mv.is_file() and poster.is_file()):
        return
    s = new_appendix_slide(prs, header_src, title_src, "시연 영상: 등지고 출발해도 충전대를 찾아가는 로봇")
    w, h = 10.2, 10.2 * 9 / 16
    m = s.shapes.add_movie(str(mv), emu((13.333 - w) / 2), emu(1.12), emu(w), emu(h), poster_frame_image=str(poster), mime_type="video/mp4")
    m.name = "시연 영상 (누르면 재생)"
    add_box(s, (13.333 - w) / 2, 1.12 + h + 0.03, w, 0.34, [T("화면을 누르면 재생됩니다(소리 없음). 화면 아래에 배속을 적었습니다.", align="c", color=GRAY)],
            lambda b: size_map(b), 12, 10, "영상 설명", name="영상 설명", marg=(0, 0.02, 0, 0))
    set_notes(s, "영상 재생")


# ================================================================ 실물 도킹 결과 (12/14, 9번)
def real_slide(prs, header_src, title_src):
    """값은 project/experiments/real_1214/결과_실물도킹.md에서 옮김. 시뮬레이션 숫자를 섞지 않는다."""
    s = new_appendix_slide(prs, header_src, title_src, "실물 도킹 시험 결과 (12월 14일, 9번)")
    _, fy, fw, fh = add_picture_fit(s, FIGS / "real_paths.png", 0.3, 1.15, 7.55, 4.35, halign="left")
    pics = [("18_자름_도킹_옆에서", "도킹한 로봇"), ("19_자름_도킹_접점", "성공: 두 줄이 모두 닿음"), ("21_자름_비스듬한접점", "실패: 비스듬해 한 줄이 뜸")]
    pics = [(photo(k), c) for k, c in pics if photo(k)]
    W, H, y = 2.43, 1.45, fy + fh + 0.08
    for n, (f, cap) in enumerate(pics):
        x = 0.3 + n * (W + 0.13)
        with Image.open(f) as im:
            k = (im.width / im.height) / (W / H)
        pic = s.shapes.add_picture(str(f), emu(x), emu(y), emu(W), emu(H))
        if k > 1:
            pic.crop_left = pic.crop_right = (1 - 1 / k) / 2
        else:
            pic.crop_top = pic.crop_bottom = (1 - k) / 2
        add_box(s, x, y + H + 0.01, W, 0.3, [T(B(cap), align="c", color="000000")], lambda b: size_map(b), 12, 10, "실물 사진 설명",
                name="실물 사진 설명 %d" % (n + 1), marg=(0, 0.01, 0, 0))
    c = lambda t, b=False: [T((t, {"b": b}), align="c", color="000000")]
    nm = lambda t: [T(t, color="000000")]
    rows = [[c("방식과 출발", True), c("시도", True), c("판까지", True), c("접점", True), c("성공", True), c("시간", True)],
            [nm("퍼지, 절반 속도, 정면"), c("4"), c("4"), c("1"), c("1"), c("19~22초")],
            [nm("퍼지, 옆 20 cm"), c("2"), c("2"), c("0"), c("0"), c("약 13초")],
            [nm("퍼지, 등지고 출발"), c("1"), c("1"), c("1"), c("경계"), c("41초")],
            [nm("모방학습, 옆 25 cm"), c("2"), c("2"), c("0"), c("0"), c("약 13초")]]
    tx, tw = 8.05, 5.0
    _, _, th = add_table(s, tx, 1.2, [1.95, 0.52, 0.62, 0.55, 0.55, 0.81], rows, lambda b: size_map(b), 12, 10, 2.6, "실물 결과 표", name="실물 결과 표")
    paras = [
        D(B("9번 모두 혼자 충전대 판까지 감."), " 시뮬레이션에서만 배운 정책도 포함"),
        D(B("접점은 2번만 닿음."), " 모두 판 앞에서 살살 미는 마무리 동작 중이었고, 도킹 프로그램만으로 닿은 적은 없음"),
        D("성공 1번(옆 1 cm), ", B("경계"), " 1번(옆 2 cm, 41초로 30초도 넘김)"),
        D("모방학습 2번은 접점이 안 닿아 ", B("실패")),
        D(B("원인(추정): "), "비스듬히 닿아 두 줄 중 하나가 뜸. 거의 똑바로 선 2번도 안 닿아 다 설명되지는 않음"),
        D(B("추후 과제: "), "비스듬해도 두 줄이 눌리는 말랑한 접점, 조건을 고정하고 횟수 늘리기"),
        T("옆 어긋남 2개만 자로 쟀고 각도·시간은 로봇 계산값. 횟수가 적고 중간에 고쳐서 성공률이나 우열은 말할 수 없음", role="small", color=GRAY, sb=5),
    ]
    add_box(s, tx, 1.2 + th + 0.12, tw, 7.35 - (1.2 + th + 0.12), paras, lambda b: size_map(b, small_delta=1.0), 14, 10.5, "실물 결과 설명", name="실물 결과 설명",
            marg=(0.02, 0.02, 0.02, 0.02))
    set_notes(s, """
실제 로봇으로 도킹을 9번 시험했습니다. 검은 선이 퍼지, 회색 점선이 모방학습입니다. 옆으로 벗어난 자리에서는 휘어 들어갔고, 충전대를 등지고 출발했을 때는 제자리에서 돌며 충전대를 찾았습니다. 이때 다른 물건을 충전대로 착각했다가 스스로 되돌아오기도 했습니다. 9번 모두 혼자 충전대 판까지 갔고, 시뮬레이션에서만 배운 정책도 실물에서 판까지 갔습니다. 하지만 접점은 2번만 닿았습니다. 그 2번도 판 앞에서 살살 밀었다 빼는, 따로 짠 마무리 동작 중에 닿았고, 도킹 프로그램만으로 닿은 적은 없습니다. 모방학습은 2번 모두 접점이 닿지 않아 실패로 기록했습니다. 사진처럼 비스듬히 닿아 접점 두 줄 중 하나가 뜬 것이 원인 중 하나로 보이지만, 거의 똑바로 선 2번도 닿지 않아 이것만으로는 설명되지 않습니다. 다음에는 비스듬해도 닿는 말랑한 접점과, 닿기 직전에 자세를 바로잡는 동작을 넣겠습니다. 횟수가 적어서 성공률이나 어느 방식이 낫다고는 말할 수 없습니다.
(약 50초)
""")


# ================================================================ 부록 (초안의 '질문 대비' 표)
def appendix(prs, header_src, title_src):
    qa_style = lambda b: size_map(b, head_delta=0.0)

    # 부록 1: 성공률 그림
    s = new_appendix_slide(prs, header_src, title_src, "(부록) 2D 시뮬레이션 성공률 — 비교는 공정한가? 데이터 양 때문인가?")
    x, y, w, h = add_picture_fit(s, FIGS / "sim_success_500.png", 0.3, 1.12, 12.7, 4.75)
    fair = ("고전 방식에는 로봇에 올릴 V자 인식기와 퍼지 노드를 그대로 썼고, 두 방식 모두 같은 약 500점을 받음(실물 라이다는 한 바퀴 720점). "
            "처음에 쓴 간단한 인식기는 어지러울 때 47%뿐이라 학습이 크게 이기는 것처럼 보였음 → 기준선을 바꿔 다시 잼")
    amount = (f"(한 종류 방에서) 시연만 C_sim과 같은 양으로 늘린 A_eq는 {N2D.pair('A_eq', 'near', 0)}, C_sim은 {N2D.pair('C_sim', 'near', 0)} "
              "→ 개선은 \"직접 지나간 장면에 붙인 정답\" 덕분으로 봄")
    lidar = (f"라이다를 180점으로 배운 첫 C_sim은 실물 실험용으로 정해 둔 물건 배치를 넣은 2D 시뮬레이션에서 {LAYOUT_OLD}, 500점으로 다시 배우자 {LAYOUT_NEW} "
             "→ 학습 때 입력을 실물에 가깝게 맞추는 것이 중요했음")
    paras = [
        T("2D 시뮬레이션, 칸마다 300회, 오차막대 = 95% 신뢰구간. C_sim = 자동 선생 교정(사람 개입 아님). 실제 로봇 성능 아님.",
          color=GRAY, role="small"),
        D(B("비교가 공정한가?  "), fair, sb=4),
        D(B("데이터가 많아서 좋아진 것 아닌가?  "), amount, sb=2),
        D(B("왜 다시 학습했나?  "), lidar, sb=2),
    ]
    add_box(s, 0.3, y + h + 0.05, 12.7, 7.45 - (y + h + 0.05), paras,
            lambda b: size_map(b, small_delta=1.0), 13, 10.5, "부록1 설명")
    set_notes(s, f"""
[질문] 고전 방식과의 비교는 공정한가?
{fair}

[질문] C_sim이 좋아진 건 데이터가 많아서 아닌가?
{amount}

[질문] 왜 다시 학습했나?
{lidar}
""")

    # 부록 2: 데이터 루프
    s = new_appendix_slide(prs, header_src, title_src, "(부록) 모방학습 데이터 루프 — 왜 강화학습이 아닌가? C_sim과 C_real")
    x, y, w, h = add_picture_fit(s, FIGS / "data_loop.png", 0.3, 1.2, 9.2, 6.2, halign="left")
    paras = [
        T(B("왜 강화학습이 아니라 모방학습인가?", color=HEAD), role="head"),
        D("정답을 아는 선생(시뮬레이션)이 있어 따라 하기가 빠르고, 실물에서는 실패 순간 사람이 정답을 주도록 만듦(이번에는 못 함)"),
        D("보상 설계가 필요 없음(강화학습 도킹 [9]은 보상이 드물어 학습이 어려움)"),
        T(B("C_sim과 C_real은 무엇이 다른가?", color=HEAD), role="head", sb=10),
        D(B("C_sim"), " = 2D 시뮬레이터에서 자동 선생(정답 위치를 아는 퍼지)이 A가 지나간 모든 장면에 정답을 붙여 "
          "4회차 미세조정. 사람 개입 아님"),
        D(B("C_real"), " = 실물에서 A + 사람 키보드 개입 장면으로 미세조정(아직 안 함)"),
    ]
    add_box(s, x + w + 0.25, 1.3, 13.1 - (x + w + 0.25), 6.0, paras, qa_style, 14, 11, "부록2 설명")
    set_notes(s, """
[질문] 왜 강화학습이 아니라 모방학습인가?
정답을 아는 선생(시뮬레이션)이 있어 따라 하기가 빠르고, 실물에서는 실패 순간 사람이 정답을 주도록 만들었음(이번에는 해 보지 못함). 보상 설계가 필요 없음(강화학습 도킹 [9]은 보상이 드물어 학습이 어려움).

[질문] C_sim과 C_real은 무엇이 다른가?
C_sim = 2D 시뮬레이터에서 자동 선생(정답 위치를 아는 퍼지)이 A가 지나간 모든 장면에 정답을 붙여 4회차 미세조정. 사람 개입 아님. C_real = 실물에서 A + 사람 키보드 개입 장면으로 미세조정(아직 안 함).
""")

    # 부록 3: 전원 배선과 정지
    s = new_appendix_slide(prs, header_src, title_src, "(부록) 전원 배선과 정지 설계 — 전원은 안전한가? Pi가 멈추면?")
    x, y, w, h = add_picture_fit(s, FIGS / "power_wiring.png", 0.3, 1.15, 8.3, 6.2, halign="left")
    rx = x + w + 0.25
    rw = 13.1 - rx
    paras = [
        T(B("전원은 안전한가?", color=HEAD), role="head"),
        D("퓨즈를 배터리 바로 뒤, 실측 0~7단계 통과. 배터리로 켠 Pi 전압은 4.81~4.85 V로 목표 4.9 V에 못 미침(시험 중 새 경고는 없음)"),
        D("배터리 10.2 V 아래 10초면 Pi를 정상 종료하도록 설계(노드 작성, 실물 미시험. 분압 연결 전이고 자동 종료는 기본 꺼짐)"),
    ]
    _, _, used = add_box(s, rx, 1.3, rw, 1.9, paras, qa_style, 13, 11, "부록3 전원")
    hdr = lambda t: [T(B(t), align="c", color="000000")]
    cell = lambda t: [T(t, color="000000")]
    rows = [
        [hdr("단계"), hdr("측정"), hdr("결과 (12/10~11 실측)")],
        [cell("0"), cell("배터리 전압"), cell("10.66 V (충전 필요)")],
        [cell("1"), cell("충전기 극성"), cell("+12.59 V, 가운데 +")],
        [cell("4"), cell("스위치 끔/켬"), cell("0.00 V / 10.8 V")],
        [cell("5"), cell("XL4016 출력"), cell("출고 상태 10.8 V(입력 그대로) → 5.97 V로 조정")],
        [cell("7"), cell("DFR0884 출력"), cell("5.09 V (USB 두 구멍 모두)")],
    ]
    ty = 1.3 + used + 0.05
    _, _, th = add_table(s, rx, ty, [0.5, 1.15, rw - 1.65], rows, lambda b: size_map(b), 12, 10, 2.4,
                         "부록3 실측 표")
    paras = [
        T(B("Pi가 멈추면?", color=HEAD), role="head"),
        D("ESP32 motor 태스크가 10 ms마다 명령 끊김을 확인. 명령이 0.2 s 끊기면 0.20~0.21 s에 정지가 시작되고, "
          "출력이 0이 되기까지 최대 0.2 s 더 걸린다(코드 기준). 12/13 실제 ESP32(모터 전원 없이, 출력 15%)에서 20번 모두 약 0.24 s에 0이 됨. 출력이 0이 되면 STBY LOW"),
    ]
    add_box(s, rx, ty + th + 0.12, rw, 7.45 - (ty + th + 0.12), paras, qa_style, 13, 10.5, "부록3 정지")
    set_notes(s, """
[질문] 전원은 안전한가?
퓨즈를 배터리 바로 뒤, 실측 0~7단계 통과. 다만 로봇에 달고 배터리로 켠 Pi 전압은 4.81~4.85 V로 목표 4.9 V에 못 미쳤음(시험 중 새 전압 경고는 없음). 배터리 10.2 V 아래 10초면 Pi를 정상 종료하도록 설계(노드 작성, 실물 미시험. 분압 연결 전이고 자동 종료는 기본 꺼짐). 5단계에서 XL4016 출고 상태가 입력 전압 그대로(약 11 V)여서, 측정 없이 모터를 연결했다면 6 V 모터에 약 11 V가 걸렸을 것.

[질문] Pi가 멈추면?
ESP32 motor 태스크가 10 ms마다 명령 끊김을 확인. 명령이 0.2 s 끊기면 0.20~0.21 s에 정지가 시작되고, 출력이 0이 되기까지 최대 0.2 s 더 걸린다(코드 기준). 12/13 실제 ESP32(모터 전원 없이, 출력 15%)에서 20번 모두 약 0.24 s에 0이 됨. 출력이 0이 되면 STBY LOW. (시퀀스 다이어그램은 3장)
""")

    # 부록 4: 충전대 모양과 퍼지 규칙
    s = new_appendix_slide(prs, header_src, title_src, "(부록) 충전대 모양과 퍼지 규칙")
    x, y, w, h = add_picture_fit(s, FIGS / "dock_geometry.png", 0.3, 1.15, 7.0, 4.3, halign="left")
    paras = [
        D("120°·판 8 cm면 판 2 cm 앞 폭이 약 0.15 m = 범퍼 폭. 옆으로 2 cm 어긋나도 범퍼 모서리가 날개에 닿지 않으려면 "
          "3.2 cm 이상 필요(계산) → 약 4 cm 튀어나온 폼 조각(접점 끝~바퀴축 약 0.12 m)으로 정함(실측 11.9 cm)"),
    ]
    add_box(s, 0.3, y + h + 0.08, w, 7.45 - (y + h + 0.08), paras, qa_style, 13, 10.5, "부록4 충전대")
    rx = x + w + 0.3
    rw = 13.1 - rx
    mx, my, mw, mh = add_picture_fit(s, SW_FIGS / "membership.png", rx, 1.15, rw, 2.0)
    hdr = lambda t: [T(B(t), align="c", color="000000")]
    cell = lambda t: [T(t, align="c", color="000000")]
    rows = [
        [hdr("d / α"), hdr("왼쪽큼"), hdr("왼쪽"), hdr("정면"), hdr("오른쪽"), hdr("오른쪽큼")],
        [hdr("멂"), cell("느림, 좌크게"), cell("보통, 좌"), cell("보통, 0"), cell("보통, 우"), cell("느림, 우크게")],
        [hdr("보통"), cell("정지, 좌크게"), cell("느림, 좌"), cell("느림, 0"), cell("느림, 우"), cell("정지, 우크게")],
        [hdr("가까움"), cell("후진, 좌"), cell("정지, 좌"), cell("느림, 0"), cell("정지, 우"), cell("후진, 우")],
    ]
    cw0 = 0.75
    cws = [cw0] + [(rw - cw0) / 5] * 5
    ty = my + mh + 0.12
    _, _, th = add_table(s, rx, ty, cws, rows, lambda b: size_map(b), 11, 10, 1.6, "부록4 규칙 표",
                         first_col_fill="F2F2F2")
    paras = [
        D("d 3단계 × α 5단계 = 규칙 15개, 0차 스게노(규칙 강도 = min, 출력 = 가중평균)"),
        D("출력 v: 후진 −0.05 / 정지 0 / 느림 0.05 / 보통 0.12 m/s, ω: ±0.6, ±0.25, 0 rad/s. 경계값은 실물에 맞춰 따로 고치지 않음"),
    ]
    add_box(s, rx, ty + th + 0.08, rw, 7.45 - (ty + th + 0.08), paras, qa_style, 12, 10, "부록4 퍼지")
    set_notes(s, """
[질문] 충전대 모양은 왜 이렇게?
120°·판 8 cm면 판 2 cm 앞 폭이 약 0.15 m = 범퍼 폭. 옆으로 2 cm 어긋나도 범퍼 모서리가 날개에 닿지 않으려면 3.2 cm 이상 필요해(계산), 약 4 cm 튀어나온 폼 조각(접점 끝~바퀴축 약 0.12 m)으로 정함(실측 11.9 cm).

[질문] 퍼지 규칙은 어떻게 정했나?
거리 d 3단계 × 방향 α 5단계 = 15개. 출력 v: 후진 −0.05 / 정지 0 / 느림 0.05 / 보통 0.12 m/s, ω: ±0.6, ±0.25, 0 rad/s. 경계값은 실물에 맞춰 따로 고치지 않았음.

[질문] Isaac은 왜 안 썼나? → 5장 메모의 문장 그대로.
""")


# ================================================================ main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--template", required=True, help="과목 결과발표 양식 .pptx (5장)")
    ap.add_argument("--out", required=True, help="만들 .pptx 경로")
    ap.add_argument("--info", default=str(REPO / "submit" / "제출정보.json"), help="이름·학번·실물 결과 한 줄(저장소에 없음)")
    ap.add_argument("--no-appendix", action="store_true", help="부록 슬라이드(초안의 질문 대비)를 넣지 않는다")
    a = ap.parse_args()
    if Path(a.info).is_file():
        INFO.update(json.loads(Path(a.info).read_text(encoding="utf-8")))

    prs = Presentation(a.template)
    if len(prs.slides) != 5:
        sys.exit(f"양식 슬라이드 수가 5가 아님: {len(prs.slides)}")
    s = list(prs.slides)
    header_src = find(s[1], "직사각형 1")          # 오른쪽 위 '임베디드 컴퓨팅 기말 발표' 띠
    title_src = find(s[2], "TextBox 10", "응용 설계")
    header_copy = copy.deepcopy(header_src._element)
    title_copy = copy.deepcopy(title_src._element)

    slide1(s[0])
    slide2(s[1])
    slide3(s[2])
    slide4(s[3])
    slide5(s[4])
    class _Wrap:   # 원본 도형을 지운 뒤에도 복사본으로 부록 제목을 만든다
        def __init__(self, el):
            self._element = el
    photo_slide(prs, _Wrap(header_copy), _Wrap(title_copy))
    real_slide(prs, _Wrap(header_copy), _Wrap(title_copy))
    video_slide(prs, _Wrap(header_copy), _Wrap(title_copy))          # 발표는 영상(등지고 출발)으로 끝낸다
    if not a.no_appendix:
        appendix(prs, _Wrap(header_copy), _Wrap(title_copy))

    script = REPO / "submit" / "발표대본.md"          # 있으면 '## N장'의 글을 그 장의 발표자 메모 맨 위에 넣는다(저장소에 없음)
    if script.is_file():
        body = script.read_text(encoding="utf-8").split("\n# 예상 질문")[0]
        slides = list(prs.slides)
        for m in re.finditer(r"^## (\d+)장[^\n]*\n(.*?)(?=^## |^---|\Z)", body, re.S | re.M):
            n = int(m[1]) - 1
            if n < len(slides):
                old = slides[n].notes_slide.notes_text_frame.text.strip()
                set_notes(slides[n], m[2].replace("**", "").strip() + "\n\n――――― 참고(읽지 않아도 됨) ―――――\n" + old)

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    prs.save(out)
    print(f"저장: {out}  (슬라이드 {len(prs.slides)}장)")
    for w in WARN:
        print("WARNING:", w)


if __name__ == "__main__":
    main()
