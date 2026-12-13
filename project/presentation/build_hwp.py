#!/usr/bin/env python3
"""과목 한글 양식(.hwp)에 글·사진을 채워 .hwp와 .pdf를 만든다.

순서: 양식 .hwp -> (rhwp) .hwpx -> 이 스크립트가 XML을 고침 -> .hwpx -> (rhwp) .hwp, .pdf
rhwp는 오픈소스 한글 엔진(https://github.com/edwardkim/rhwp, HOP 앱이 쓰는 것과 같은 엔진)이다.

사용법 (저장소 루트에서):
    python project/presentation/build_hwp.py jisan  --template "<붙임3 양식.hwp>"      --text project/presentation/hwp_text/지산학보고서.md --out "submit/지산학보고서.hwp"
    python project/presentation/build_hwp.py paper  --template "<결과보고서_팀명.hwp>" --text project/presentation/hwp_text/논문_시스템.md   --out "submit/논문.hwp" --author student1

지키는 것
- 양식, 만든 파일, 이름·학번(submit/제출정보.json), 사진(submit/사진/)은 저장소에 넣지 않는다(submit/은 .gitignore).
- 글에서 [[...]]는 사람이 확인하거나 채울 곳이고 빨간 글씨로 나온다. 실물 결과를 지어 채우지 않는다.

글 형식 (markdown 비슷하게)
    # 1. 제목        ## 소제목        ### 작은 제목        - 글머리        **굵게**        [[확인할 곳]]
    @fig 열쇠 | 파일 | 설명 | 폭(mm)            그림 하나. 글에서는 {fig:열쇠} -> "그림 3"
    @photos 파일 = 설명 ; 파일 = 설명           사진을 한 줄에 나란히 (없는 파일은 빨간 "사진 자리")
    @table 열쇠 | 설명 | 3,5,2                  다음 줄부터 |칸|칸| 형식. 첫 줄은 제목 줄. 글에서는 {tbl:열쇠}
    @box                                        다음 @end까지 테두리 상자(사진 자리 안내 등)
"""
from __future__ import annotations

import argparse
import copy
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from lxml import etree
from PIL import Image, ImageFont, ImageOps

REPO = Path(__file__).resolve().parents[2]
NS = {
    "hp": "http://www.hancom.co.kr/hwpml/2011/paragraph",
    "hh": "http://www.hancom.co.kr/hwpml/2011/head",
    "hc": "http://www.hancom.co.kr/hwpml/2011/core",
    "hs": "http://www.hancom.co.kr/hwpml/2011/section",
    "opf": "http://www.idpf.org/2007/opf/",
}
HP, HH, HC, OPF = ("{%s}" % NS[k] for k in ("hp", "hh", "hc", "opf"))
MM = 7200 / 25.4                       # 1mm = 283.46 HWPUNIT
FIG_DIRS = [REPO / "project/presentation/figs", REPO / "project/sim_gazebo/figs",
            REPO / "project/learning/results", REPO]


def find_rhwp(arg):
    for c in [arg, os.environ.get("RHWP"), REPO / "submit/tools/rhwp/rhwp.exe", shutil.which("rhwp")]:
        if c and Path(c).exists():
            return str(c)
    sys.exit("rhwp를 못 찾았습니다. --rhwp 경로를 주세요.")


