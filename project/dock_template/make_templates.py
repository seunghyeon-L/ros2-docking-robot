# -*- coding: utf-8 -*-
"""충전대·접점 1:1 도안 만들기 (12/12 결정 치수).

만드는 파일 (이 폴더):
  dock_floor_layout.svg         바닥 배치도 한 장 (470 x 190 mm, 1단위 = 1mm)
  dock_floor_layout_A4x2.pdf    같은 그림을 A4 가로 2장에 나눔 (겹침·맞춤 표시)
  dock_angle_guide_A4.pdf/.svg  날개 각도 안내 A4 가로 1장 + 150도 각도 자
  contact_parts_A4.pdf/.svg     뒤 접점판 동테이프 자리 + 로봇 앞 접점 블록 A4 세로 1장

실행:  python make_templates.py          (만들고 바로 검사)
       python make_templates.py --check  (검사만)
필요: PyMuPDF(fitz). 글꼴: Windows 맑은 고딕.

치수 (12/12 결정, 주말 진행판 1장): 뒤 접점판 안쪽 폭 0.08m, 날개 0.20m 두 장을
축에서 60도씩(두 날개 사이 120도), 판 높이 0.20m. 접점 블록 돌출 약 40mm, 폭·깊이 약 40mm는 12/12 아침 결정.
그 밖의 값(판 두께 5mm, 버팀, 동테이프 자리, A·B 위치, 바닥 조각)은
안내서(project/주말_하드웨어_안내.md 6장)의 제안값.
"""
import math
import os
import sys

import fitz  # PyMuPDF

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = r"C:\Windows\Fonts\malgun.ttf"
FONT_B = r"C:\Windows\Fonts\malgunbd.ttf"
PT = 72.0 / 25.4                       # 1mm = 2.8346pt
A4_W, A4_H = 210.0, 297.0
MARGIN = 8.0                           # 인쇄 안 되는 가장자리를 피하는 여백 [mm]
CALIB_W = 0.8                          # 100mm 막대 선 굵기 [mm] (검사 때 이 굵기로 찾음)

S60, C60, T60 = math.sin(math.radians(60)), math.cos(math.radians(60)), math.tan(math.radians(60))

# ---- 결정 치수 [mm] ----
PLATE_W = 80.0      # 뒤 접점판 안쪽 폭
ARM_L = 200.0       # 날개 안쪽 면 길이
BOARD_H = 200.0     # 판 높이
ARM_DEG = 60.0      # 축에서 날개까지 각도
T_EX = 5.0          # 판 두께 예시(폼보드). 실제 두께가 달라도 안쪽 면 선만 맞추면 됨

# ---- 제안 치수 [mm] (안내서 6장) ----
PAD_GAP = 3.0       # 판 1·판 2 사이 틈 (로봇 동테이프 5mm보다 좁게)
PAD_EDGE = 3.5      # 판 양 끝에서 띄움
PAD_LO, PAD_HI = 20.0, 100.0   # 충전대 동테이프 높이 범위(바닥에서)
BLOCK_W, BLOCK_H, BLOCK_D = 40.0, 30.0, 40.0   # 앞면 폭·높이, 범퍼 앞으로 나온 깊이
STRIP_C = 8.0       # 로봇 접점 A/B 중심이 블록 가운데에서 떨어진 거리
PROTRUDE = 40.0     # 돌출(범퍼 맨 앞에서). 12/12 아침 결정 약 4cm
FACE_T = 5.0        # 앞면 판 두께(폼보드 5mm로 봄). 앞면까지 40mm가 되게 층을 이만큼 뒤로
STACK_L = PROTRUDE - FACE_T   # 층 조각 길이 35mm
BASE_L = STACK_L + 20.0       # 바닥 조각 55mm: 앞 35mm는 블록 밑, 뒤 20mm는 아래층 판 위 (12/13 실물: 쉴드 앞 여유 2cm 남짓)
FOLD = 20.0         # 로봇 동테이프를 윗면으로 접는 길이 (안내서 6-6과 같게)


