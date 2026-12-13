import rclpy,sys,time,numpy as np
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data as Q
from std_msgs.msg import Float32MultiArray,Bool
from nav_msgs.msg import Odometry
T=float(sys.argv[1]) if len(sys.argv)>1 else 10
rclpy.init();n=Node('dockstat');S=[];E=[];O=[];C=[]
n.create_subscription(Float32MultiArray,'/dock/state',lambda m:S.append(list(m.data)),10)
n.create_subscription(Float32MultiArray,'/esp32_status',lambda m:E.append(list(m.data)),Q)
n.create_subscription(Odometry,'/odom',lambda m:O.append((m.pose.pose.position.x,m.pose.pose.position.y)),Q)
n.create_subscription(Bool,'/dock_contact',lambda m:C.append(m.data),Q)
t=time.time()
while time.time()-t<T: rclpy.spin_once(n,timeout_sec=.1)
a=np.array([s for s in S if s[0]>0.5]);print(f'state {len(S)}개 중 찾음 {len(a)}, 이번 스캔에서 직접 봄 {int(np.isfinite(a[:,7]).sum()) if len(a) else 0}')
if len(a):
  for i,k in ((1,'d[m]'),(2,'alpha'),(3,'phi'),(4,'x'),(5,'y')): print(k,f'평균 {a[:,i].mean():.3f} 최소 {a[:,i].min():.3f} 최대 {a[:,i].max():.3f}')
print('esp32',len(E),'odom',len(O),'contact',len(C),(C[-1] if C else None))
if E: print([round(v,3) for v in E[-1]])
