"""장의 모든 단계를 검사하고 두 화면 크기로 찍는다. 만드는 사람이 눈으로 확인할 때 씀.
   ../presentation/.venv/Scripts/python.exe -X utf8 shots.py <장id> <저장 폴더> [몇 초 뒤에 찍을지, 기본 2.2]"""
import functools, http.server, os, sys, threading
from playwright.sync_api import sync_playwright
ch, out = sys.argv[1], sys.argv[2]
wait = float(sys.argv[3]) if len(sys.argv) > 3 else 2.2
here = os.path.dirname(os.path.abspath(__file__))
os.makedirs(out, exist_ok=True)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


http.server.ThreadingHTTPServer.request_queue_size = 64
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=here))
threading.Thread(target=srv.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{srv.server_port}/index.html"
with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
    for tag, w, h in (("pc", 1280, 800), ("phone", 375, 812)):
        pg = b.new_page(viewport={"width": w, "height": h}, color_scheme="light")
        msgs = []
        pg.on("console", lambda m: msgs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: msgs.append(str(e)))
        pg.goto(f"{url}#{ch}/1")
        pg.wait_for_timeout(600)
        n = pg.evaluate("id=>{const c=GUIDE.chapters.find(c=>c.id===id);return c?c.steps.length:0}", ch)
        if not n:
            sys.exit(f"장 {ch} 없음: {msgs}")
        print(tag, f"{n}단계, 검사:", *pg.evaluate("id=>GUIDE.test(id)", ch), sep="\n  ")
        for i in range(n):
            pg.evaluate("([id,i])=>GUIDE.go(id,i,true)", [ch, i])
            pg.wait_for_timeout(int(wait * 1000))
            pg.screenshot(path=os.path.join(out, f"{ch}_{i + 1:02d}_{tag}.png"))
        if msgs:
            print("  오류:", *sorted(set(msgs)), sep="\n    ")
        pg.close()
    b.close()
srv.shutdown()