def rot(v, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return (v[0] * c - v[1] * s, v[0] * s + v[1] * c)


def add(a, b, k=1.0):
    return (a[0] + k * b[0], a[1] + k * b[1])


class Sheet:
    """mm 단위, y는 아래로 증가(종이 위쪽이 0). SVG와 PDF가 같은 명령 목록을 그림."""

    def __init__(self, w, h, name):
        self.w, self.h, self.name = w, h, name
        self.ops = []
        self.fonts = {False: fitz.Font(fontfile=FONT), True: fitz.Font(fontfile=FONT_B)}

    def poly(self, pts, w=0.3, color=(0, 0, 0), dash=None, close=False, fill=None, tag=None):
        self.ops.append(("poly", [tuple(p) for p in pts], dict(w=w, color=color, dash=dash, close=close, fill=fill, tag=tag)))

    def line(self, a, b, **kw):
        self.poly([a, b], **kw)

    def rect(self, x0, y0, x1, y1, **kw):
        self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True, **kw)

    def circle(self, c, r, n=48, **kw):
        self.poly([(c[0] + r * math.cos(2 * math.pi * i / n), c[1] + r * math.sin(2 * math.pi * i / n)) for i in range(n)], close=True, **kw)

    def text(self, p, s, size=3.0, anchor="start", bold=False, color=(0, 0, 0), angle=0.0):
        """angle: 종이에서 보이는 대로 반시계 방향 [도]."""
        width = self.fonts[bold].text_length(s, fontsize=size)  # mm 단위로 계산(크기를 mm로 줌)
        self.ops.append(("text", (tuple(p), s), dict(size=size, anchor=anchor, bold=bold, color=color, angle=angle, width=width)))

    def lines(self, p, rows, size=3.0, gap=1.45, **kw):
        for i, s in enumerate(rows):
            self.text((p[0], p[1] + i * size * gap), s, size=size, **kw)

    def arrow_dim(self, a, b, label, off_text=(0, -1.5), size=3.0, w=0.25):
        """양쪽 화살표 치수선."""
        self.line(a, b, w=w)
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        for p, d in ((a, u), (b, (-u[0], -u[1]))):
            l1 = add(p, rot(d, 20), 3.0)
            l2 = add(p, rot(d, -20), 3.0)
            self.poly([l1, p, l2], w=w)
        mid = ((a[0] + b[0]) / 2 + off_text[0], (a[1] + b[1]) / 2 + off_text[1])
        ang = -math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        self.text(mid, label, size=size, anchor="middle", angle=ang)

    def calib(self, x0, y, label_side="below"):
        """100mm 확인 막대 (10mm 눈금)."""
        self.line((x0, y), (x0 + 100.0, y), w=CALIB_W, tag="calib100")
        for i in range(11):
            h = 3.0 if i % 5 == 0 else 1.8
            self.line((x0 + 10 * i, y - h), (x0 + 10 * i, y + h), w=0.2)
        ty = y + 5.0 if label_side == "below" else y - 4.0
        self.text((x0 + 50, ty), "이 막대 = 100mm (자로 재서 100mm인지 확인)", size=2.8, anchor="middle")

    # ---------------- 출력 ----------------
    def to_svg(self, path):
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w:g}mm" height="{self.h:g}mm" '
               f'viewBox="0 0 {self.w:g} {self.h:g}">',
               f'<title>{self.name} (1:1, 1 unit = 1 mm)</title>',
               '<rect x="0" y="0" width="100%" height="100%" fill="white"/>']
        cid = 0
        for kind, geo, st in self.ops:
            if kind == "poly":
                col = "rgb({},{},{})".format(*[int(round(c * 255)) for c in st["color"]])
                fill = "none" if st["fill"] is None else "rgb({},{},{})".format(*[int(round(c * 255)) for c in st["fill"]])
                d = " ".join(f"{x:.3f},{y:.3f}" for x, y in geo)
                tagname = "polygon" if st["close"] else "polyline"
                dash = f' stroke-dasharray="{st["dash"][0]:g} {st["dash"][1]:g}"' if st["dash"] else ""
                idattr = ""
                if st["tag"]:
                    idattr = f' id="{st["tag"]}_{cid}" class="{st["tag"]}"'
                    cid += 1
                out.append(f'<{tagname} points="{d}" fill="{fill}" stroke="{col}" stroke-width="{st["w"]:g}"{dash}{idattr}/>')
            else:
                (x, y), s = geo
                anchor = {"start": "start", "middle": "middle", "end": "end"}[st["anchor"]]
                col = "rgb({},{},{})".format(*[int(round(c * 255)) for c in st["color"]])
                tr = f' transform="rotate({-st["angle"]:.3f} {x:.3f} {y:.3f})"' if st["angle"] else ""
                weight = ' font-weight="bold"' if st["bold"] else ""
                s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                out.append(f'<text x="{x:.3f}" y="{y:.3f}" font-size="{st["size"]:g}" font-family="Malgun Gothic, \'Noto Sans KR\', sans-serif"'
                           f' text-anchor="{anchor}" fill="{col}"{weight}{tr}>{s}</text>')
        out.append("</svg>")
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(out))

    def draw_on(self, page, ox, oy):
        """이 시트를 page의 (ox, oy)[mm] 위치에 그림."""
        sh = page.new_shape()

        def P(x, y):
            return fitz.Point((ox + x) * PT, (oy + y) * PT)

        for kind, geo, st in self.ops:
            if kind == "poly":
                pts = [P(*p) for p in geo]
                if st["close"]:
                    pts.append(pts[0])
                sh.draw_polyline(pts)
                dash = f"[{st['dash'][0] * PT:.3f} {st['dash'][1] * PT:.3f}] 0" if st["dash"] else None
                sh.finish(color=st["color"], fill=st["fill"], width=st["w"] * PT, dashes=dash,
                          closePath=st["close"], lineCap=0, lineJoin=1)
            else:
                (x, y), s = geo
                w = st["width"]
                dx = {"start": 0.0, "middle": -w / 2, "end": -w}[st["anchor"]]
                a = math.radians(st["angle"])
                # 기준점에서 글자 방향으로 dx만큼 (종이 좌표는 y가 아래)
                bx, by = x + dx * math.cos(a), y - dx * math.sin(a)
                pt = P(bx, by)
                fname, ffile = ("mgb", FONT_B) if st["bold"] else ("mg", FONT)
                morph = (pt, fitz.Matrix(st["angle"])) if st["angle"] else None   # PyMuPDF: +각도 = 종이에서 반시계
                sh.insert_text(pt, s, fontsize=st["size"] * PT, fontname=fname, fontfile=ffile,
                               color=st["color"], morph=morph)
        sh.commit()


