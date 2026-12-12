"""project/robot_3d/index.html(3D 조립도)을 헤드리스 Chromium으로 열어 발표용 화면을 찍는다.

실행 (project/presentation 폴더에서, 처음 한 번 `python -m playwright install chromium`):
    .venv/Scripts/python capture_robot3d.py

- 원본 index.html은 고치지 않는다. 화면 캡처 때만 CSS를 덧씌워 오른쪽 설명 패널과 버튼 줄을 숨긴다.
- 페이지는 three.js r128을 cdn.jsdelivr.net에서 불러온다. 인터넷이 안 되면 --offline으로
  같은 파일을 _tmp/vendor/에 내려받아 그 요청만 로컬 파일로 돌려준다.
- 찍은 뒤 흰 배경을 잘라 낸다(autocrop).
- 결과: figs/robot_3d_assembled.png, robot_3d_exploded.png, robot_3d_wiring.png, robot_3d_side.png
- 12/12: 조립도의 좌우를 바로잡고(왼쪽 모터가 로봇 왼쪽) 접점 블록을 4cm 돌출로 바꾼 뒤 다시 찍음.
- 로봇이 크게 나오도록 충전대 모형(보이기 > 충전대)은 켜지 않고, 바닥의 방향 이름표(앞·로봇 왼쪽·오른쪽)는 숨긴다.
"""
import sys
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
PAGE = (HERE.parent / "robot_3d" / "index.html").resolve()
OUT = HERE / "figs"
VENDOR = HERE / "_tmp" / "vendor"
CDN = "https://cdn.jsdelivr.net/npm/three@0.128.0/"
LIBS = ["build/three.min.js", "examples/js/controls/OrbitControls.js", "examples/js/renderers/CSS2DRenderer.js"]

CLEAN_CSS = """
header.band, #wiring, .panel, .tools, .hint, .msg, .lbl.dir { display: none !important; }
.stage { display: block !important; padding: 0 !important; }
.view { height: 960px !important; min-height: 960px !important; border: 0 !important; border-radius: 0 !important; }
body { background: #ffffff !important; }
"""


def fetch_vendor():
    for rel in LIBS:
        dst = VENDOR / rel
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            urllib.request.urlretrieve(CDN + rel, dst)


def autocrop(path, pad=90, thr=205):
    """흰 배경(옅은 격자 포함)을 잘라 로봇이 가운데 크게 오게 한다."""
    im = Image.open(path).convert("RGB")
    a = np.asarray(im).astype(int)
    mask = (a.min(axis=2) < thr)
    ys, xs = np.nonzero(mask)
    x0, x1 = max(xs.min() - pad, 0), min(xs.max() + pad, im.width)
    y0, y1 = max(ys.min() - pad, 0), min(ys.max() + pad, im.height)
    im.crop((x0, y0, x1, y1)).save(path)


def main(offline=False):
    OUT.mkdir(exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        ctx = browser.new_context(viewport={"width": 1500, "height": 960}, device_scale_factor=3,
                                  reduced_motion="reduce", color_scheme="light", locale="ko-KR")
        page = ctx.new_page()
        if offline:
            fetch_vendor()
            page.route(CDN + "**", lambda route: route.fulfill(
                path=str(VENDOR / route.request.url[len(CDN):]), content_type="application/javascript"))
        page.goto(PAGE.as_uri())
        page.wait_for_function("typeof THREE !== 'undefined' && !!document.querySelector('#c3d canvas')",
                               timeout=30000)
        page.add_style_tag(content=CLEAN_CSS)
        page.evaluate("window.dispatchEvent(new Event('resize'))")
        page.wait_for_timeout(800)

        def click(js):
            page.evaluate(js)
            page.wait_for_timeout(900)

        def zoom(ticks):
            box = page.locator("#c3d canvas").bounding_box()
            page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
            for _ in range(abs(ticks)):
                page.mouse.wheel(0, -120 if ticks > 0 else 120)
                page.wait_for_timeout(120)

        def shot(name, pad=90, thr=205):
            page.wait_for_timeout(1200)
            path = OUT / f"{name}.png"
            page.locator("#view").screenshot(path=str(path))
            autocrop(path, pad, thr)
            print(path)

        click("document.querySelector('[data-v=scan]').click()")          # 라이다 스캔면 끔
        click("document.querySelector('#bAsm').click(); document.querySelector('[data-cam=iso]').click()")
        zoom(2)
        shot("robot_3d_assembled", pad=230)
        click("document.querySelector('[data-cam=iso]').click(); document.querySelector('#bExp').click()")
        page.wait_for_timeout(600)
        zoom(2)
        shot("robot_3d_exploded", pad=230)
        # 배선 보기: 위층을 숨기고 비스듬히 확대
        click("document.querySelector('#bAsm').click()")
        click("document.querySelector('[data-v=top]').click(); document.querySelector('[data-cam=iso]').click()")
        zoom(3)
        shot("robot_3d_wiring", pad=230)
        # 옆모습: 위층·스캔면을 다시 켜서 라이다 스캔 높이를 보임
        click("document.querySelector('[data-v=top]').click(); document.querySelector('[data-v=scan]').click()")
        click("document.querySelector('[data-cam=side]').click()")
        zoom(3)
        shot("robot_3d_side", pad=330, thr=110)
        browser.close()


if __name__ == "__main__":
    main(offline="--offline" in sys.argv)
