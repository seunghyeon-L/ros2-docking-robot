"""첫 모터 시험 도우미 (하드웨어 안내서 7-4~7-6). 바퀴를 든 채, 손은 로커 스위치 옆에서.

  ros2 run dock_robot motor_check status          ESP32 상태를 말로 풀어서 한 번
  ros2 run dock_robot motor_check hand            20초 동안 손으로 돌린 카운트 (모터 전원 없이)
  ros2 run dock_robot motor_check spin left       왼쪽만 0.15로 2초 (right = 오른쪽, --power 0.2, --sec 1)
  ros2 run dock_robot motor_check sweep left      0.10부터 올리며 돌기 시작하는 출력 찾기
  ros2 run dock_robot motor_check turns left      손으로 앞으로 10바퀴 돌린 뒤 한 바퀴 카운트(CPR) 계산

/motor_test 만 보낸다(속도 제어 없이 정해진 힘, 펌웨어가 0.5에서 자름). 다른 프로그램이 /cmd_vel 이나 /motor_test 를
보내고 있거나, fault 가 걸려 있으면 돌리지 않는다. 이 프로그램이 죽으면 펌웨어가 0.2초 뒤 멈춘다.
"""
import argparse
import sys
import time

SIDES = {'left': ('왼쪽', 1, 12), 'right': ('오른쪽', 2, 13)}   # 이름, /esp32_status 출력 칸, 카운트 칸
MAX_POWER, MAX_SEC, MOVED = 0.50, 3.0, 20                      # MOVED: 이보다 적게 변하면 안 돈 것으로 봄(2520의 약 3도)
RESET = {1: '전원·EN 버튼', 3: '소프트웨어', 4: '패닉', 5: '워치독', 6: '워치독', 7: '워치독', 9: '전압 강하'}


def judge_spin(side, d_left, d_right):
    """한쪽만 돌렸을 때 두 카운트의 변화 -> (괜찮은가, 설명). 어느 바퀴가 돌았는지는 사람이 눈으로 본다."""
    ko, own, other = ('왼쪽', d_left, d_right) if side == 'left' else ('오른쪽', d_right, d_left)
    if abs(own) < MOVED and abs(other) < MOVED:
        return False, '카운트가 안 변함. 바퀴가 돌았으면 엔코더 선, 안 돌았으면 힘(--power)이나 모터 전원을 봄'
    if abs(own) < MOVED:
        return False, f'{ko}에 힘을 줬는데 반대쪽 카운트가 변함. 어느 바퀴가 돌았는지 보고 선을 바꿔 꽂음(안내서 7-5의 8번)'
    if abs(other) >= MOVED:
        return False, '두 카운트가 같이 변함. 반대쪽 바퀴를 손으로 건드렸는지, 선이 섞였는지 봄'
    return True, f'{ko} 카운트 {own:+d} ({"늘어남 +" if own > 0 else "줄어듦 -"})'


def constants(forward, count_plus):
    """+출력으로 본 것 -> 펌웨어 상수 (dir, enc). 안내서 7-5 표, CHANGES_1212.md 4장."""
    d = 1 if forward else -1
    return d, (1 if count_plus else -1) * d


def cpr(before, after, turns):
    return (after - before) / float(turns)


def describe(d):
    """/esp32_status 17칸 -> 사람이 읽을 말."""
    return [f'켜진 지 {d[14]:.0f}초 (마지막 다시 시작: {RESET.get(int(d[16]), int(d[16]))}), 연결 {d[11]:.0f}번째',
            f'상태: {"fault 걸림 - 스위치 끄고 EN 버튼" if d[15] else "이상 없음"}, '
            f'{"명령 없음(멈춤)" if d[0] else "명령 받는 중"}, 기울기 센서 {"읽힘" if d[8] else "안 읽힘"}',
            f'출력 왼 {d[1]:+.2f} 오 {d[2]:+.2f} | 카운트 왼 {d[12]:.0f} 오 {d[13]:.0f}']


class Bench:
    def __init__(self):
        import rclpy
        from geometry_msgs.msg import Vector3
        from rclpy.qos import qos_profile_sensor_data
        from std_msgs.msg import Float32MultiArray
        rclpy.init()
        self.rclpy, self.Vector3, self.d, self.t = rclpy, Vector3, None, 0.0
        self.node = rclpy.create_node('motor_check')
        self.node.create_subscription(Float32MultiArray, 'esp32_status', self._on, qos_profile_sensor_data)
        self.pub = None
        self.spin(6.0, until=lambda: self.d is not None)
        if self.d is None:
            sys.exit('ESP32 상태(/esp32_status)가 안 옵니다. agent가 켜져 있는지 봅니다.')

    def _on(self, m):
        self.d, self.t = list(m.data), time.monotonic()

    def spin(self, sec, until=None):
        t = time.monotonic()
        while time.monotonic() - t < sec and not (until and until()):
            self.rclpy.spin_once(self.node, timeout_sec=0.01)

    def counts(self):
        return int(self.d[12]), int(self.d[13])

    def ready(self):
        self.spin(1.0)   # 다른 노드를 찾을 시간
        busy = {i.node_name for t in ('/cmd_vel', '/motor_test') for i in self.node.get_publishers_info_by_topic(t)}
        if busy:
            sys.exit(f'바퀴 명령을 보내는 프로그램이 있어 멈춤: {", ".join(sorted(busy))}. 먼저 끕니다.')
        if self.d[15]:
            sys.exit('fault가 걸려 있습니다. 스위치 끄고 EN 버튼을 누른 뒤 다시.')
        from rclpy.qos import qos_profile_sensor_data
        self.pub = self.node.create_publisher(self.Vector3, 'motor_test', qos_profile_sensor_data)
        self.spin(2.0, until=lambda: self.pub.get_subscription_count() > 0)

    def drive(self, side, power, sec):
        """한쪽에 힘을 주고 (왼 변화, 오 변화, 본 최대 출력, 멈춘 뒤 더 간 카운트)를 돌려준다."""
        a, seen, col = self.counts(), 0.0, SIDES[side][1]
        msg = self.Vector3(x=power if side == 'left' else 0.0, y=power if side == 'right' else 0.0)
        end = time.monotonic() + sec
        while time.monotonic() < end and not self.d[15]:
            self.pub.publish(msg)
            self.spin(0.05)
            seen = max(seen, abs(self.d[col]))
        self.pub.publish(self.Vector3())            # 0 명령 = 바로 정지
        self.spin(0.15)
        b = self.counts()
        self.spin(1.0)
        c = self.counts()
        return c[0] - a[0], c[1] - a[1], seen, max(abs(c[0] - b[0]), abs(c[1] - b[1]))