def world_pdf(sheet):
    """시트 하나를 같은 크기 PDF 페이지로 (타일링 원본)."""
    src = fitz.open()
    pg = src.new_page(width=sheet.w * PT, height=sheet.h * PT)
    sheet.draw_on(pg, 0, 0)
    return src


def save_pdf(doc, path):
    doc.subset_fonts()
    doc.save(path, garbage=4, deflate=True)


# =====================================================================
# (a) 바닥 배치도
# =====================================================================
GRAY = (0.86, 0.86, 0.86)
MID = (0.45, 0.45, 0.45)
COPPER = (0.96, 0.80, 0.62)


def protractor(sh, corner, side, r=60.0, max_deg=90, label_r=None):
    """corner에서 '축과 나란한 아래 방향'을 0도로, 바깥쪽(side=+1 오른쪽, -1 왼쪽)으로 1도 눈금."""
    def d(phi):
        return (side * math.sin(math.radians(phi)), math.cos(math.radians(phi)))
    sh.poly([add(corner, d(p / 2.0), r) for p in range(0, 2 * max_deg + 1)], w=0.2)
    for phi in range(0, max_deg + 1):
        L = 5.0 if phi % 10 == 0 else (3.2 if phi % 5 == 0 else 1.8)
        sh.line(add(corner, d(phi), r - L), add(corner, d(phi), r), w=0.35 if phi == 60 else 0.15)
    lr = label_r or (r + 4.5)
    for phi in (0, 30, 60, 90):
        p = add(corner, d(phi), lr)
        sh.text((p[0], p[1] + 1.2), f"{phi}°", size=3.4 if phi == 60 else 2.6, anchor="middle", bold=(phi == 60))
    for phi in (10, 20, 40, 50, 70, 80):
        p = add(corner, d(phi), lr - 0.5)
        sh.text((p[0], p[1] + 0.9), f"{phi}", size=1.9, anchor="middle", color=MID)
    sh.line(corner, add(corner, d(0), r + 2), w=0.2, dash=(1.5, 1.0))   # 0도 기준선(축과 나란함)


def dock_outline(sh, cx, y0, arm_len, t=T_EX, braces=True, brace_len=60.0):
    CL, CR = (cx - PLATE_W / 2, y0), (cx + PLATE_W / 2, y0)
    dR, dL = (S60, C60), (-S60, C60)
    nR, nL = (C60, -S60), (-C60, -S60)        # 바깥쪽 법선 (V 안쪽의 반대)
    # 판 두께(예시) 띠
    sh.rect(CL[0], y0 - t, CR[0], y0, w=0.2, dash=(1.2, 0.8), fill=GRAY, color=MID)
    for C, dv, nv in ((CR, dR, nR), (CL, dL, nL)):
        E = add(C, dv, arm_len)
        sh.poly([C, E, add(E, nv, t), add(C, nv, t)], close=True, w=0.2, dash=(1.2, 0.8), fill=GRAY, color=MID)
    # 안쪽 면 (기준선)
    sh.line(CL, CR, w=0.7, tag="inner_plate")
    ER, EL = add(CR, dR, arm_len), add(CL, dL, arm_len)
    sh.line(CR, ER, w=0.7, tag="inner_armR")
    sh.line(CL, EL, w=0.7, tag="inner_armL")
    if braces:
        bw = t
        sh.rect(cx - bw / 2, y0 - t - brace_len, cx + bw / 2, y0 - t, w=0.2, dash=(0.8, 0.8), color=MID)
        sh.text((cx - 4, y0 - t - brace_len + 6), "버팀 삼각형 자리", size=2.4, color=MID, anchor="end")
        for C, dv, nv in ((CR, dR, nR), (CL, dL, nL)):
            B0 = add(add(C, dv, arm_len / 2), nv, t)
            q = [add(B0, dv, -bw / 2), add(B0, dv, bw / 2)]
            sh.poly([q[0], q[1], add(q[1], nv, brace_len), add(q[0], nv, brace_len)], close=True, w=0.2, dash=(0.8, 0.8), color=MID)
    return CL, CR, EL, ER


