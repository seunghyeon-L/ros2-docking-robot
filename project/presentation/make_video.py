"""휴대폰으로 찍은 실물 영상을 순서대로 이어 시연 영상 한 편을 만든다 (촬영 방법: project/영상_촬영표.md).

저장소 폴더에서:
    project\\learning\\.venv\\Scripts\\python.exe project\\presentation\\make_video.py

- submit/영상_원본/ 에 아래 SHOTS 이름으로 넣는다(확장자 자유, '06_퍼지도킹_2.mp4'처럼 뒤에 번호를 붙여 여러 개도 됨).
- submit/영상_원본/영상설정.json (없어도 됨): {"06_퍼지도킹": {"시작": 3, "끝": 28, "배속": 1, "자막": "..."}}
  한 영상에 자막을 여러 개 붙이려면 값을 목록으로: {"06_퍼지도킹": [{"시작": 3, "끝": 9, "자막": "..."}, {"시작": 9, "끝": 20, "자막": "..."}]}
  "_끝": ["첫 줄", "둘째 줄"] 은 마지막에 붙일 결과 화면. "_소리": true 일 때만 원래 소리를 남긴다(집 안 소리가 들어가지 않게 기본은 무음).
- 짧은 발표용: --config submit/영상_원본/발표용.json --no-sim --out submit/영상/발표용_영상.mp4 (설정에 있는 영상만, 적은 순서대로)
- 05 뒤에 submit/영상/시뮬레이션_비교.mp4 를 넣는다(그 영상에는 '시뮬레이션' 표시가 들어 있음).
- 자막은 찍은 사실만 적는다. 성공 횟수나 성능은 잰 뒤에 영상설정.json 에 적는다.
- 휴대폰이 영상에 넣는 위치 정보는 결과 파일에서 지운다.
"""
import argparse
import json
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
W, H, FPS = 1920, 1080, 30
TITLE = ["ROS 2 기반 모방학습 데이터 루프를 이용한", "자율 도킹 로봇"]
SHOTS = {
    "01_로봇소개": "로봇 소개",
    "02_전원": "전원 켜기와 전압 측정",
    "03_모터시험": "바퀴를 든 채 모터 시험",
    "04_라이다인식": "라이다로 충전대를 찾는 시험",
    "05_바닥주행": "바닥 주행 시험",
    "06_퍼지도킹": "퍼지 제어 도킹 시험",
    "07_학습도킹": "시뮬레이션에서 배운 정책을 실물에서 실행",
    "08_실패장면": "실패한 시도",
}
SIM_AFTER = "05_바닥주행"
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".avi", ".webm", ".3gp"}
CONFIG_KEYS = {"시작", "끝", "배속", "자막"}


def font(size, bold=True):
    return ImageFont.truetype(f"C:/Windows/Fonts/{'malgunbd' if bold else 'malgun'}.ttf", size)


def title_card(path):
    im = Image.new("RGB", (W, H), "#FDFDFD")
    d = ImageDraw.Draw(im)
    d.text((W / 2, 400), TITLE[0], font=font(56), fill="#202124", anchor="mm")
    d.text((W / 2, 500), TITLE[1], font=font(84), fill="#202124", anchor="mm")
    d.text((W / 2, 620), "시연 영상", font=font(48, False), fill="#4B5563", anchor="mm")
    d.text((W / 2, 900), "'실물' = 직접 만든 로봇을 휴대폰으로 찍은 장면   ·   '시뮬레이션' = 컴퓨터 안에서 돌린 장면",
           font=font(32, False), fill="#4B5563", anchor="mm")
    im.save(path)


def end_card(path, lines):
    im = Image.new("RGB", (W, H), "#FDFDFD")
    d = ImageDraw.Draw(im)
    y = H / 2 - 50 * (len(lines) - 1)
    for k, t in enumerate(lines):
        d.text((W / 2, y + 100 * k), t, font=font(60 if k == 0 else 44, k == 0), fill="#1A1A1A" if k == 0 else "#4A4A4A", anchor="mm")
    im.save(path)


