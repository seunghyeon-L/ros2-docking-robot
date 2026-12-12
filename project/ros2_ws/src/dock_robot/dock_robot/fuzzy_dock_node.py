"""퍼지 도킹 노드: /dock/state -> /cmd_vel_auto (README 8장, 규칙 15개).

2D 시뮬레이터의 고전 기준선 fuzzy_perceived(project/learning/policies.py Perceived)와 같게 동작 (12/12 결정, README 13장 4번):
- 규칙 15개 그대로 (fuzzy.py = project/sw/fuzzy_docking.py)
- aim_ahead=true(기본): 충전대 축 위 앞쪽 점 min(ahead_max, ahead_gain*d)를 겨눔, d < ahead_min_d(0.15m)면 판 가운데를 겨눔
  (README 8-4, sim_docking.py lead=True, learning/vdetect.dock_to_inputs와 같은 식)
- 충전대 위치는 dock_detector가 오도메트리로 옮겨 가며 지수 평균한 값 (못 봐도 hold_sec=3초까지 그 값을 씀)
- 그래도 못 찾으면(found=0) 마지막 alpha 쪽으로 search_w(0.3rad/s) 제자리 회전하며 찾음 (실물은 search_max_sec 뒤 정지)

/dock/state (Float32MultiArray) = [found, d, alpha_deg, phi_deg, x, y, axis_yaw_deg, score] (dock_detector)
실물에서 더한 것 (안전):
- /dock/state 자체가 state_timeout 넘게 안 오면(인식 노드가 죽음·라이다 빠짐) 회전하지 않고 바로 정지
- 마지막 d가 final_approach_dist 안인데 못 찾으면 final_approach_speed로 직진(거리로 약 12 cm: final_approach_sec를
  speed_scale로 나눔), 그래도 접점이 없으면 정지 (팔 사이에서 찾기 회전을 하지 않음)
- 위 정지들(끊김·못 찾음·마지막 직진 끝)이 1초 넘게 이어지면 STOPPED -> 입력이 돌아와도 저절로 움직이지 않음
- 접점 디바운스·멈춤(밀기) 감시는 dock_controller.py
"""
import math

from std_msgs.msg import Float32MultiArray

from dock_robot.node_main import run_node
from dock_robot.dock_controller import DockController
from dock_robot.fuzzy import aim_point, fuzzy_dock