def make_floor():
    W, H = 470.0, 190.0
    sh = Sheet(W, H, "충전대 바닥 배치도")
    cx, y0 = W / 2, 70.0
    CL, CR, EL, ER = dock_outline(sh, cx, y0, ARM_L)
    # 각도 눈금
    protractor(sh, CR, +1)
    protractor(sh, CL, -1)
    # 축
    sh.line((cx, y0), (cx, H - 1), w=0.25, dash=(4, 2))
    for k in range(1, 12):
        y = y0 + 10 * k
        if y > H - 2:
            break
        L = 4.0 if k % 5 == 0 else 2.0
        sh.line((cx - L, y), (cx + L, y), w=0.2)
        if k % 5 == 0:
            sh.text((cx + 5, y + 1.0), f"판에서 {10 * k}mm", size=2.6)
    sh.text((cx - 3, H - 3), "충전대 축(가운데 선)", size=2.6, color=MID, anchor="end")
    # 치수
    sh.arrow_dim((CL[0], y0 + 7), (CR[0], y0 + 7), "80 mm", off_text=(-16, -1.2), size=3.0)
    sh.arrow_dim((EL[0], y0 + ARM_L * C60 + 7), (ER[0], y0 + ARM_L * C60 + 7), "입구 폭 426 mm (두 날개 끝 안쪽 면 사이)", off_text=(-90, -1.5), size=3.0)
    for C, side in ((CR, 1), (CL, -1)):
        dv, nv = (side * S60, C60), (side * C60, -S60)      # 날개 방향, 바깥쪽 법선
        p = add(add(C, dv, 0.75 * ARM_L), nv, T_EX + 2.0)   # 판 바깥쪽(버팀 자리와 안 겹치게 3/4 지점)
        sh.text(p, "날개 200 mm (안쪽 면 길이)", size=3.0, anchor="middle", angle=(-30.0 if side > 0 else 30.0))
    sh.text((cx - 6, y0 - T_EX - 2.0), "뒤 접점판 (안쪽 면 80mm)", size=2.6, anchor="end")
    # 각도 설명
    for C, side in ((CR, 1), (CL, -1)):
        p = add(C, (side * 1.0, 0), 66.0)
        sh.lines((p[0] + (2 if side > 0 else -2), y0 - 14), ["날개는 축에서 60°", "(판과 날개 사이 150°)"], size=2.6,
                 anchor="start" if side > 0 else "end")
    # 참고: 붙었을 때 로봇 앞 모습 (범퍼 150mm, 접점 블록 PROTRUDE 돌출)
    g = (0.55, 0.55, 0.55)
    bx = BLOCK_W / 2
    sh.poly([(cx - 75, y0 + 75), (cx - 75, y0 + PROTRUDE), (cx - bx, y0 + PROTRUDE), (cx - bx, y0),
             (cx + bx, y0), (cx + bx, y0 + PROTRUDE), (cx + 75, y0 + PROTRUDE), (cx + 75, y0 + 75)],
            w=0.25, dash=(0.6, 0.9), color=g)
    sh.lines((cx - 70, y0 + 80), ["참고(점선): 붙었을 때 로봇 앞 모습", "범퍼 폭 150mm, 접점 블록 40mm 돌출(12/12 결정)",
                                  "범퍼 모서리와 날개 사이에 틈이 남아야 함"], size=2.4, color=g)
    # 두께 설명
    sh.lines((8, 52), ["회색 띠 = 판 두께 예시 5mm.", "두께가 달라도 굵은 선(안쪽 면)에", "판의 아래 모서리를 맞춤."], size=2.6, color=MID)
    # 페이지 머리글 (1쪽: 왼쪽 위, 2쪽: 오른쪽 위)
    for x0, k in ((8.0, 1), (W - 108.0, 2)):
        sh.text((x0, 9), f"충전대 바닥 배치도 {k}/2 (위에서 본 모습, 실제 크기)", size=3.6, bold=True)
        sh.lines((x0, 15.5), ["인쇄: 실제 크기(100%), '페이지에 맞춤' 끄기", "굵은 선 = 판의 안쪽 면(로봇 쪽 면)"], size=2.7)
        sh.calib(x0, 31.0)
    # 이어 붙이기 표시: 2쪽을 x=JOIN에서 잘라 1쪽의 같은 선에 맞춤
    JOIN = 262.0
    sh.line((JOIN, 2), (JOIN, H - 2), w=0.25, dash=(2.5, 1.5), tag="join")
    sh.text((JOIN + 1.5, 4), "2쪽은 이 점선에서 잘라 1쪽의 같은 점선에 맞춤", size=2.5, angle=-90)
    for y in (12.0, 100.0, 186.0):
        sh.line((JOIN - 12, y), (JOIN + 12, y), w=0.35)
        sh.poly([(JOIN - 12, y - 2), (JOIN - 9, y), (JOIN - 12, y + 2)], w=0.25)
        sh.poly([(JOIN + 12, y - 2), (JOIN + 9, y), (JOIN + 12, y + 2)], w=0.25)
    return sh, JOIN


def tile_landscape(sheet, join):
    """A4 가로 2장. 1쪽 = 왼쪽, 2쪽 = 오른쪽. 쓸 수 있는 영역 281 x 194mm."""
    src = world_pdf(sheet)
    uw, uh = A4_H - 2 * MARGIN, A4_W - 2 * MARGIN
    assert sheet.h <= uh, "높이가 A4 가로 한 줄에 안 들어감"
    x_ranges = [(0.0, uw), (sheet.w - uw, sheet.w)]
    assert x_ranges[0][1] > join + 15 and x_ranges[1][0] < join - 15, "이음선 주변 겹침 부족"
    assert x_ranges[1][0] <= x_ranges[0][1], "두 장이 겹치지 않음"
    out = fitz.open()
    yoff = (uh - sheet.h) / 2
    for x0, x1 in x_ranges:
        pg = out.new_page(width=A4_H * PT, height=A4_W * PT)
        clip = fitz.Rect(x0 * PT, 0, x1 * PT, sheet.h * PT)
        target = fitz.Rect(MARGIN * PT, (MARGIN + yoff) * PT, (MARGIN + (x1 - x0)) * PT, (MARGIN + yoff + sheet.h) * PT)
        pg.show_pdf_page(target, src, 0, clip=clip)
    return out, x_ranges


