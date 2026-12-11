"""노드 실행 공통: Ctrl+C·launch 종료 때 정리 중에 나는 예외를 조용히 처리.

파라미터 오류처럼 노드를 만들 때 나는 예외는 그대로 올려 보내서 무엇이 틀렸는지 보이게 함.
"""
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
    finally:
        if node is not None:
            try:
                node.destroy_node()
            except Exception:  # noqa: BLE001  종료 중 정리 실패(컨텍스트가 이미 닫힘 등)는 무시
                pass
        rclpy.try_shutdown()
