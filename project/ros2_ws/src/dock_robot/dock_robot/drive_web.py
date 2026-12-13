"""휴대폰으로 로봇 몰기: Pi가 8080 포트에 단추 화면을 연다. 누르는 동안만 움직인다.

  ros2 run dock_robot drive_web       짧은 명령 phone. 휴대폰에서 http://<Pi 주소>:8080

**자동 도킹(fuzzy, policy)을 켠 채로 쓰지 않는다**: 같은 /cmd_vel 을 보내서 명령이 섞인다.
비밀번호가 없다. 같은 집 Wi-Fi 안에서만 쓰고, 시연이 끝나면 끈다(pkill -f drive_web).

멈추는 순서: 손을 뗌·화면이 가려짐 -> 멈춤을 바로 보냄. 연결이 끊김 -> 0.35초 뒤 0을 보냄.
이 프로그램이 죽음 -> ESP32가 0.2초 뒤 멈춤. 명령이 없을 때는 /cmd_vel 에 아무것도 보내지 않는다.
"""
import argparse
import json
import math
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from dock_robot.drive_keys import NEAR, blocked

HOLD, ZERO_FOR = 0.35, 0.5                       # 마지막 명령 뒤 멈추는 시간, 멈춘 뒤 0을 보내는 시간 [s]
SPEEDS = {1: (0.10, 0.6), 2: (0.15, 0.9), 3: (0.22, 1.2)}   # 단계: (직진 m/s, 회전 rad/s)


def to_speed(f, t, level):
    """단추 값(-1~1)과 단계 -> (v, w). 이상한 값은 0, 넘치면 자름."""
    def clip(x):
        try:
            x = float(x)
        except (TypeError, ValueError):
            return 0.0
        return max(-1.0, min(1.0, x)) if math.isfinite(x) else 0.0
    v, w = SPEEDS.get(level, SPEEDS[1])
    return v * clip(f), w * clip(t)


class Gate:
    """마지막 명령을 잠깐만 살려 둔다. out(now) = (v, w), 멈춘 직후 0.5초는 (0, 0), 그 뒤는 None(아무것도 안 보냄)."""

    def __init__(self):
        self.v = self.w = 0.0
        self.t_cmd = self.t_move = -1e9
        self.seq = {}

    def put(self, v, w, now, who='', seq=0):
        if seq <= self.seq.get(who, -1):         # 늦게 도착한 옛 명령(손 뗀 뒤의 '앞으로')은 버림
            return False
        if who not in self.seq and len(self.seq) > 50:
            self.seq.clear()
        self.seq[who] = seq
        self.v, self.w, self.t_cmd = v, w, now
        return True

    def out(self, now):
        if (self.v or self.w) and now - self.t_cmd < HOLD:
            self.t_move = now
            return self.v, self.w
        return (0.0, 0.0) if now - self.t_move < ZERO_FOR else None