# =====================================================================
# (b) 각도 안내 A4 가로 1장
# =====================================================================
def make_angle():
    W, H = A4_H - 2 * MARGIN, A4_W - 2 * MARGIN       # 281 x 194
    sh = Sheet(W, H, "날개 각도 안내")
    cx, y0 = W / 2, 46.0
    arm = 110.0
    CL, CR, EL, ER = dock_outline(sh, cx, y0, arm, braces=False)
    protractor(sh, CR, +1, r=72.0)
    protractor(sh, CL, -1, r=72.0)
    sh.line((cx, y0), (cx, 128), w=0.25, dash=(4, 2))
    sh.text((cx + 2, 126), "축", size=2.8, color=MID)
    sh.arrow_dim((CL[0], y0 + 8), (CR[0], y0 + 8), "80 mm", off_text=(-15, -1.2))
    sh.text((cx, y0 - T_EX - 2.5), "뒤 접점판 안쪽 면", size=2.8, anchor="middle")
    for C, side in ((CR, 1), (CL, -1)):
        dv, nv = (side * S60, C60), (side * C60, -S60)
        p = add(add(C, dv, 100.0), nv, T_EX + 2.0)           # 각도 눈금 글자와 안 겹치게 끝 쪽 바깥
        sh.text(p, "날개 안쪽 면", size=2.8, anchor="middle", angle=(-30.0 if side > 0 else 30.0))
    sh.text((cx, 136), "날개는 처음 110mm만 그림 (전체 200mm는 바닥 배치도)", size=2.6, anchor="middle", color=MID)
    sh.text((8, 8), "날개 각도 안내 (실제 크기, A4 가로 1장)", size=4.0, bold=True)
    sh.lines((8, 15), ["인쇄: 실제 크기(100%), '페이지에 맞춤' 끄기.",
                       "뒤 접점판과 두 날개의 아래 모서리를 굵은 선에 맞추면",
                       "날개가 축에서 60°(두 날개 사이 120°, 판과 날개 사이 150°)가 됨."], size=2.8)
    sh.lines((W - 8, 15), ["각도 눈금: 0° = 축과 나란한 점선,", "바깥쪽으로 1° 간격. 60° 눈금이 날개 선."], size=2.8, anchor="end")
    # 150도 각도 자 (오려서 씀)
    tip = (72.0, 186.0)
    R = 52.0
    arc = [add(tip, (math.cos(math.radians(a)), -math.sin(math.radians(a))), R) for a in range(0, 151)]
    sh.poly([tip] + arc, close=True, w=0.5, dash=(2.0, 1.0), tag="gauge150")
    sh.lines((tip[0] - 20, tip[1] - 26), ["150° 각도 자", "(점선대로 오림)"], size=2.8, bold=True)
    sh.lines((tip[0] + 3, tip[1] - 3), ["← 뾰족한 곳 (150°)"], size=2.4)
    sh.lines((136, 150), ["150° 각도 자 쓰는 법:",
                          "1) 판을 세운 뒤, 뾰족한 곳을 뒤 판과 날개가 만나는 안쪽 모서리에 넣음",
                          "2) 곧은 두 변이 뒤 판 안쪽 면과 날개 안쪽 면에 동시에 딱 붙으면 150°",
                          "3) 한쪽 변만 붙고 틈이 생기면 날개를 조금 돌려 맞춤 (양쪽 모서리 다)",
                          "판이 똑바로 섰는지는 A4 종이 모서리(직각)를 바닥과 판 사이에 대 봄"], size=2.6)
    sh.calib(W - 110.0, 186.0, label_side="above")
    return sh


