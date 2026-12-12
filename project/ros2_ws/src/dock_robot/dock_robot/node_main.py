"""노드 실행 공통: Ctrl+C·launch 종료 때 정리 중에 나는 예외를 조용히 처리.

파라미터 오류처럼 노드를 만들 때 나는 예외는 그대로 올려 보내서 무엇이 틀렸는지 보이게 함.
"""
import signal

import rclpy
from rclpy.executors import ExternalShutdownException


def run_node(node_cls, args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = node_cls()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    except Exception:  # noqa: BLE001  끄는 순간 spin 안에서 나는 RCLError(context invalid)는 무시
        if node is None or rclpy.ok():
            raise
    finally:
        # launch의 Ctrl+C는 터미널과 launch가 SIGINT를 두 번 보냄 -> 정리 중에는 더 받지 않게
        try:
            signal.signal(signal.SIGINT, signal.SIG_IGN)
            signal.signal(signal.SIGTERM, signal.SIG_IGN)
            if node is not None:
                node.destroy_node()
        except (Exception, KeyboardInterrupt):  # noqa: BLE001  정리 실패(컨텍스트가 이미 닫힘 등)는 무시
            pass
        rclpy.try_shutdown()