def run(*a):
    r = subprocess.run([str(x) for x in a], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        sys.exit("실패: %s\n%s\n%s" % (" ".join(map(str, a))[:200], r.stdout[-800:], r.stderr[-800:]))
    return r.stdout


class Hwpx:
    """풀어 놓은 hwpx 폴더. 글자·문단·테두리 모양을 더하고 문단·표·그림을 만든다."""

    def __init__(self, folder: Path, photo_dir: Path):
        self.dir, self.photos = folder, photo_dir
        self.sec = etree.parse(str(folder / "Contents/section0.xml"))
        self.head = etree.parse(str(folder / "Contents/header.xml"))
        self.hpf = etree.parse(str(folder / "Contents/content.hpf"))
        self.root = self.sec.getroot()
        self.ids = max([int(p.get("id") or 0) for p in self.root.iter(HP + "p")] + [0]) + 1000
        self.nimg, self.z, self.cache, self.missing = 0, 100, {}, []
        self.empty = "0"                                           # 빈 문단의 글자 모양

    # ---- 모양 더하기
    def _add(self, group, item):
        g = next(self.head.iter(HH + group))
        nid = str(max(int(e.get("id")) for e in g) + 1)
        item.set("id", nid)
        g.append(item)
        g.set("itemCnt", str(len(g)))
        return nid

    def char(self, base, height=None, color=None, bold=None, spacing=None):
        key = ("c", base, height, color, bold, spacing)
        if key in self.cache:
            return self.cache[key]
        c = copy.deepcopy(next(x for x in self.head.iter(HH + "charPr") if x.get("id") == str(base)))
        if height:
            c.set("height", str(height))
        if color:
            c.set("textColor", color)
        if spacing is not None:
            for k in c.find(HH + "spacing").attrib:
                c.find(HH + "spacing").set(k, str(spacing))
        b = c.find(HH + "bold")
        if bold and b is None:
            c.insert(list(c).index(c.find(HH + "underline")), etree.Element(HH + "bold"))
        if bold is False and b is not None:
            c.remove(b)
        self.cache[key] = self._add("charProperties", c)
        return self.cache[key]

    def para(self, base, align="JUSTIFY", intent=0, left=0, prev=0, nxt=0, line=160, keep=False):
        key = ("p", base, align, intent, left, prev, nxt, line, keep)
        if key in self.cache:
            return self.cache[key]
        p = copy.deepcopy(next(x for x in self.head.iter(HH + "paraPr") if x.get("id") == str(base)))
        p.find(HH + "align").set("horizontal", align)
        p.find(HH + "breakSetting").set("keepWithNext", "1" if keep else "0")
        p.find(HH + "breakSetting").set("breakNonLatinWord", "KEEP_WORD")
        for m, mul in zip(p.iter(HH + "margin"), (1, 2)):          # case는 그대로, default는 두 배로 적는 형식
            for name, v in (("intent", intent), ("left", left), ("prev", prev), ("next", nxt)):
                m.find(HC + name).set("value", str(int(v * mul)))
        for ls in p.iter(HH + "lineSpacing"):
            ls.set("value", str(line))
        self.cache[key] = self._add("paraProperties", p)
        return self.cache[key]

    def border(self, fill=None, color="#000000", kind="SOLID", width="0.12 mm"):
        key = ("b", fill, color, kind, width)
        if key in self.cache:
            return self.cache[key]
        b = etree.Element(HH + "borderFill", threeD="0", shadow="0", centerLine="NONE", breakCellSeparateLine="0", id="0")
        for t in ("slash", "backSlash"):
            etree.SubElement(b, HH + t, type="NONE", Crooked="0", isCounter="0")
        for t in ("leftBorder", "rightBorder", "topBorder", "bottomBorder"):
            etree.SubElement(b, HH + t, type=kind, width=width, color=color)
        etree.SubElement(b, HH + "diagonal", type="SOLID", width="0.1 mm", color="#000000")
        if fill:
            f = etree.SubElement(b, HC + "fillBrush")
            etree.SubElement(f, HC + "winBrush", faceColor=fill, hatchColor="#999999", alpha="0")
        self.cache[key] = self._add("borderFills", b)
        return self.cache[key]

    # ---- 문단
    def p(self, runs, para, page_break=False):
        """runs: [(글자모양, 글 또는 원소)]"""
        self.ids += 1
        e = etree.Element(HP + "p", id=str(self.ids), paraPrIDRef=para, styleIDRef="0",
                          pageBreak="1" if page_break else "0", columnBreak="0", merged="0")
        for c, t in runs or [(self.empty, "")]:
            r = etree.SubElement(e, HP + "run", charPrIDRef=str(c))
            if isinstance(t, str):
                etree.SubElement(r, HP + "t").text = t
            else:
                r.append(t)
        return e

    def rich(self, text, char, red, bold):
        out = []
        for part in re.split(r"(\*\*.+?\*\*|\[\[.+?\]\])", text):
            if not part:
                continue
            if part.startswith("**"):
                out.append((bold, part[2:-2]))
            elif part.startswith("[["):
                out.append((red, "[" + part[2:-2] + "]"))
            else:
                out.append((char, part))
        return out

    # ---- 그림
    def locate(self, name):
        for d in [self.photos] + FIG_DIRS:
            for ext in ("", ".jpg", ".jpeg", ".png", ".webp"):
                f = Path(d) / (name + ext)
                if f.is_file():
                    return f
        return None

    def pic(self, path: Path, width_mm, max_h_mm=None):
        im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
        ratio = im.height / im.width
        if max_h_mm and width_mm * ratio > max_h_mm:
            width_mm = max_h_mm / ratio
        px = int(min(im.width, width_mm / 25.4 * 220))              # 220dpi면 인쇄에 충분
        im = im.resize((px, max(1, int(px * ratio))), Image.LANCZOS)
        buf = io.BytesIO()
        photo = path.suffix.lower() in (".jpg", ".jpeg", ".webp")
        im.save(buf, "JPEG", quality=86) if photo else im.save(buf, "PNG", optimize=True)
        self.nimg += 1
        ext = "jpg" if photo else "png"
        iid = "pj%d" % self.nimg
        (self.dir / "BinData").mkdir(exist_ok=True)
        (self.dir / ("BinData/%s.%s" % (iid, ext))).write_bytes(buf.getvalue())
        etree.SubElement(next(self.hpf.iter(OPF + "manifest")), OPF + "item", id=iid,
                         href="BinData/%s.%s" % (iid, ext), attrib={"media-type": "image/jpeg" if photo else "image/png", "isEmbeded": "1"})
        w, h = int(width_mm * MM), int(width_mm * ratio * MM)
        dw, dh = im.width * 75, im.height * 75
        self.z += 1
        x = etree.Element(HP + "pic", id=str(900000000 + self.z), zOrder=str(self.z), numberingType="PICTURE",
                          textWrap="TOP_AND_BOTTOM", textFlow="BOTH_SIDES", lock="0", dropcapstyle="None", href="",
                          groupLevel="0", instid=str(700000000 + self.z), reverse="0")
        S = lambda tag, **k: etree.SubElement(x, HP + tag, **{a: str(v) for a, v in k.items()})
        S("offset", x=0, y=0); S("orgSz", width=w, height=h); S("curSz", width=w, height=h)
        S("flip", horizontal=0, vertical=0)
        S("rotationInfo", angle=0, centerX=w // 2, centerY=h // 2, rotateimage=1)
        ri = S("renderingInfo")
        for t in ("transMatrix", "scaMatrix", "rotMatrix"):
            etree.SubElement(ri, HC + t, e1="1", e2="0", e3="0", e4="0", e5="1", e6="0")
        rect = S("imgRect")
        for i, (a, b) in enumerate(((0, 0), (w, 0), (w, h), (0, h))):
            etree.SubElement(rect, HC + "pt%d" % i, x=str(a), y=str(b))
        S("imgClip", left=0, right=dw, top=0, bottom=dh)
        S("inMargin", left=0, right=0, top=0, bottom=0)
        S("imgDim", dimwidth=dw, dimheight=dh)
        etree.SubElement(x, HC + "img", binaryItemIDRef=iid, bright="0", contrast="0", effect="REAL_PIC", alpha="0")
        S("effects")
        S("sz", width=w, widthRelTo="ABSOLUTE", height=h, heightRelTo="ABSOLUTE", protect=0)
        S("pos", treatAsChar=1, affectLSpacing=0, flowWithText=1, allowOverlap=0, holdAnchorAndSO=0, vertRelTo="PARA",
          horzRelTo="PARA", vertAlign="TOP", horzAlign="LEFT", vertOffset=0, horzOffset=0)
        S("outMargin", left=0, right=0, top=0, bottom=0)
        return x, h

    @staticmethod
    def add_caption(obj, para, width, side, gap):
        """그림·표에 설명을 묶는다(따로 떨어지지 않음). outMargin 바로 뒤에 들어가야 한다."""
        c = etree.Element(HP + "caption", side=side, fullSz="0", width=str(width), gap=str(gap), lastWidth=str(width))
        sl = etree.SubElement(c, HP + "subList", id="", textDirection="HORIZONTAL", lineWrap="BREAK", vertAlign="TOP", linkListIDRef="0",
                              linkListNextIDRef="0", textWidth="0", textHeight="0", hasTextRef="0", hasNumRef="0")
        sl.append(para)
        obj.find(HP + "outMargin").addnext(c)

    # ---- 표: rows = [[ [문단,...] 또는 (문단들, 테두리모양) ]]
    def table(self, rows, widths, heights, border, pad=(400, 400, 160, 160), header=True, caption=None, side="TOP"):
        self.z += 1
        W, H = sum(widths), sum(heights)
        t = etree.Element(HP + "tbl", id=str(800000000 + self.z), zOrder=str(self.z), numberingType="TABLE",
                          textWrap="TOP_AND_BOTTOM", textFlow="BOTH_SIDES", lock="0", dropcapstyle="None", pageBreak="CELL",
                          repeatHeader="1" if header else "0", rowCnt=str(len(rows)), colCnt=str(len(widths)), cellSpacing="0",
                          borderFillIDRef=border, noAdjust="0")
        S = lambda e, tag, **k: etree.SubElement(e, HP + tag, **{a: str(v) for a, v in k.items()})
        S(t, "sz", width=W, widthRelTo="ABSOLUTE", height=H, heightRelTo="ABSOLUTE", protect=0)
        S(t, "pos", treatAsChar=1, affectLSpacing=0, flowWithText=1, allowOverlap=0, holdAnchorAndSO=0, vertRelTo="PARA",
          horzRelTo="COLUMN", vertAlign="TOP", horzAlign="LEFT", vertOffset=0, horzOffset=0)
        S(t, "outMargin", left=0, right=0, top=0, bottom=0)
        if caption is not None:                                     # 표 제목을 표에 붙여 다른 쪽으로 떨어지지 않게
            self.add_caption(t, caption, W, side, 850 if side == "TOP" else 300)
        S(t, "inMargin", left=pad[0], right=pad[1], top=pad[2], bottom=pad[3])
        for r, row in enumerate(rows):
            tr = S(t, "tr")
            for c, cell in enumerate(row):
                paras, bf = cell if isinstance(cell, tuple) else (cell, border)
                tc = S(tr, "tc", name="", header=1 if header and r == 0 else 0, hasMargin=0, protect=0, editable=0, dirty=0, borderFillIDRef=bf)
                sl = S(tc, "subList", id="", textDirection="HORIZONTAL", lineWrap="BREAK", vertAlign="CENTER", linkListIDRef=0,
                       linkListNextIDRef=0, textWidth=0, textHeight=0, hasTextRef=0, hasNumRef=0)
                for q in paras:
                    sl.append(q)
                S(tc, "cellAddr", colAddr=c, rowAddr=r)
                S(tc, "cellSpan", colSpan=1, rowSpan=1)
                S(tc, "cellSz", width=widths[c], height=heights[r])
                S(tc, "cellMargin", left=pad[0], right=pad[1], top=pad[2], bottom=pad[3])
        return t

    def save(self, out: Path):
        for e in self.root.iter(HP + "linesegarray"):            # 줄 나눔 기록은 지우고 다시 계산하게 둔다
            e.set("_del", "1")
        for e in [e for e in self.root.iter(HP + "linesegarray")]:
            e.getparent().remove(e)
        self.sec.write(str(self.dir / "Contents/section0.xml"), encoding="UTF-8", xml_declaration=True, standalone=True)
        self.head.write(str(self.dir / "Contents/header.xml"), encoding="UTF-8", xml_declaration=True, standalone=True)
        self.hpf.write(str(self.dir / "Contents/content.hpf"), encoding="UTF-8", xml_declaration=True, standalone=True)
        used = {i.get("binaryItemIDRef") for i in self.root.iter(HC + "img")}
        man = next(self.hpf.iter(OPF + "manifest"))
        for it in list(man):                                      # 양식 견본 그림은 뺀다
            if (it.get("href") or "").startswith("BinData/") and it.get("id") not in used:
                f = self.dir / it.get("href")
                f.unlink(missing_ok=True)
                man.remove(it)
        self.hpf.write(str(self.dir / "Contents/content.hpf"), encoding="UTF-8", xml_declaration=True, standalone=True)
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(self.dir / "mimetype", "mimetype", zipfile.ZIP_STORED)
            for f in sorted(self.dir.rglob("*")):
                if f.is_file() and f.name != "mimetype" and "rhwp" not in f.name and f.name not in ("PrvImage.png",):
                    z.write(f, f.relative_to(self.dir).as_posix())


# ------------------------------------------------------------------ 글 -> 문단
class Writer:
    def __init__(self, x: Hwpx, width, style, info):
        self.x, self.w, self.s, self.info = x, width, style, info
        self.fn = ImageFont.truetype(r"C:\Windows\Fonts\malgun.ttf", 100)
        self.nums = {"fig": {}, "tbl": {}}

    def number(self, text):
        n = {"fig": 0, "tbl": 0}
        for line in text.splitlines():
            m = re.match(r"@(fig|table)\s+([^|]+)\|", line)
            if m:
                k = "fig" if m[1] == "fig" else "tbl"
                n[k] += 1
                self.nums[k][m[2].strip()] = n[k]
            elif line.startswith("@photos"):
                for item in line[7:].split(";"):
                    n["fig"] += 1
                    self.nums["fig"][item.split("=")[0].strip()] = n["fig"]

    def ref(self, t):
        def f(m):
            if m[1] == "info":
                return str(self.info.get(m[2]) or "[[%s 기입]]" % m[2])
            v = self.nums[m[1]].get(m[2])
            if v is None:
                sys.exit("없는 번호: " + m[0])
            return ("그림 %d" if m[1] == "fig" else "표 %d") % v
        return re.sub(r"\{(fig|tbl|info):([^}]+)\}", f, t)

    def lines(self, text, pt, width):
        text = re.sub(r"\*\*|\[\[|\]\]", "", text)
        w = self.fn.getlength(text) / 100 * pt * 100                # HWPUNIT (1pt = 100)
        return max(1, int(w * 1.04 // max(width, 1)) + 1)

    def caption(self, kind, n, text):
        s = self.s
        return self.x.p(self.x.rich("[%s%d] %s" % (kind, n, text), s["cap"], s["cap_red"], s["cap"]), s["p_cap" if kind == "그림" else "p_capt"])

    def cell(self, text, para, char, bold, red):
        return [self.x.p(self.x.rich(t.strip(), char, red, bold), para) for t in text.split("<br>")]

    def placeholder(self, label, w, h, caption=None):
        s, x = self.s, self.x
        return x.table([[[x.p([(s["cap_red"], "[사진 자리] " + label)], s["p_center"])]]], [w], [h], x.border(color="#C00000", kind="DASH"), header=False, caption=caption, side="BOTTOM")

    def render(self, text):
        s, x, out, L = self.s, self.x, [], text.splitlines()
        self.number(text)
        i, brk = 0, -1
        while i < len(L):
            if 0 <= brk < len(out):
                out[brk].set("pageBreak", "1")
                brk = -1
            t = L[i].rstrip()
            i += 1
            if not t or t.startswith("<!--") or t.startswith(">"):
                continue
            t = self.ref(t)
            if t == "@newpage":                                     # 다음 문단을 새 쪽에서 시작
                brk = len(out)
                continue
            if t.startswith("@fig"):
                key, f, cap, mm = [v.strip() for v in t[4:].split("|")]
                path, mm = x.locate(f), min(float(mm), self.w / MM)
                capt = self.caption("그림", self.nums["fig"][key], cap)
                if path:
                    pic, _ = x.pic(path, mm, s["max_h"])
                    pw = int(pic.find(HP + "sz").get("width"))
                    x.add_caption(pic, capt, pw, "BOTTOM", 300)
                    if self.lines("[그림00] " + cap, s["cap_pt"], pw) > 1:
                        print("  설명이 두 줄입니다(그림이 위 글을 덮을 수 있음). 줄이세요:", cap)
                    out.append(x.p([(s["body"], pic)], s["p_pic"]))
                else:
                    x.missing.append(f)
                    out.append(x.p([(s["body"], self.placeholder(cap, int(mm * MM), int(mm * .5 * MM), capt))], s["p_pic"]))
                out.append(x.p([], s["p_gap"]))
            elif t.startswith("@photos"):
                items = [[v.strip() for v in a.split("=", 1)] for a in t[7:].split(";")]
                out.append(self.photo_row(items))
                out.append(x.p([], s["p_gap"]))
            elif t.startswith("@table"):
                key, cap, ratio = [v.strip() for v in t[6:].split("|")]
                rows = []
                while i < len(L) and L[i].startswith("|"):
                    rows.append([c.strip() for c in self.ref(L[i]).strip().strip("|").split("|")])
                    i += 1
                out.append(self.data_table(rows, [float(v) for v in ratio.split(",")], self.caption("표", self.nums["tbl"][key], cap)))
                out.append(x.p([], s["p_gap"]))
            elif t.startswith("### "):
                out.append(x.p(x.rich(t[4:], s["h3"], s["red"], s["h3"]), s["p_h3"]))
            elif t.startswith("## "):
                out.append(x.p(x.rich(t[3:], s["h2"], s["red"], s["h2"]), s["p_h2"]))
            elif t.startswith("# "):
                out.append(x.p(x.rich(t[2:], s["h1"], s["red"], s["h1"]), s["p_h1"]))
            elif t.startswith("- "):
                out.append(x.p([(s["body"], "• ")] + x.rich(t[2:], s["body"], s["red"], s["bold"]), s["p_li"]))
            elif re.match(r"\[\d+\] ", t):
                out.append(x.p(x.rich(t, s["ref"], s["red"], s["ref"]), s["p_ref"]))
            else:
                out.append(x.p(x.rich(t, s["body"], s["red"], s["bold"]), s["p_body"]))
        return out

    def photo_row(self, items):
        s, x, n = self.s, self.x, len(items)
        cw = self.w // n
        none = x.border(kind="NONE")
        inner = cw - 300
        hmax = s["photo_h"]
        top, bot, hh = [], [], 0
        for f, cap in items:
            path = x.locate(f)
            if path:
                pic, h = x.pic(path, inner / MM, hmax)
                top.append([x.p([(s["body"], pic)], s["p_cell_pic"])])
            else:
                x.missing.append(f)
                h = int(min(inner * .62, hmax * MM))
                top.append([x.p([(s["body"], self.placeholder(cap, inner, h))], s["p_cell_pic"])])
            hh = max(hh, h)
            bot.append([self.caption("그림", self.nums["fig"][f], cap)])
        capl = max(self.lines("[그림00] " + c, s["cap_pt"], inner) for _, c in items)
        t = x.table([top, bot], [cw] * n, [hh + 300, int(capl * s["cap_pt"] * 100 * 1.35 + 300)], none, pad=(140, 140, 100, 60), header=False)
        return x.p([(s["body"], t)], s["p_tbl"])

    def data_table(self, rows, ratio, caption=None):
        s, x = self.s, self.x
        tot = sum(ratio)
        widths = [int(self.w * r / tot) for r in ratio]
        widths[-1] += self.w - sum(widths)
        head, body = x.border(fill="#EDEDED"), x.border()
        R, H = [], []
        plain = lambda v: re.sub(r"[\[\]*]", "", v)
        mid = [all(len(plain(v)) <= s["center_len"] for q in rows[1:] if len(q) > c for v in q[c].split("<br>")) for c in range(len(widths))]
        for k, row in enumerate(rows):
            if len(row) != len(widths):
                sys.exit("표 칸 수가 다름: %s" % row)
            cells, h = [], 0
            for c, txt in enumerate(row):
                center = k == 0 or mid[c]
                cells.append((self.cell(txt, s["p_center"] if center else s["p_left"], s["cell_b"] if k == 0 else s["cell"], s["cell_b"], s["cell_red"]),
                              head if k == 0 else body))
                h = max(h, sum(self.lines(v, s["cell_pt"], widths[c] - 800) for v in txt.split("<br>")))
            R.append(cells)
            H.append(int(h * s["cell_pt"] * 100 * 1.4 + 340))
        return x.p([(s["body"], x.table(R, widths, H, body, caption=caption))], s["p_tbl"])


# ------------------------------------------------------------------ 양식 채우기
def top(x):
    return [e for e in x.root if e.tag == HP + "p"]


def txt(e):
    return "".join(t.text or "" for t in e.iter(HP + "t"))


def set_cell(x, tbl, r, c, text, red=None, char=None):
    for tc in tbl.iterfind("hp:tr/hp:tc", NS):
        a = tc.find("hp:cellAddr", NS)
        if (int(a.get("rowAddr")), int(a.get("colAddr"))) == (r, c):
            p = tc.find("hp:subList/hp:p", NS)
            runs = p.findall("hp:run", NS)
            cp = char or runs[0].get("charPrIDRef")
            for e in runs:
                p.remove(e)
            for k, (cc, t) in enumerate(x.rich(text, cp, red or cp, cp)):
                rr = etree.Element(HP + "run", charPrIDRef=str(cc))
                etree.SubElement(rr, HP + "t").text = t
                p.insert(k, rr)
            return
    sys.exit("칸 없음 %d,%d" % (r, c))


def drop_missing_photos(x: Hwpx, text):
    """낼 때(--final): 파일이 없는 사진 자리를 글에서 뺀다. 없는 그림을 글에서 {fig:}로 부르면 render가 멈춰서 알려 준다."""
    out = []
    for line in text.splitlines():
        if line.startswith("@fig"):
            f = line[4:].split("|")[1].strip()
            if not x.locate(f):
                print("  사진이 없어 뺌:", f)
                continue
        elif line.startswith("@photos"):
            items = [a.strip() for a in line[7:].split(";")]
            have = [a for a in items if x.locate(a.split("=")[0].strip())]
            for a in items:
                if a not in have:
                    print("  사진이 없어 뺌:", a)
            if not have:
                continue
            line = "@photos " + " ; ".join(have)
        out.append(line)
    kept = []
    for i, line in enumerate(out):                                  # 사진만 있던 소제목은 같이 뺀다
        nxt = next((v for v in out[i + 1:] if v.strip()), "#")
        if line.startswith("### ") and nxt.startswith("#"):
            print("  내용이 없어 뺌:", line)
            continue
        kept.append(line)
    return "\n".join(kept)


def build_jisan(x: Hwpx, text, info):
    B = 38
    s = dict(body=x.char(B, 1050, spacing=-5), bold=x.char(B, 1050, bold=True, spacing=-5), red=x.char(B, 1050, "#C00000", True, -5),
             h1=x.char(B, 1300, bold=True, spacing=-5), h2=x.char(B, 1200, "#111111", True, -5), h3=x.char(B, 1080, bold=True, spacing=-5),
             cap=x.char(B, 900, spacing=-5), cap_red=x.char(B, 900, "#C00000", True, -5), cell=x.char(B, 920, spacing=-5),
             cell_b=x.char(B, 920, bold=True, spacing=-5), cell_red=x.char(B, 920, "#C00000", True, -5), ref=x.char(B, 900, spacing=-5),
             p_body=x.para(34, intent=1000, line=165, nxt=200), p_li=x.para(34, left=1300, intent=-900, line=160, nxt=80),
             p_h1=x.para(34, "LEFT", prev=600, nxt=300, keep=True), p_h2=x.para(34, "LEFT", prev=900, nxt=300, keep=True),
             p_h3=x.para(34, "LEFT", prev=400, nxt=150, keep=True), p_cap=x.para(34, "CENTER", prev=100, nxt=250, line=130), p_capt=x.para(34, "CENTER", prev=200, nxt=100, line=130, keep=True),
             p_pic=x.para(34, "CENTER", prev=200, line=100, keep=True), p_tbl=x.para(34, "CENTER", line=100), p_gap=x.para(34, line=60),
             p_center=x.para(34, "CENTER", line=135), p_left=x.para(34, "LEFT", line=135), p_cell_pic=x.para(34, "CENTER", line=100),
             p_ref=x.para(34, left=1500, intent=-1500, line=140), cap_pt=9, cell_pt=9.2, max_h=150, photo_h=66, center_len=14)
    x.empty = s["cap"]
    w = Writer(x, 48000, s, info)
    P = top(x)
    main = P[2].find(".//hp:tbl", NS)
    G = lambda k: "[[기입]]" if not info.get(k) else str(info[k])
    red = x.char(17, color="#C00000")
    for (r, c), v in {
        (1, 3): G("마이크로디그리명"), (1, 9): "임베디드컴퓨팅", (2, 3): G("팀명"), (2, 9): G("팀인원") + " 명",
        (3, 5): "지자체명 : %s          담당자: %s" % (G("지자체명"), G("지자체담당자")),
        (4, 5): "기업명 : %s          담당자: %s" % (G("기업명"), G("기업담당자")),
        (6, 3): G("지도교수"), (6, 9): G("수행기간"), (7, 3): info["프로젝트명"],
        (26, 2): "%s          (서명)" % G("대표학생"), (26, 8): "%s          (서명)" % G("지도교수"),
    }.items():
        set_cell(x, main, r, c, v, red)
    sign = x.photos and Path(x.photos).parent / str(info.get("대표학생서명") or "-")          # 본인이 준 서명 그림(submit/에만 있음). 교수님 칸에는 넣지 않는다
    if sign and sign.is_file():
        set_cell(x, main, 26, 2, "%s   (서명) " % G("대표학생"), red)
        tc = next(t for t in main.iterfind("hp:tr/hp:tc", NS) if (t.find("hp:cellAddr", NS).get("rowAddr"), t.find("hp:cellAddr", NS).get("colAddr")) == ("26", "2"))
        p = tc.find("hp:subList/hp:p", NS)
        last = p.findall("hp:run", NS)[-1]
        rr = etree.Element(HP + "run", charPrIDRef=last.get("charPrIDRef"))
        rr.append(x.pic(sign, 11, 6)[0])
        etree.SubElement(rr, HP + "t")
        last.addnext(rr)
    set_cell(x, main, 5, 3, "■ 논문 및 보고서         ■ 시제품         □ 기타(            )")
    cell_char = lambda r, c: next(tc for tc in main.iterfind("hp:tr/hp:tc", NS) if (int(tc.find("hp:cellAddr", NS).get("rowAddr")), int(tc.find("hp:cellAddr", NS).get("colAddr"))) == (r, c)
                                  ).find("hp:subList/hp:p/hp:run", NS).get("charPrIDRef")
    contact = cell_char(11, 9), cell_char(12, 9)                    # 양식 2번째 줄부터는 연락처 칸 글꼴이 달라 줄이 넘침 -> 첫 줄 글꼴을 씀
    for k, m in enumerate(info["팀원"]):
        r = 11 + 2 * k
        g = lambda f: "[[기입]]" if not m.get(f) else str(m[f]) + (" [[학년]]" if f == "학번학년" and str(m[f]).rstrip().endswith("/") else "")
        for (rr, c), v in {(r, 1): g("마이크로디그리"), (r, 4): g("학과"), (r, 5): g("학번학년"), (r, 7): g("성명"), (r, 9): g("연락처"), (r + 1, 9): g("이메일")}.items():
            set_cell(x, main, rr, c, v, red, None if c != 9 else x.char(int(contact[rr - r]), height=850) if len(v) > 18 and "@" in v else contact[rr - r])
    for p in main.iter(HP + "p"):                                   # 제출 날짜
        if re.search(r"2026년\s+월\s+일", txt(p)):
            for t in p.iter(HP + "t"):
                t.text = "2026년   12월   14일"
                break
    # 본문: 글을 "# 1" ... "# 5"로 나눠 양식 제목 뒤에 넣고 빈 문단·안내 글은 지운다
    w.number(text)
    sections = {int(m[0]): m[1] for m in re.findall(r"(?ms)^# (\d)\b[^\n]*\n(.*?)(?=^# \d|\Z)", text)}
    heads = {}
    for e in P:
        tb = e.find(".//hp:tbl", NS)
        m = re.match(r"(\d)\.", txt(tb).strip()) if tb is not None and tb.get("colCnt") == "2" and tb.get("rowCnt") == "1" else None
        if m:
            heads[int(m[1])] = e
    budget = [e for e in P if e.find(".//hp:tbl", NS) is not None and re.match(r"◇\s*(지원비 사용내역|상세 지출내역)", txt(e).strip())]
    keep = set(map(id, P[:3] + list(heads.values()) + budget))
    for e in P[3:]:
        if id(e) not in keep:
            x.root.remove(e)
    full = text
    for n, h in heads.items():
        if n in (1, 4, 5):                                          # 4장은 제목만 앞쪽 끝에 남지 않게 새 쪽에서 시작
            h.set("pageBreak", "1")
        if n in (2, 3):                                             # 새 쪽에서 시작하는 제목 앞에 빈 문단을 두면 빈 쪽이 생김
            h.addprevious(x.p([], s["p_gap"]))
        pos = h
        tbl = h.find(".//hp:tbl", NS)                               # 제목 표가 글 위에 뜨지 않게 글자처럼 취급
        tbl.find("hp:pos", NS).set("treatAsChar", "1")
        gap = x.p([], s["p_gap"])
        pos.addnext(gap)
        pos = gap
        w2 = Writer(x, 48000, s, info)
        w2.number(full)
        w2.number = lambda t: None                                  # 번호는 문서 전체에서 이어짐
        for e in w2.render(sections.get(n, "")):
            pos.addnext(e)
            pos = e
        if n == 5:
            for b in budget:
                b.find(".//hp:tbl", NS).find("hp:pos", NS).set("treatAsChar", "1")
                x.root.remove(b)
                pos.addnext(b)
                pos = b
                g2 = x.p([], s["p_gap"])
                pos.addnext(g2)
                pos = g2
    t1, t2 = (b.find(".//hp:tbl", NS) for b in budget)
    black = t1.find("hp:tr[2]/hp:tc/hp:subList/hp:p/hp:run", NS).get("charPrIDRef")
    redb = x.char(black, color="#C00000")
    for tb, rows, n in ((t1, info["지원비"], 4), (t2, info["지출"], 5)):
        for r in range(5):
            for c in range(n):
                set_cell(x, tb, 2 + r, c, rows[r][c] if r < len(rows) else ("" if not (n == 4 and c == 3) else " "), redb, black)
    set_cell(x, t1, 7, 2, info["지원비합계"], redb, black)
    set_cell(x, t2, 7, 3, info["지출합계"], redb, black)
    return w


def build_paper(x: Hwpx, text, info, author):
    B = 5
    s = dict(body=x.char(B, 1000), bold=x.char(B, 1000, bold=True), red=x.char(B, 1000, "#C00000", True), h1=x.char(90, 1150), h2=x.char(90, 1050),
             h3=x.char(90, 1000), cap=x.char(B, 880), cap_red=x.char(B, 880, "#C00000", True), cell=x.char(B, 820, spacing=-4), cell_b=x.char(B, 820, bold=True, spacing=-4),
             cell_red=x.char(B, 820, "#C00000", True, -4), ref=x.char(B, 880), p_body=x.para(84, intent=1000, line=155),
             p_li=x.para(84, left=1000, intent=-1000, line=150), p_h1=x.para(14, "CENTER", prev=1100, nxt=700, keep=True),
             p_h2=x.para(84, "LEFT", prev=800, nxt=350, keep=True), p_h3=x.para(84, "LEFT", prev=400, nxt=150, keep=True),
             p_cap=x.para(14, "CENTER", prev=150, nxt=450, line=125), p_capt=x.para(14, "CENTER", prev=300, nxt=100, line=125, keep=True), p_pic=x.para(14, "CENTER", prev=350, line=100, keep=True),
             p_tbl=x.para(14, "CENTER", line=100), p_gap=x.para(84, line=70), p_center=x.para(14, "CENTER", line=125),
             p_left=x.para(84, "LEFT", line=125), p_cell_pic=x.para(14, "CENTER", line=100), p_ref=x.para(84, "LEFT", left=1500, intent=-1500, line=135),
             cap_pt=8.8, cell_pt=8.2, max_h=95, photo_h=58, center_len=12)
    meta = dict(re.findall(r"(?m)^> (\S+?): (.+)$", text))
    me = info["논문저자"][author]
    G = lambda k: me.get(k) or "[%s 기입]" % k
    P = top(x)
    box = P[2].find(".//hp:tbl", NS)
    C = box.findall("hp:tr/hp:tc/hp:subList/hp:p", NS)

    def put(p, value):                                              # 첫 글자 모양을 지키고 글만 바꿈
        ts = [t for r in p.findall("hp:run", NS) for t in r.findall("hp:t", NS)]
        ts[0].text = value
        for c in list(ts[0]):
            ts[0].remove(c)
        for t in ts[1:]:
            t.getparent().remove(t)
    put(C[0], meta["제목"])
    # 저자 줄: 각주 하나만 남김
    foot = [r for r in C[2].iter(HP + "ctrl") if r.find("hp:footNote", NS) is not None]
    for f in foot[1:]:
        f.getparent().remove(f)
    runs = C[2].findall("hp:run", NS)
    first = next(r for r in runs if r.find("hp:t", NS) is not None)
    put(C[2], " ".join(G("성명")) if me.get("성명") else "[성명 기입]")
    fr = foot[0].getparent()
    C[2].remove(fr) if fr is not first else None
    if fr is not first:
        first.addnext(fr)
    fp = foot[0].findall(".//hp:p", NS)
    put(fp[0], " " + G("소속"))
    heads = C[3].findall(".//hp:header", NS) + [h for c in C[:4] for h in c.iter(HP + "header")]
    seen = []
    for h in heads:
        if any(h is q for q in seen):
            continue
        seen.append(h)
        ps = h.findall(".//hp:p", NS)
        lines = [q for q in ps if txt(q).strip()]
        if len(lines) >= 2:
            put(lines[0], "제주대학교 임베디드컴퓨팅 결과보고서, 2026. 12")
            put(lines[1], "Embedded Computing Final Report, Jeju National University, 2026. 12")
        elif lines:
            put(lines[0], G("성명"))
    eng = [c for c in C if txt(c).startswith("Development of Campus")]
    for c in C:
        t = txt(c)
        if t.startswith("Development of Campus"):
            put(c, meta["영문제목"])
        elif t.startswith("SeungDeok"):
            put(c, G("영문성명"))
        elif t.startswith("비대면 수업"):
            put(c, meta["요약"])
        elif t.startswith("Key words"):
            ts = list(c.iter(HP + "t"))
            ts[1].text = meta["키워드"]
            for q in ts[2:]:
                q.text = ""
    last = [f for f in C[-1].iter(HP + "ctrl") if f.find("hp:footNote", NS) is not None]   # 빈 각주 지움
    for f in last:
        f.getparent().remove(f)
    for e in P[3:]:
        x.root.remove(e)
    colw = int((59528 - 9354 * 2 - 2268) / 2)
    for cp in x.root.iter(HP + "colPr"):
        if cp.get("colCount") == "2":
            gap = int(cp.get("sameGap") or 0)
            colw = int((59528 - 9354 * 2 - gap) / 2) - 60
            break
    x.empty = s["cap"]
    w = Writer(x, colw, s, info)
    body = re.sub(r"(?m)^> .*$", "", text)
    first_h = re.search(r"(?m)^# (.+)$", body)
    put(P[1], re.sub(r"^\d+\.\s*", "", first_h[1]))             # 양식의 첫 제목은 번호가 저절로 붙음
    body = body.replace(first_h[0], "", 1)
    for e in w.render(body):
        x.root.append(e)
    return w


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("form", choices=["jisan", "paper"])
    ap.add_argument("--template", required=True)
    ap.add_argument("--text", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--info", default=str(REPO / "submit/제출정보.json"))
    ap.add_argument("--photos", default=str(REPO / "submit/사진"))
    ap.add_argument("--author", default="student1")
    ap.add_argument("--pages", default="8-11", help="지산학 양식에서 결과보고서가 있는 쪽")
    ap.add_argument("--final", action="store_true", help="낼 파일: 없는 사진 자리를 빼고, 남은 빨간 칸을 화면에 알려 줌")
    ap.add_argument("--rhwp")
    a = ap.parse_args()
    rhwp, out = find_rhwp(a.rhwp), Path(a.out).resolve()
    info = json.loads(Path(a.info).read_text(encoding="utf-8"))
    text = Path(a.text).read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        src = td / "src.hwp"
        shutil.copy(a.template, src)
        if a.form == "jisan":
            f, t = a.pages.split("-")
            run(rhwp, "extract-pages", src, td / "cut.hwp", "--from", f, "--to", t)
            src = td / "cut.hwp"
        run(rhwp, "export-hwpx", src, td / "form.hwpx")
        with zipfile.ZipFile(td / "form.hwpx") as z:
            z.extractall(td / "x")
        x = Hwpx(td / "x", Path(a.photos))
        if a.final:
            text = drop_missing_photos(x, text)
            for m in re.findall(r"\[\[.*?\]\]", text):
                print("  아직 빨간 칸:", m[:60])
        build_jisan(x, text, info) if a.form == "jisan" else build_paper(x, text, info, a.author)
        x.save(td / "out.hwpx")
        run(rhwp, "convert", td / "out.hwpx", td / "out.hwp")
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(td / "out.hwp", out)
        run(rhwp, "export-pdf", out, "-o", out.with_suffix(".pdf"))
    red = len(re.findall(r"\[\[.+?\]\]", text))
    print("만듦: %s (%d KB)" % (out.name, out.stat().st_size // 1024), "| 사진 없는 자리:", x.missing or "없음", "| 글 속 빨간 칸:", red)


if __name__ == "__main__":
    main()