# =====================================================================
# (c) 접점 도안 A4 세로 1장
# =====================================================================
def make_contacts():
    W, H = A4_W - 2 * MARGIN, A4_H - 2 * MARGIN       # 194 x 281
    sh = Sheet(W, H, "접점 도안")
    BLUE = (0.1, 0.3, 0.6)
    CU = (0.8, 0.45, 0.1)
    sh.text((4, 7), "접점 도안 (실제 크기, A4 세로 1장)", size=4.0, bold=True)
    sh.lines((4, 13), ["인쇄: 실제 크기(100%), '페이지에 맞춤' 끄기"], size=2.8)
    sh.calib(90.0, 14.0)
    sh.lines((4, 28), ["충전대 동테이프(주황): 판 1·판 2 각각 폭 35mm, 높이 20~100mm.",
                       "5mm × 80mm 조각 7개를 세로로 나란히(점선 = 조각 경계).",
                       "가운데 틈 3mm (로봇 쪽 동테이프 5mm보다 좁게).",
                       "먼저 접착면이 전기가 통하는지 시험(안내서 6-5). 안 통해도",
                       "아래 끝 버스 전선이 조각을 모두 이어 줌 → 조각마다 0 근처 확인.",
                       "동테이프 쓰는 양: 충전대 80mm × 14, 로봇 50mm × 2 (약 1.2m)"], size=2.3)
    # ---- 왼쪽: 뒤 접점판을 앞(로봇 쪽)에서 본 모습 ----
    x0, yf = 20.0, 272.0           # 판 왼쪽 끝, 바닥 높이
    top = yf - BOARD_H
    sh.text((x0, top - 5), "뒤 접점판 앞모습 (로봇 쪽에서 봄), 폭 80 × 높이 200mm", size=2.8, bold=True)
    sh.rect(x0, top, x0 + PLATE_W, yf, w=0.6, tag="plate_front")
    sh.line((x0 - 14, yf), (x0 + PLATE_W + 4, yf), w=0.5)
    sh.text((x0 + PLATE_W + 1, yf + 4), "바닥", size=2.4)
    for h in range(0, int(BOARD_H) + 1, 10):
        L = 3.5 if h % 50 == 0 else 1.8
        sh.line((x0 - L, yf - h), (x0, yf - h), w=0.2)
        if h % 50 == 0:
            sh.text((x0 - 4.5, yf - h + 1.0), f"{h}", size=2.4, anchor="end")
    sh.text((x0 - 14, yf - BOARD_H - 1.5 + 12), "높이", size=2.2)
    sh.text((x0 - 14, yf - BOARD_H + 2.0 + 12), "mm", size=2.2)
    # 라이다 높이 띠
    sh.rect(x0, yf - 150, x0 + PLATE_W, yf - 120, w=0.2, dash=(1, 1), color=MID)
    sh.lines((x0 + 3, yf - 143), ["라이다 높이 근처(약 120~150mm)", "여기엔 동테이프를 붙이지 않음", "(실제 라이다 높이를 재서 확인)"], size=2.3, color=MID)
    # 동테이프 자리
    p1 = (x0 + PAD_EDGE, x0 + PLATE_W / 2 - PAD_GAP / 2)
    p2 = (x0 + PLATE_W / 2 + PAD_GAP / 2, x0 + PLATE_W - PAD_EDGE)
    for (a, b), nm in ((p1, "판 1"), (p2, "판 2")):
        sh.rect(a, yf - PAD_HI, b, yf - PAD_LO, w=0.35, fill=COPPER, tag="pad")
        n = int(round((b - a) / 5.0))
        for k in range(1, n):
            sh.line((a + 5 * k, yf - PAD_HI), (a + 5 * k, yf - PAD_LO), w=0.12, dash=(1, 1), color=MID)
        sh.text(((a + b) / 2, yf - PAD_HI - 1.5), nm, size=2.8, anchor="middle", bold=True)
        sh.line((a + 0.5, yf - 26), (b - 0.5, yf - 26), w=0.45, color=(0.2, 0.2, 0.2))   # 버스 전선
        sh.circle(((a + b) / 2, yf - 13), 1.0, w=0.3)                                      # 구멍
    sh.line(((p1[0] + p1[1]) / 2, yf - 13 + 2.2), ((p2[0] + p2[1]) / 2, yf - 13 + 2.2), w=0.2, dash=(0.8, 0.8))
    # 로봇 접점 예상 높이 띠
    sh.rect(x0 - 1, yf - 77, x0 + PLATE_W + 1, yf - 47, w=0.3, dash=(2, 1), color=BLUE)
    tx = 109.0
    sh.line((x0 + PLATE_W + 1, yf - 62), (tx - 1, yf - 62), w=0.2, color=BLUE)
    sh.lines((tx, yf - 63), ["← 로봇 접점 예상 높이 47~77mm",
                             "(3D 조립도 추정, 미확인 → 실측해서",
                             "이 띠 안에 들어오는지 확인)"], size=2.3, color=BLUE)
    sh.line((x0 + PLATE_W - 3, yf - 26), (tx - 1, yf - 26), w=0.2)
    sh.lines((tx, yf - 27), ["← 아래 끝 버스: 맨 전선을 가로로 대고",
                             "투명 테이프로 꾹 누름(높이 약 22~30mm)"], size=2.3)
    sh.line((x0 + PLATE_W - 3, yf - 13), (tx - 1, yf - 13), w=0.2)
    sh.lines((tx, yf - 14), ["← 구멍(지름 약 2mm, 높이 13mm): 전선을",
                             "뒤로 빼서 판 1과 판 2를 이음(점선)"], size=2.3)
    # ---- 오른쪽 위: 로봇 앞 접점 블록 ----
    rx = 108.0
    sh.text((rx, 28), "로봇 앞 접점 블록 (범퍼 앞으로 약 40mm)", size=3.0, bold=True)
    # (2) 앞면 판
    fx, fy = rx, 36.0
    sh.rect(fx, fy, fx + BLOCK_W, fy + BLOCK_H, w=0.5, tag="block_face")
    for c, nm in ((-STRIP_C, "A"), (STRIP_C, "B")):
        a = fx + BLOCK_W / 2 + c - 2.5
        sh.rect(a, fy, a + 5.0, fy + BLOCK_H, w=0.3, fill=COPPER, tag="strip")
        sh.text((a + 2.5, fy + BLOCK_H + 3.6), nm, size=3.0, anchor="middle", bold=True)
    sh.lines((fx + BLOCK_W + 4, fy + 4), ["(2) 앞면 판 40×30mm", "(로봇 앞에서 본 모습)", "주황 = 동테이프 5mm,",
                                          "A·B는 나란히, 사이 11mm", "(서로 닿지 않게)"], size=2.2)
    # (1) 바닥 조각 (앞이 위)
    bx_, by_ = rx, 80.0
    sh.rect(bx_, by_, bx_ + BLOCK_W, by_ + BASE_L, w=0.5, tag="block_base")
    sh.text((bx_ + BLOCK_W / 2, by_ - 1.2), "앞 (여기에 앞면 판)", size=2.3, anchor="middle")
    sh.line((bx_, by_ + STACK_L), (bx_ + BLOCK_W, by_ + STACK_L), w=0.25, dash=(1.2, 0.8))
    sh.text((bx_ + BLOCK_W / 2, by_ + STACK_L / 2 + 1), f"층 조각 40×{STACK_L:.0f}", size=2.2, anchor="middle", color=MID)
    sh.text((bx_ + BLOCK_W / 2, by_ + STACK_L / 2 + 4.5), "5장을 여기 쌓음", size=2.2, anchor="middle", color=MID)
    sh.text((bx_ + BLOCK_W / 2, by_ + STACK_L + 9), "아래층 판 위에", size=2.2, anchor="middle", color=MID)
    sh.text((bx_ + BLOCK_W / 2, by_ + STACK_L + 12.5), "양면테이프", size=2.2, anchor="middle", color=MID)
    sh.lines((bx_ + BLOCK_W + 4, by_ + 4), [f"(1) 바닥 조각 40×{BASE_L:.0f}mm",
                                            "점선 = 범퍼 맨 앞에 맞추는 선",
                                            f"(점선~조각 앞 끝 {STACK_L:.0f}mm + 앞면 판",
                                            f"{FACE_T:.0f}mm = 범퍼 앞으로 {PROTRUDE:.0f}mm)",
                                            "",
                                            f"층 조각 40×{STACK_L:.0f}mm는 도안 없이 자로.",
                                            "폼보드 5mm면 5장 + 바닥 조각",
                                            "= 두께 약 30mm. 앞면 판 두께가",
                                            f"다르면 층 길이 = {PROTRUDE:.0f} - 두께"], size=2.2)
    # (3) 옆에서 본 모습 (1:1), 앞이 오른쪽
    sx_front, sy_top = 188.0, 160.0
    nose = sx_front - PROTRUDE
    sx_stack = sx_front - FACE_T
    sh.text((rx, 155), "(3) 옆에서 본 모습 (1:1, 오른쪽이 앞)", size=2.5, bold=True)
    sh.rect(nose, sy_top, sx_stack, sy_top + BLOCK_H - 5, w=0.5)                              # 층 조각 묶음
    sh.rect(nose - (BASE_L - STACK_L), sy_top + BLOCK_H - 5, sx_stack, sy_top + BLOCK_H, w=0.4)   # 바닥 조각
    sh.rect(sx_stack, sy_top, sx_front, sy_top + BLOCK_H, w=0.5, fill=(0.93, 0.93, 0.93))   # 앞면 판
    sh.rect(rx, sy_top + BLOCK_H, nose, sy_top + BLOCK_H + 3, w=0.3, fill=GRAY)              # 아래층 판
    sh.text((rx + 1, sy_top + BLOCK_H + 6.5), "아래층 판 (앞 끝 = 범퍼 맨 앞)", size=2.1)
    sh.line((sx_front, sy_top), (sx_front, sy_top + BLOCK_H), w=1.2, color=CU)
    sh.line((sx_front - FOLD, sy_top), (sx_front, sy_top), w=1.2, color=CU, tag="fold")
    sh.line((sx_front - FOLD, sy_top - 0.8), (rx + 8, sy_top - 0.8), w=0.3)
    sh.text((rx + 1, sy_top - 0.2), "전선", size=2.1)
    sh.text((sx_front - FOLD / 2, sy_top - 2.2), f"접음 {FOLD:.0f}", size=2.0, anchor="middle", color=CU)
    sh.arrow_dim((nose, sy_top + BLOCK_H + 9), (sx_front, sy_top + BLOCK_H + 9), "40 (범퍼 앞 → 앞면)", off_text=(0, -1.0), size=2.2)
    return sh