PAGE = """<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover">
<title>로봇 조종</title><style>
*{box-sizing:border-box;-webkit-user-select:none;user-select:none;-webkit-touch-callout:none;-webkit-tap-highlight-color:transparent}
html,body{margin:0;height:100%;overflow:hidden;touch-action:none;background:#eef1f4;color:#17202a;font-family:system-ui,"Malgun Gothic",sans-serif}
body{display:flex;flex-direction:column;gap:12px;padding:max(12px,env(safe-area-inset-top)) 14px max(16px,env(safe-area-inset-bottom))}
#msg{min-height:58px;border-radius:12px;padding:8px 14px;background:#fff;font-size:18px;line-height:1.3;font-weight:700;display:flex;align-items:center}
#msg.bad{background:#b3261e;color:#fff}#msg.go{background:#1a56c4;color:#fff}
#st{display:flex;justify-content:space-between;font-size:15px;color:#42505e;font-variant-numeric:tabular-nums}
#sp{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
button{border:0;border-radius:14px;font:700 19px/1.2 inherit;font-family:inherit;color:#17202a;background:#fff;touch-action:none}
#sp button{height:50px;font-size:18px}#sp button.on{background:#17202a;color:#fff}
#pad{flex:1;min-height:0;display:grid;grid-template-columns:repeat(3,1fr);grid-template-rows:repeat(3,1fr);gap:10px}
#pad button b{display:block;font-size:40px;line-height:1.1;font-weight:400}
#pad button.on{background:#1a56c4;color:#fff}
#stop{background:#c62828!important;color:#fff!important;font-size:24px}
</style></head><body>
<div id="msg">단추를 누르는 동안만 움직여요</div>
<div id="st"><span id="s1">앞 -</span><span id="s2">전압 -</span><span id="s3">연결 확인 중</span></div>
<div id="sp"><button data-l="1">느림</button><button data-l="2">보통</button><button data-l="3">빠름</button></div>
<div id="pad">
<button data-f="1" data-t="0.5"><b>&#8598;</b>앞 왼쪽</button><button data-f="1" data-t="0"><b>&#8593;</b>앞</button><button data-f="1" data-t="-0.5"><b>&#8599;</b>앞 오른쪽</button>
<button data-f="0" data-t="1"><b>&#8634;</b>왼쪽 돌기</button><button id="stop">멈춤</button><button data-f="0" data-t="-1"><b>&#8635;</b>오른쪽 돌기</button>
<span></span><button data-f="-1" data-t="0"><b>&#8595;</b>뒤</button><span></span></div>
<script>
const $=i=>document.getElementById(i),me=Math.random().toString(36).slice(2);let seq=0,cur=null,lv=1,timer=0,busy=0,ok=0;
const post=(f,t)=>{const a=new AbortController,k=setTimeout(()=>a.abort(),400);busy++;
 return fetch('/cmd',{method:'POST',body:JSON.stringify({f,t,l:lv,who:me,seq:++seq}),signal:a.signal}).then(()=>{ok=Date.now()},()=>{}).finally(()=>{clearTimeout(k);busy--})};
const tick=()=>{if(cur&&busy<3)post(+cur.dataset.f,+cur.dataset.t)};
function stop(){if(cur)cur.classList.remove('on');cur=null;clearInterval(timer);timer=0;post(0,0);setTimeout(()=>{if(!cur)post(0,0)},80)}
function start(b){if(cur)cur.classList.remove('on');cur=b;b.classList.add('on');tick();if(!timer)timer=setInterval(tick,100)}
document.querySelectorAll('#pad button').forEach(b=>b.addEventListener('pointerdown',e=>{e.preventDefault();b.id==='stop'?stop():start(b)}));
for(const n of ['pointerup','pointercancel'])addEventListener(n,()=>{if(cur)stop()});
for(const n of ['blur','pagehide'])addEventListener(n,()=>{if(cur)stop()});
document.addEventListener('visibilitychange',()=>{if(document.hidden&&cur)stop()});
for(const n of ['contextmenu','selectstart','gesturestart','dblclick'])document.addEventListener(n,e=>e.preventDefault());
document.addEventListener('touchmove',e=>e.preventDefault(),{passive:false});
const setL=l=>{lv=l;document.querySelectorAll('#sp button').forEach(b=>b.classList.toggle('on',+b.dataset.l===l))};
document.querySelectorAll('#sp button').forEach(b=>b.addEventListener('pointerdown',()=>setL(+b.dataset.l)));setL(1);
async function state(){let s=null;const a=new AbortController,k=setTimeout(()=>a.abort(),900);
 try{s=await(await fetch('/state',{signal:a.signal})).json();ok=Date.now()}catch(e){}clearTimeout(k);
 const m=$('msg');let t='단추를 누르는 동안만 움직여요',c='';
 if(!s&&Date.now()-ok>1500){t='연결이 끊겼어요. 로봇은 멈춰요';c='bad'}
 else if(s){$('s1').textContent='앞 '+(s.front==null?'2m 넘게 빔':s.front.toFixed(2)+'m');$('s2').textContent='전압 '+(s.volt?s.volt.toFixed(2)+'V':'-');$('s3').textContent=s.esp?'로봇 연결됨':'로봇 응답 없음';
  if(s.fault){t='막힘 보호가 걸렸어요. 스위치를 끄고 EN 버튼';c='bad'}else if(!s.esp){t='ESP32가 대답하지 않아요';c='bad'}
  else if(s.other&&s.other.length){t='다른 조종 프로그램이 켜져 있어요('+s.other.join(', ')+'). 그쪽을 먼저 꺼요';c='bad'}
  else if(s.blocked){t='가까이에 물체가 있어요. 그쪽으로는 안 가요';c='bad'}else if(s.low){t='전압이 낮아요. 잠깐 멈춰 주세요';c='bad'}
  else if(!s.scan){t='라이다가 꺼져 있어요. 눈으로 보며 몰아요';c='bad'}else if(cur){t='움직이는 중';c='go'}}
 m.textContent=t;m.className=c;setTimeout(state,400)}state();
</script></body></html>"""