class FuzzyDock(DockController):
    def __init__(self, **kwargs):
        super().__init__('fuzzy_dock', **kwargs)
        p = self.declare_parameter
        self.aim_ahead = bool(p('aim_ahead', True).value)
        self.ahead_max = float(p('ahead_max', 0.25).value)
        self.ahead_gain = float(p('ahead_gain', 0.6).value)
        self.ahead_min_d = float(p('ahead_min_d', 0.15).value)
        self.state_timeout = float(p('state_timeout', 0.5).value)
        self.search_w = float(p('search_w', 0.3).value)
        self.search_max_sec = float(p('search_max_sec', 15.0).value)
        self.final_dist = float(p('final_approach_dist', 0.10).value)
        self.final_speed = float(p('final_approach_speed', 0.04).value)
        # 마지막 직진은 거리로 정함(0.04 m/s x 3 s = 12 cm). speed_scale로 느려지면 그만큼 오래
        self.final_sec = float(p('final_approach_sec', 3.0).value) / self.speed_scale
        self.check_param(self.state_timeout > 0 and self.final_sec >= 0 and self.search_max_sec >= 0,
                         'state_timeout > 0, final_approach_sec >= 0, search_max_sec >= 0')
        self.check_param(0 <= self.final_speed <= 0.1 and 0 <= self.search_w <= 1.0,
                         '0 <= final_approach_speed <= 0.1, 0 <= search_w <= 1.0')
        self.state = None
        self.t_state = None
        self.create_subscription(Float32MultiArray, 'dock/state', self._on_state, 10)
        self.create_timer(1.0, self._log_status)
        self.on_activate()
        self.get_logger().info(
            f'퍼지 도킹 준비: {self.rate_hz:.0f}Hz, {self.describe_mode()}, '
            f'켜기: ros2 service call /dock/enable std_srvs/srv/SetBool "{{data: true}}"')

    def describe_mode(self):
        aim = (f'aim_ahead(max={self.ahead_max} gain={self.ahead_gain} center<{self.ahead_min_d}m)'
               if self.aim_ahead else 'aim_center')
        return f'fuzzy15 {aim} search_w={self.search_w} speed_scale={self.speed_scale}'

    def on_activate(self):
        self.t_active = self.now()
        self.last_seen = None
        self.last_d = None
        self.last_a = 0.0
        self.final_failed = False
        self.note = ''
        self.dbg = None

    def _on_state(self, msg):
        self.state = list(msg.data)
        self.t_state = self.now()

    def _say(self, note, text, warn=False):
        if self.note != note:
            # rclpy는 같은 호출 줄에서 로그 등급이 바뀌면 ValueError를 냄 -> 등급마다 다른 줄에서 부름
            if warn:
                self.get_logger().warn(text)
            else:
                self.get_logger().info(text)
            self.note = note

    def compute(self, now):
        s = self.state
        fresh = s is not None and self.t_state is not None and now - self.t_state < self.state_timeout
        if not fresh:
            # dock_detector가 죽었거나 라이다가 빠짐 -> 찾기 회전도 하지 않고 정지
            self._say('stale', f'/dock/state가 {self.state_timeout}초 넘게 안 옴 (dock_detector·라이다 확인) -> 정지',
                      warn=True)
            self.dbg = None
            self.halt_reason = '/dock/state 끊김(인식 노드·라이다)'
            return 0.0, 0.0
        if self.final_failed:
            self.halt_reason = '마지막 직진 뒤 접점 없음'
            return 0.0, 0.0
        if len(s) >= 4 and s[0] > 0.5 and all(math.isfinite(v) for v in s[1:4]):
            d, alpha = float(s[1]), float(s[2])
            a = alpha
            if self.aim_ahead and len(s) >= 7 and all(math.isfinite(v) for v in s[4:7]):
                gx, gy = aim_point(s[4], s[5], math.radians(s[6]), d, True,
                                   self.ahead_max, self.ahead_gain, self.ahead_min_d)
                a = math.degrees(math.atan2(gy, gx))
            v, w = fuzzy_dock(d, a)
            self._say('track', '충전대 따라감')
            self.last_seen, self.last_d, self.last_a = now, d, a
            self.dbg = (d, alpha, a)
            return v, w
        self.dbg = None
        since = now - (self.last_seen if self.last_seen is not None else self.t_active)
        if self.last_d is not None and self.last_d < self.final_dist:
            if since < self.final_sec:
                self._say('final', f'마지막 접근: 충전대가 안 보임(d={self.last_d:.3f}) -> '
                                   f'{self.final_speed * self.speed_scale:.3f} m/s 직진, 최대 {self.final_sec:.1f}s')
                return self.final_speed, 0.0
            # 직진이 끝났는데 접점이 없음 -> 충전대 팔 사이에서 돌지 않게 정지 (다시 하려면 /dock/enable)
            self.final_failed = True
            self.halt_reason = '마지막 직진 뒤 접점 없음'
            self._say('final_fail', f'마지막 직진 {self.final_sec:.1f}초 동안 접점 없음 -> 정지 '
                                    f'(다시 하려면 /dock/enable true)', warn=True)
            return 0.0, 0.0
        if self.search_w > 0 and since < self.search_max_sec:
            sgn = 1.0 if self.last_a >= 0 else -1.0
            self._say('search', f'충전대 못 찾음 -> 제자리 회전하며 찾기 ({sgn * self.search_w:+.2f} rad/s, '
                                f'최대 {self.search_max_sec:.0f}s)')
            return 0.0, sgn * self.search_w
        self._say('stop', f'충전대를 {self.search_max_sec:.0f}초 동안 못 찾아 정지', warn=True)
        self.halt_reason = '충전대를 못 찾음'
        return 0.0, 0.0

    def _log_status(self):
        if self.mode != 'ACTIVE':
            return
        v, w = self.last_out
        if self.dbg:
            d, alpha, a = self.dbg
            aim = f' 겨눔={a:+.1f}' if self.aim_ahead else ''
            self.get_logger().info(f'd={d:.3f}m alpha={alpha:+.1f}deg{aim} -> v={v:+.3f} w={w:+.3f}')
        else:
            self.get_logger().info(f'충전대 정보 없음({self.note}) -> v={v:+.3f} w={w:+.3f}')


def main(args=None):
    run_node(FuzzyDock, args)


if __name__ == '__main__':
    main()