# =====================================================================
# 검사
# =====================================================================
def check_pdf(path, expect_pages, page_size_mm):
    doc = fitz.open(path)
    res = []
    assert len(doc) == expect_pages, f"{path}: 쪽 수 {len(doc)} != {expect_pages}"
    for i, pg in enumerate(doc):
        w_mm, h_mm = pg.rect.width / PT, pg.rect.height / PT
        assert abs(w_mm - page_size_mm[0]) < 0.05 and abs(h_mm - page_size_mm[1]) < 0.05, f"쪽 크기 {w_mm:.2f}x{h_mm:.2f}"
        # 1) 벡터: 굵기 CALIB_W인 가로선 = 100mm 막대
        bars = []
        for d in pg.get_drawings():
            if d.get("width") and abs(d["width"] / PT - CALIB_W) < 0.02:
                r = d["rect"]
                # 타일 쪽에는 잘려 안 보이는 다른 쪽 막대도 목록에 나오므로, 쪽 안에 있는 것만
                if r.height < 3 and r.width > 50 and pg.rect.contains(r):
                    bars.append(r)
        assert len(bars) == 1, f"{path} p{i + 1}: 쪽 안의 100mm 막대가 {len(bars)}개"
        r = bars[0]
        vec_mm = r.width / PT          # 선 끝 모양이 butt라 굵기가 길이에 더해지지 않음
        # 2) 래스터: 254dpi(1mm = 10px)로 그려, 막대 양 끝 눈금(굵기 0.2mm)의 중심 사이 거리
        z = 254.0 / 72.0
        clip = fitz.Rect(r.x0 - 20, r.y0 - 4 * PT, r.x1 + 20, r.y1 + 4 * PT)
        pix = pg.get_pixmap(matrix=fitz.Matrix(z, z), clip=clip, colorspace=fitz.csGRAY)
        row = int(round((r.y0 + r.y1) / 2 - clip.y0 - 2.0 * PT) * z)   # 막대 중심 2mm 위: 눈금만 지나는 줄
        dark = {x for x in range(pix.width) if pix.samples[row * pix.stride + x] < 128}
        runs, start = [], None
        for x in range(pix.width + 1):
            on = x in dark if x < pix.width else False
            if on and start is None:
                start = x
            if not on and start is not None:
                runs.append((start + x - 1) / 2.0)
                start = None
        ras_mm = (runs[-1] - runs[0]) / 10.0 if len(runs) >= 2 else float("nan")
        res.append((i + 1, vec_mm, ras_mm))
    return res


