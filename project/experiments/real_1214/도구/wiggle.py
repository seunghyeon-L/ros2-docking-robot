"""판에 닿은 채 살살 밀면서 좌우로 조금 비비기. 닿음이 3번 연속 오면 바로 멈춤. 사용: python3 wiggle.py [초] [v] [w]"""
import rclpy,sys,time,math
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data as Q
from std_msgs.msg import Float32MultiArray,Bool
from geometry_msgs.msg import Twist
T,V,W=[float(a) for a in (sys.argv[1:]+['4','0.04','0.3'][len(sys.argv)-1:])][:3]
rclpy.init();n=Node('wiggle');p=n.create_publisher(Twist,'/cmd_vel_teleop',10);c=[];s=[];hit=[]
def cb(m):
    c.append(m.data)
    if m.data: hit.append(time.time())
n.create_subscription(Bool,'/dock_contact',cb,Q);n.create_subscription(Float32MultiArray,'/dock/state',lambda m:s.append(list(m.data)),10)
e=time.time()+1
while time.time()<e: rclpy.spin_once(n,timeout_sec=.05)
if not s or s[-1][0]<.5 or s[-1][1]>.06: sys.exit(f'판 앞이 아님: {s[-1][:4] if s else None}')
print('시작 d=%.3f a=%+.1f phi=%+.1f'%tuple(s[-1][1:4]));t0=time.time();nx=0;ok=False;hit.clear()
while time.time()-t0<T:
    rclpy.spin_once(n,timeout_sec=.02);t=time.time()-t0
    if len(c)>=3 and all(c[-3:]): ok=True;break
    if t>=nx: m=Twist();m.linear.x=V;m.angular.z=W*math.copysign(1,math.sin(2*math.pi*.7*t));p.publish(m);nx=t+1/15
for _ in range(6): p.publish(Twist());rclpy.spin_once(n,timeout_sec=.05);time.sleep(.03)
c.clear();e=time.time()+2
while time.time()<e: rclpy.spin_once(n,timeout_sec=.05)
print('닿음!' if ok else '안 닿음',f'{time.time()-t0-2.3:.1f}초, 닿음 표본 {len(hit)}, 멈춘 뒤 2초 닿음 비율 {sum(c)/max(1,len(c)):.2f}, 끝 d={s[-1][1]:.3f} a={s[-1][2]:+.1f} phi={s[-1][3]:+.1f}')
