"""실물 ESP32의 정지 기능을 여러 번 재는 시험 (Pi에서 실행, 에이전트가 켜진 상태).

  python3 bench_esp32.py cut 20     명령을 보내다 끊고, 출력이 0이 되는 때를 잼 (왼쪽·오른쪽 번갈아 20번)
  python3 bench_esp32.py stall      바퀴가 못 도는 상태에서 /cmd_vel 을 보내고, 스스로 꺼지는 때를 잼 (한 번, fault가 걸림)

**모터 전원(배터리, VM)을 잇지 않고** 한다. /esp32_status 는 0.1초마다 오므로 멈춘 때는 '아직 나옴'과 '0이 됨' 사이로만 안다.
시간은 ESP32가 스스로 센 '마지막 명령 뒤 지난 시간'([9]칸)을 써서 통신 지연이 안 섞인다.
"""
import json
import random
import sys
import time

import rclpy
from geometry_msgs.msg import Twist, Vector3
from rclpy.qos import qos_profile_sensor_data as Q
from std_msgs.msg import Float32MultiArray

rclpy.init()
n = rclpy.create_node('bench_esp32')
st = []
n.create_subscription(Float32MultiArray, '/esp32_status', lambda m: st.append((time.monotonic(), list(m.data))), Q)
pm, pv = n.create_publisher(Vector3, '/motor_test', Q), n.create_publisher(Twist, '/cmd_vel', Q)


def spin(s):
    t = time.monotonic()
    while time.monotonic() - t < s:
        rclpy.spin_once(n, timeout_sec=0.005)


def send(pub, msg, s):
    t = time.monotonic()
    while time.monotonic() - t < s:
        pub.publish(msg)
        spin(0.05)


spin(3)
assert st, '상태가 안 옴'
assert st[-1][1][15] == 0, 'fault가 걸려 있음'
out = []
if sys.argv[1] == 'cut':
    for i in range(int(sys.argv[2])):
        side = i % 2
        st.clear()
        send(pm, Vector3(x=0.15 * (side == 0), y=0.15 * (side == 1)), 1.0 + random.random() * 0.1)
        spin(0.8)
        u = [(d[9], abs(d[1 + side]), d[0]) for _, d in st]
        peak = max(x[1] for x in u)
        k = max(j for j, x in enumerate(u) if x[1] > 0)      # 마지막으로 출력이 남아 있던 때
        after = u[k + 1:]
        out.append(dict(side='LR'[side], power=round(peak, 3), last_on_s=round(u[k][0], 3), first_zero_s=round(after[0][0], 3),
                        stayed_zero=all(x[1] == 0 for x in after), n_after=len(after)))
        print(out[-1], flush=True)
else:
    m = Twist()
    m.linear.x = 0.05
    st.clear()
    t0 = time.monotonic()
    send(pv, m, 3.0)
    on = [(t - t0, max(abs(d[1]), abs(d[2]))) for t, d in st if d[15] == 0 and t > t0]
    off = [(t - t0, max(abs(d[1]), abs(d[2]))) for t, d in st if d[15] == 1]
    out.append(dict(peak=round(max(x[1] for x in on), 3), last_ok_s=round(on[-1][0], 3), fault_s=round(off[0][0], 3) if off else None,
                    zero_after_fault=all(x[1] == 0 for x in off), n_after=len(off)))
    print(out[-1])
print('JSON ' + json.dumps(out))
n.destroy_node()
rclpy.shutdown()