def check_svg(path):
    import re
    s = open(path, encoding="utf-8").read()
    m = re.search(r'width="([\d.]+)mm" height="([\d.]+)mm" viewBox="0 0 ([\d.]+) ([\d.]+)"', s)
    assert m and abs(float(m.group(1)) - float(m.group(3))) < 1e-6 and abs(float(m.group(2)) - float(m.group(4))) < 1e-6, "SVG 단위가 1mm가 아님"
    out = {}
    for tag in ("calib100", "inner_plate", "inner_armR", "inner_armL"):
        for mm in re.finditer(rf'points="([^"]+)"[^>]*class="{tag}"', s):
            pts = [tuple(map(float, p.split(","))) for p in mm.group(1).split()]
            (x0, y0), (x1, y1) = pts[0], pts[-1]
            out.setdefault(tag, []).append((math.hypot(x1 - x0, y1 - y0), math.degrees(math.atan2(x1 - x0, y1 - y0))))
    return out


def run_checks():
    ok = True
    print("== PDF 축척 검사 (100mm 막대: 벡터 길이 / 254dpi 래스터 길이) ==")
    for name, n, size in (("dock_floor_layout_A4x2.pdf", 2, (A4_H, A4_W)),
                          ("dock_angle_guide_A4.pdf", 1, (A4_H, A4_W)),
                          ("contact_parts_A4.pdf", 1, (A4_W, A4_H))):
        for pno, vec, ras in check_pdf(os.path.join(HERE, name), n, size):
            good = abs(vec - 100.0) <= 0.05 and abs(ras - 100.0) <= 0.2
            ok &= good
            print(f"  {name} p{pno}: 벡터 {vec:.3f} mm, 래스터 {ras:.1f} mm -> {'OK' if good else '틀림'}")
    print("== SVG 치수 검사 ==")
    for name in ("dock_floor_layout.svg", "dock_angle_guide_A4.svg", "contact_parts_A4.svg"):
        o = check_svg(os.path.join(HERE, name))
        for tag, vals in o.items():
            for L, ang in vals:
                print(f"  {name} {tag}: 길이 {L:.2f} mm, 세로축에서 각도 {ang:.2f}°")
        # SVG 좌표는 소수 셋째 자리까지 씀 → 0.01mm, 0.01도 안이면 통과
        for L, _ in o.get("calib100", []):
            ok &= abs(L - 100.0) < 0.01
        if name == "dock_floor_layout.svg":
            ok &= abs(o["inner_plate"][0][0] - PLATE_W) < 0.01
            for t in ("inner_armR", "inner_armL"):
                L, ang = o[t][0]
                ok &= abs(L - ARM_L) < 0.01 and abs(abs(ang) - ARM_DEG) < 0.01
    mouth = PLATE_W + 2 * ARM_L * S60
    print(f"  입구 폭(계산) {mouth:.1f} mm, 깊이 {ARM_L * C60:.1f} mm, 두 날개 연장선이 만나는 점: 판 안쪽 면 {PLATE_W / 2 / T60:.1f} mm 뒤")
    print("결과:", "모두 통과" if ok else "틀린 것 있음")
    return ok


def build():
    sh, join = make_floor()
    sh.to_svg(os.path.join(HERE, "dock_floor_layout.svg"))
    doc, xr = tile_landscape(sh, join)
    save_pdf(doc, os.path.join(HERE, "dock_floor_layout_A4x2.pdf"))
    print(f"바닥 배치도: 시트 {sh.w:.0f}x{sh.h:.0f}mm → A4 가로 2장, 1쪽 x {xr[0][0]:.0f}~{xr[0][1]:.0f}, 2쪽 x {xr[1][0]:.0f}~{xr[1][1]:.0f} (겹침 {xr[0][1] - xr[1][0]:.0f}mm, 이음선 x={join:.0f})")
    for maker, base, landscape in ((make_angle, "dock_angle_guide_A4", True), (make_contacts, "contact_parts_A4", False)):
        s = maker()
        s.to_svg(os.path.join(HERE, base + ".svg"))
        out = fitz.open()
        pw, ph = (A4_H, A4_W) if landscape else (A4_W, A4_H)
        pg = out.new_page(width=pw * PT, height=ph * PT)
        src = world_pdf(s)
        pg.show_pdf_page(fitz.Rect(MARGIN * PT, MARGIN * PT, (MARGIN + s.w) * PT, (MARGIN + s.h) * PT), src, 0)
        save_pdf(out, os.path.join(HERE, base + ".pdf"))
        print(f"{base}: {s.w:.0f}x{s.h:.0f}mm → A4 {'가로' if landscape else '세로'} 1장")


if __name__ == "__main__":
    if "--check" not in sys.argv:
        build()
    sys.exit(0 if run_checks() else 1)
