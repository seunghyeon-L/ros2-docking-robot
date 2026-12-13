"""도킹 한 번: /dock/enable true -> 기록 -> 닿거나 멈추면 끝. 판 앞(d<0.03)에서 0.8초 안에 안 닿으면
마무리 동작: 컨트롤러를 끄고 살살 밀며(0.04) 살짝 뺐다 다시 밀기를 되풀이, 최대 7.2초. 사용: python3 dockrun.py 이름 [최대초]"""
import rclpy,sys,time,math,numpy as np
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data as Q
from std_msgs.msg import Float32MultiArray,Bool
from nav_msgs.msg import Odometry
from geometry_msgs.msg import Twist
from sensor_msgs.msg import LaserScan
from std_srvs.srv import SetBool
name=sys.argv[1];T=float(sys.argv[2]) if len(sys.argv)>2 else 40
rclpy.init();n=Node('dockrun');L={k:[] for k in('state','odom','cmd','esp','contact','auto')};SC=[];ST=[];t0=time.time();now=lambda:time.time()-t0
yaw=lambda q:math.atan2(2*(q.w*q.z+q.x*q.y),1-2*(q.y*q.y+q.z*q.z))
n.create_subscription(Float32MultiArray,'/dock/state',lambda m:L['state'].append([now(),*m.data[:8]]),10)
n.create_subscription(Float32MultiArray,'/esp32_status',lambda m:L['esp'].append([now(),*m.data[:17]]),Q)
n.create_subscription(Odometry,'/odom',lambda m:L['odom'].append([now(),m.pose.pose.position.x,m.pose.pose.position.y,yaw(m.pose.pose.orientation)]),Q)
n.create_subscription(Twist,'/cmd_vel',lambda m:L['cmd'].append([now(),m.linear.x,m.angular.z]),Q)
n.create_subscription(Twist,'/cmd_vel_auto',lambda m:L['auto'].append([now(),m.linear.x,m.angular.z]),10)
n.create_subscription(Bool,'/dock_contact',lambda m:L['contact'].append([now(),float(m.data)]),Q)
n.create_subscription(LaserScan,'/scan',lambda m:(SC.append(np.array(m.ranges,np.float32)),ST.append(now())),Q)
c=n.create_client(SetBool,'/dock/enable')
if not c.wait_for_service(timeout_sec=5): sys.exit('도킹 프로그램이 없음')
def call(v):
    f=c.call_async(SetBool.Request(data=v)); rclpy.spin_until_future_complete(n,f,timeout_sec=3); r=f.result(); return (r.success,r.message) if r else None
e=time.time()+8
while time.time()<e and not (len(L['state'])>3 and len(L['odom'])>10 and len(L['contact'])>10): rclpy.spin_once(n,timeout_sec=.05)
s0=L['state'][-1] if L['state'] else None
SEARCH=len(sys.argv)>3 and sys.argv[3]=='search'
if not s0 or not L['odom'] or not L['contact']: sys.exit('로봇 정보가 안 옴. 출발 안 함')
if s0[1]<.5 and not SEARCH: sys.exit('충전대가 안 보임. 출발 안 함')
print('출발: 거리 %.3f alpha %+.1f phi %+.1f'%tuple(s0[2:5]) if s0[1]>.5 else '출발: 충전대 안 보임(찾기부터)',flush=True)
pb=n.create_publisher(Twist,'/cmd_vel_teleop',10);near=None;tp=None
def press():
    global tp
    call(False); tp=now(); nx=0; print('마무리 동작 시작 phi=%+.1f'%L['state'][-1][4],flush=True); r='마무리 동작에도 안 닿음'
    while now()-tp<7.2:
        rclpy.spin_once(n,timeout_sec=.02); k=[x[1] for x in L['contact'][-3:]]; t=now()-tp
        if len(k)==3 and min(k)>.5: r='접점 닿음(마무리 동작 %.1f초, %s)'%(t,'미는 중' if t%1.8<1.0 else '빼는 중'); break
        if t>=nx:
            s=L['state'][-1]; phi=s[4] if s[1]>.5 and math.isfinite(s[4]) else 0.; m=Twist(); fw=t%1.8<1.0; m.linear.x=.04 if fw else -.03; m.angular.z=0.; pb.publish(m); nx=t+1/15
    for _ in range(6): pb.publish(Twist()); rclpy.spin_once(n,timeout_sec=.05); time.sleep(.03)
    return r
ts=now(); r=call(True); print('켜기',r,flush=True)
why='시간 끝'
try:
    if not r or not r[0]: why='켜기 거절'
    else:
        lp=0
        while now()-ts<T:
            rclpy.spin_once(n,timeout_sec=.05)
            k=[x[1] for x in L['contact'][-3:]]
            if len(k)==3 and min(k)>.5: why='접점 닿음'; break
            s=L['state'][-1] if L['state'] else None
            near=(near or now()) if s and s[1]>.5 and s[2]<.03 else None
            if near and now()-near>.8: why=press(); break
            if L['auto'] and now()-L['auto'][-1][0]>.8 and now()-ts>1.5: why='컨트롤러가 멈춤'; break
            if now()-lp>1 and L['state']:
                lp=now(); s=L['state'][-1]; cm=L['cmd'][-1] if L['cmd'] else [0,0,0]; print('%5.1f초 d=%.3f a=%+.1f phi=%+.1f v=%.3f w=%+.2f'%(now()-ts,s[2],s[3],s[4],cm[1],cm[2]),flush=True)
finally:
    te=now(); call(False); [pb.publish(Twist()) for _ in range(3)]
    e=time.time()+2
    while time.time()<e: rclpy.spin_once(n,timeout_sec=.05)
    k=[x[1] for x in L['contact'] if x[0]>te+.3]; print(f'멈춘 뒤 접점 유지 {100*sum(k)/max(1,len(k)):.0f}% ({len(k)}번 중)',flush=True)
    o=np.array(L['odom']); s=L['state'][-1] if L['state'] else [0]*9; i=np.searchsorted(o[:,0],ts)
    print(f'결과: {why}, {te-ts:.1f}초, 움직인 거리 {np.hypot(np.diff(o[i:,1]),np.diff(o[i:,2])).sum():.3f}m, 끝 d={s[2]:.3f} alpha={s[3]:+.1f} phi={s[4]:+.1f} y={s[6]:+.3f}, 접점 {L["contact"][-1][1] if L["contact"] else None}, ESP {[round(v,3) for v in L["esp"][-1][1:]] if L["esp"] else None}',flush=True)
    k=min(map(len,SC)) if SC else 0
    np.savez_compressed(f'/home/robot/runs/{name}.npz',t_on=ts,t_press=-1. if tp is None else tp,t_end=te,why=why,scan=np.stack([x[:k] for x in SC]) if SC else np.zeros(0),scan_t=np.array(ST),**{a:np.array(b,float) for a,b in L.items()})