def caption_bar(path, text, speed):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    top, mid = H - 110, H - 55
    d.rectangle((0, top, W, H), fill=(20, 22, 26, 205))
    d.rounded_rectangle((36, top + 22, 176, H - 22), 12, fill="#5A5A5A")
    d.text((106, mid), "실물", font=font(40), fill="white", anchor="mm")
    right = W - 36
    if speed != 1:
        s = f"{speed:g}배속"
        d.text((right, mid), s, font=font(40), fill="#E0E0E0", anchor="rm")
        right -= d.textlength(s, font=font(40)) + 40
    size = 46
    while d.textlength(text, font=font(size)) > right - 206:
        size -= 2
        if size < 24:
            sys.exit(f"자막이 너무 깁니다. 줄여 주세요: {text}")
    d.text((206, mid), text, font=font(size), fill="white", anchor="lm")
    im.save(path)


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type", "-of", "json", str(path)],
                         capture_output=True, text=True, encoding="utf-8")
    if out.returncode:
        sys.exit(f"영상을 읽을 수 없음: {path.name}\n{out.stderr}")
    j = json.loads(out.stdout)
    kinds = [s.get("codec_type") for s in j["streams"]]
    if "video" not in kinds:
        sys.exit(f"화면이 없는 파일: {path.name}")
    return float(j["format"]["duration"]), "audio" in kinds


def encode(inputs, graph, audio, seconds, out):
    """모든 조각을 같은 형식으로 만들어 나중에 그대로 이어 붙인다."""
    cmd = ["ffmpeg", "-y", "-loglevel", "error", *inputs, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
           "-filter_complex", graph, "-map", "[v]", "-map", audio, "-t", f"{seconds:.3f}", "-r", str(FPS),
           "-c:v", "libx264", "-crf", "20", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-video_track_timescale", "15360",
           "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2", "-map_metadata", "-1", str(out)]
    if subprocess.run(cmd).returncode:
        sys.exit(f"ffmpeg 실패: {out.name}")


FIT = (f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:black,"
       f"setsar=1,fps={FPS},format=yuv420p")