def run(a):
    b = Bench()
    if a.cmd == 'status':
        print('\n'.join(describe(b.d)))
    elif a.cmd == 'hand':
        s = b.counts()
        print(f'{a.sec:.0f}초 동안 봅니다. 바퀴 윗부분을 범퍼 쪽으로(앞으로) 천천히 돌려 주세요.', flush=True)
        last, end = None, time.monotonic() + a.sec
        while time.monotonic() < end:
            b.spin(1.0)
            d = tuple(x - y for x, y in zip(b.counts(), s))
            if d != last:
                print(f'  왼쪽 {d[0]:+6d}   오른쪽 {d[1]:+6d}', flush=True)
                last = d
        for ko, v in zip(('왼쪽', '오른쪽'), d):
            print(f'{ko}: ' + ('안 변함' if abs(v) < MOVED else f'{v:+d} -> 앞으로 돌렸으면 부호 {"맞음(+)" if v > 0 else "반대(-)"}'))
    elif a.cmd == 'turns':
        col = 0 if a.side == 'left' else 1
        s = b.counts()[col]
        print(f'{SIDES[a.side][0]} 바퀴를 손으로 앞으로 정확히 {a.n}바퀴 돌리고 손을 떼세요. 5초 동안 가만히 있으면 계산합니다.', flush=True)
        cur, still, t0 = s, time.monotonic(), time.monotonic()
        while time.monotonic() - t0 < 120:
            b.spin(0.3)
            v = b.counts()[col]
            if abs(v - cur) > 3:
                cur, still = v, time.monotonic()
            if abs(cur - s) > MOVED and time.monotonic() - still > 5:
                break
        v = b.counts()[col]
        print(f'카운트 {v - s:+d}, 한 바퀴 = {cpr(s, v, a.n):+.1f} (지금 펌웨어 가정 2520)')
    else:
        b.ready()
        ko = SIDES[a.side][0]
        if a.cmd == 'spin':
            p = min(abs(a.power), MAX_POWER)
            dl, dr, seen, coast = b.drive(a.side, p, min(a.sec, MAX_SEC))
            ok, why = judge_spin(a.side, dl, dr)
            print(f'{ko} {p:.2f}, {min(a.sec, MAX_SEC):.1f}초: 왼 {dl:+d} 오 {dr:+d}, 본 출력 {seen:.2f}, 멈춘 뒤 더 간 카운트 {coast}')
            print(('[됨] ' if ok else '[확인] ') + why)
        else:
            for i in range(2, 11):
                p = i * 0.05
                dl, dr, _, _ = b.drive(a.side, p, 1.0)
                print(f'  {p:.2f}: 왼 {dl:+d} 오 {dr:+d}', flush=True)
                if max(abs(dl), abs(dr)) >= MOVED:
                    print(f'{ko}: {p:.2f}에서 돌기 시작. ' + judge_spin(a.side, dl, dr)[1])
                    break
            else:
                print(f'{ko}: 0.50에서도 카운트가 안 변함. 모터 전원(스위치, VM)과 선을 봅니다.')
    if b.d[15]:
        print('주의: fault가 걸렸습니다. 스위치 끄고 EN 버튼.')
    b.node.destroy_node()
    b.rclpy.try_shutdown()


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    ap = argparse.ArgumentParser(description='첫 모터 시험 도우미')
    sp = ap.add_subparsers(dest='cmd', required=True)
    sp.add_parser('status')
    sp.add_parser('hand').add_argument('--sec', type=float, default=20)
    for name in ('spin', 'sweep', 'turns'):
        p = sp.add_parser(name)
        p.add_argument('side', choices=sorted(SIDES))
        if name == 'spin':
            p.add_argument('--power', type=float, default=0.15)
            p.add_argument('--sec', type=float, default=2.0)
        if name == 'turns':
            p.add_argument('--n', type=int, default=10)
    try:
        run(ap.parse_args())
    except KeyboardInterrupt:
        print('멈춤')


if __name__ == '__main__':
    main()
