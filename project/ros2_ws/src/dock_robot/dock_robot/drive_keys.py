"""방향키로 로봇 몰기 (시연 영상, 자리 옮기기). 누르는 동안만 움직이고, 손을 떼면 멈춘다.

  ros2 run dock_robot drive            속도 0.15 m/s, 회전 0.9 rad/s 로 시작
  키: ↑ ↓ ← → 또는 w s a d (영문), 앞으로 가며 돌기 = q e, 빠르게/느리게 = + -, 멈춤 = 빈칸, 끝내기 = x 또는 Ctrl+C

멈추는 장치: 0.6초 동안 키가 없으면 0을 보냄 -> 이 프로그램이나 Wi-Fi가 끊기면 ESP32가 0.2초 뒤 멈춤.
/scan 이 오면 앞(또는 뒤) 25cm 안에 물체가 있을 때 그쪽으로는 안 감. /scan 이 없으면 사람이 보고 몬다.
자동 도킹(fuzzy, policy)을 켠 채로 쓰지 않는다: /cmd_vel 을 같이 보내면 섞인다. 그때는 teleop(/cmd_vel_teleop)을 쓴다.
"""
import argparse
import math
import os
import select
import sys
import termios
import time
import tty

HOLD, NEAR, HALF_W = 0.6, 0.25, 0.13      # 키를 뗀 것으로 보는 시간, 멈추는 거리[m], 로봇 길의 반폭[m]
KEYS = {'\x1b[A': (1, 0), '\x1b[B': (-1, 0), '\x1b[D': (0, 1), '\x1b[C': (0, -1),
        'w': (1, 0), 's': (-1, 0), 'a': (0, 1), 'd': (0, -1), 'q': (1, .5), 'e': (1, -.5)}


def decode(buf):
    """읽은 글자 뭉치 -> 마지막으로 누른 키 하나 (방향키는 세 글자)."""
    out, i = None, 0
    while i < len(buf):
        n = 3 if buf[i] == '\x1b' else 1
        out, i = buf[i:i + n], i + n
    return out


def blocked(points, direction):
    """로봇 좌표의 점들(x 앞, y 왼쪽)에서, 그 방향 길에 있는 가장 가까운 거리. 없으면 무한대. 로봇 몸(앞 9cm, 뒤 14cm)은 뺀다."""
    d = [abs(x) for x, y in points if abs(y) < HALF_W and (x > .09 if direction > 0 else x < -.14)]
    return min(d, default=math.inf)


def main():
    import rclpy
    from geometry_msgs.msg import Twist
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import LaserScan
    ap = argparse.ArgumentParser()
    ap.add_argument('--v', type=float, default=0.15)
    ap.add_argument('--w', type=float, default=0.9)
    ap.add_argument('--topic', default='/cmd_vel')
    ap.add_argument('--yaw', type=float, default=math.pi, help='라이다 방향(SCAN_YAW). 12/13 실측 3.1416')
    a = ap.parse_args(rclpy.utilities.remove_ros_args(sys.argv)[1:])
    rclpy.init()
    node, pts, seen = rclpy.create_node('drive_keys'), [], [0.0]

    def scan(m):
        pts[:] = [(r * math.cos(t), r * math.sin(t)) for i, r in enumerate(m.ranges) if .16 < r < 2.0
                  for t in (m.angle_min + i * m.angle_increment + a.yaw,)]
        seen[0] = time.monotonic()
    node.create_subscription(LaserScan, '/scan', scan, qos_profile_sensor_data)
    pub = node.create_publisher(Twist, a.topic, qos_profile_sensor_data)
    fd = sys.stdin.fileno()
    old, v, w, key, t_key = termios.tcgetattr(fd), a.v, a.w, None, 0.0
    print('방향키(또는 w a s d)를 누르는 동안만 움직여요. q/e = 앞으로 가며 돌기, +/- = 속도, 빈칸 = 멈춤, x = 끝내기\r')
    try:
        tty.setraw(fd)
        while True:
            if select.select([fd], [], [], 0.05)[0]:
                k = decode(os.read(fd, 64).decode(errors='ignore'))
                if k in ('x', '\x03'):
                    break
                if k in ('+', '='):
                    v, w = min(v + .03, .30), min(w + .1, 1.5)
                elif k == '-':
                    v, w = max(v - .03, .06), max(w - .1, .4)
                else:
                    key, t_key = KEYS.get(k), time.monotonic()
            rclpy.spin_once(node, timeout_sec=0)
            m, note = Twist(), '멈춤'
            if key and time.monotonic() - t_key < HOLD:
                m.linear.x, m.angular.z, note = v * key[0], w * key[1], '움직임'
                if key[0] and time.monotonic() - seen[0] < 1.0 and blocked(pts, key[0]) < NEAR:
                    m.linear.x, note = 0.0, '앞에 물체! 그쪽으로는 안 감'
            if time.monotonic() - t_key < HOLD + .5:      # 멈춘 직후까지만 보냄: 가만히 있을 때 다른 조종(휴대폰)과 섞이지 않게
                pub.publish(m)
            sys.stdout.write(f'\r속도 {v:.2f} m/s  회전 {w:.1f}  {note:<24}')
            sys.stdout.flush()
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
        pub.publish(Twist())
        print('\n끝. 로봇을 멈췄어요.')
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