def real_clip(src, caption, cfg, tmp, out, sound=False):
    length, has_audio = probe(src)
    start, end, speed = float(cfg.get("시작", 0)), min(float(cfg.get("끝", length)), length), float(cfg.get("배속", 1))
    if not 0 <= start < end or speed <= 0:
        sys.exit(f"영상설정.json 값이 맞지 않음: {src.name} (길이 {length:.1f}초) {cfg}")
    bar = tmp / f"{out.stem}.png"
    caption_bar(bar, cfg.get("자막", caption), speed)
    graph = f"[0:v]setpts=(PTS-STARTPTS)/{speed},{FIT}[a];[a][1:v]overlay=format=auto,format=yuv420p[v]"
    audio = "2:a"                              # 무음. 배속한 장면도 소리를 뺀다
    if sound and has_audio and speed == 1:
        graph += ";[0:a]aresample=48000:async=1,apad[s]"
        audio = "[s]"
    seconds = (end - start) / speed
    encode(["-ss", str(start), "-t", str(end - start), "-i", str(src), "-i", str(bar)], graph, audio, seconds, out)
    return seconds


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, default=ROOT / "submit/영상_원본")
    ap.add_argument("--sim", type=Path, default=ROOT / "submit/영상/시뮬레이션_비교.mp4")
    ap.add_argument("--out", type=Path, default=ROOT / "submit/영상/시연영상.mp4")
    ap.add_argument("--config", type=Path, help="기본은 <src>/영상설정.json. 따로 주면 그 안에 적은 영상만 적은 순서대로")
    ap.add_argument("--no-sim", action="store_true", help="시뮬레이션 영상을 넣지 않음")
    ap.add_argument("--no-title", action="store_true", help="제목 화면을 넣지 않음")
    a = ap.parse_args()
    a.src.mkdir(parents=True, exist_ok=True)
    cfg_file = a.config or a.src / "영상설정.json"
    cfg = json.loads(cfg_file.read_text(encoding="utf-8-sig")) if cfg_file.exists() else {}

    ending, sound = cfg.pop("_끝", None), cfg.pop("_소리", False)
    stem = {p: unicodedata.normalize("NFC", p.stem) for p in sorted(a.src.iterdir()) if p.suffix.lower() in VIDEO_EXT}
    found = {name: [p for p, s in stem.items() if s.startswith(name)] for name in SHOTS}
    used = [p for ps in found.values() for p in ps]
    for p in stem:
        if p not in used:
            print(f"[안 씀] 이름이 촬영표와 다름: {p.name}")
    for key, val in cfg.items():
        if key not in stem.values():
            print(f"[주의] 영상설정.json 의 '{key}'에 맞는 영상이 없음")
        for v in val if isinstance(val, list) else [val]:
            if set(v) - CONFIG_KEYS:
                sys.exit(f"영상설정.json '{key}'에 모르는 항목: {', '.join(set(v) - CONFIG_KEYS)} (쓸 수 있는 것: 시작, 끝, 배속, 자막)")
    if not used:
        sys.exit(f"실물 영상이 하나도 없음: {a.src}\n이름은 {', '.join(SHOTS)}")

    with tempfile.TemporaryDirectory() as t:
        tmp, parts, total = Path(t), [], 0.0

        def still(draw, seconds, what):
            nonlocal total
            png, out = tmp / f"card{len(parts):02d}.png", tmp / f"p{len(parts):02d}.mp4"
            draw(png)
            encode(["-loop", "1", "-i", str(png)], f"[0:v]{FIT}[v]", "1:a", seconds, out)
            parts.append(out)
            total += seconds
            print(f"{seconds:6.1f}초  {what}")

        def real(p, caption):
            nonlocal total
            val = cfg.get(stem[p], {})
            for v in val if isinstance(val, list) else [val]:
                out = tmp / f"p{len(parts):02d}.mp4"
                sec = real_clip(p, caption, v, tmp, out, sound)
                parts.append(out)
                total += sec
                print(f"{sec:6.1f}초  실물  {p.name}  {v.get('자막', caption)}")

        if not a.no_title:
            still(title_card, 4.0, "제목")
        order = SHOTS.items()
        if a.config:                                     # 짧은 판: 설정에 적은 영상만, 적은 순서대로
            by_stem, order = {v: k for k, v in stem.items()}, []
            for key in cfg:
                real(by_stem[key], next(c for n, c in SHOTS.items() if key.startswith(n)))
        for name, caption in order:
            if not found[name]:
                print(f"[없음] {name} 건너뜀")
            for p in found[name]:
                real(p, caption)
            if name == SIM_AFTER and not a.no_sim:
                if not a.sim.exists():
                    print(f"[없음] {a.sim.name} 건너뜀 (make_sim_video.py 로 만듦)")
                    continue
                sec, _ = probe(a.sim)
                out = tmp / f"p{len(parts):02d}.mp4"
                encode(["-i", str(a.sim)], f"[0:v]{FIT}[v]", "1:a", sec, out)
                parts.append(out)
                total += sec
                print(f"{sec:6.1f}초  시뮬레이션  {a.sim.name}")
        if ending:
            still(lambda png: end_card(png, ending), 6.0, "결과 화면")
        (tmp / "list.txt").write_text("".join(f"file '{p.name}'\n" for p in parts), encoding="utf-8")
        a.out.parent.mkdir(parents=True, exist_ok=True)
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-i", str(tmp / "list.txt"), "-c", "copy",
               "-map_metadata", "-1", "-movflags", "+faststart", str(a.out)]
        if subprocess.run(cmd).returncode:
            sys.exit("이어 붙이기 실패")
    got, _ = probe(a.out)
    if abs(got - total) > 1.0:
        sys.exit(f"길이가 맞지 않음: 조각 합 {total:.1f}초, 결과 {got:.1f}초")
    print(f"{a.out} ({got:.0f}초, {a.out.stat().st_size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