def make_handler(gate, lock, state):
    class H(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'

        def _send(self, body, kind):
            b = body.encode()
            self.send_response(200)
            self.send_header('Content-Type', kind + '; charset=utf-8')
            self.send_header('Content-Length', str(len(b)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            if self.path == '/':
                self._send(PAGE, 'text/html')
            elif self.path == '/state':
                self._send(json.dumps(state()), 'application/json')
            else:
                self.send_error(404)

        def do_POST(self):
            n = min(int(self.headers.get('Content-Length') or 0), 500)
            try:
                d = json.loads(self.rfile.read(n))
                v, w = to_speed(d.get('f'), d.get('t'), d.get('l'))
                who, seq = str(d.get('who', ''))[:20], int(d.get('seq', 0))
            except (ValueError, TypeError, AttributeError):
                return self.send_error(400)
            if self.path != '/cmd':
                return self.send_error(404)
            with lock:
                gate.put(v, w, time.monotonic(), who, seq)
            self._send('{}', 'application/json')

        def log_message(self, *a):
            pass
    return H


def main():
    import rclpy
    from geometry_msgs.msg import Twist
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import LaserScan
    from std_msgs.msg import Float32MultiArray
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=8080)
    ap.add_argument('--topic', default='/cmd_vel')
    ap.add_argument('--yaw', type=float, default=math.pi, help='라이다 방향(SCAN_YAW). 12/13 실측 3.1416')
    a = ap.parse_args(rclpy.utilities.remove_ros_args(sys.argv)[1:])
    rclpy.init()
    node, gate, lock = rclpy.create_node('drive_web'), Gate(), threading.Lock()
    s = dict(pts=[], t_scan=0.0, esp=None, t_esp=0.0, volt=None, low=False, t_block=0.0, other=[])

    def scan(m):
        s['pts'] = [(r * math.cos(t), r * math.sin(t)) for i, r in enumerate(m.ranges) if .16 < r < 2.0
                    for t in (m.angle_min + i * m.angle_increment + a.yaw,)]
        s['t_scan'] = time.monotonic()

    def esp(m):
        s['esp'], s['t_esp'] = list(m.data), time.monotonic()

    def state():
        now, d = time.monotonic(), blocked(s['pts'], 1)
        return dict(front=round(d, 2) if math.isfinite(d) else None, scan=now - s['t_scan'] < 1, esp=now - s['t_esp'] < 1,
                    fault=bool(s['esp'] and s['esp'][15]), volt=s['volt'], low=s['low'], blocked=now - s['t_block'] < .5, other=s['other'])

    def power():                                  # 전압은 2초마다 (vcgencmd)
        while True:
            try:
                def q(*c):
                    return subprocess.run(['vcgencmd', *c], capture_output=True, text=True, timeout=3).stdout
                s['volt'] = float(q('pmic_read_adc', 'EXT5V_V').split('=')[1].rstrip('V\n '))
                s['low'] = bool(int(q('get_throttled').split('=')[1], 16) & 1)   # 지금 전압 부족
            except (OSError, IndexError, ValueError, subprocess.SubprocessError):
                pass
            s['other'] = sorted({i.node_name for i in node.get_publishers_info_by_topic(a.topic)} - {node.get_name()})
            time.sleep(2)
    node.create_subscription(LaserScan, '/scan', scan, qos_profile_sensor_data)
    node.create_subscription(Float32MultiArray, '/esp32_status', esp, qos_profile_sensor_data)
    pub = node.create_publisher(Twist, a.topic, qos_profile_sensor_data)

    def tick():
        now = time.monotonic()
        with lock:
            o = gate.out(now)
        if o is None:
            return
        m = Twist()
        m.linear.x, m.angular.z = o
        if o[0] and now - s['t_scan'] < 1 and blocked(s['pts'], o[0]) < NEAR:
            m.linear.x, s['t_block'] = 0.0, now
        pub.publish(m)
    node.create_timer(0.05, tick)
    srv = ThreadingHTTPServer(('0.0.0.0', a.port), make_handler(gate, lock, state))
    srv.daemon_threads = True
    for f in (srv.serve_forever, power):
        threading.Thread(target=f, daemon=True).start()
    print(f'휴대폰 조종 화면: 포트 {a.port}, 명령 {a.topic}', flush=True)
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if rclpy.ok():
            pub.publish(Twist())
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
