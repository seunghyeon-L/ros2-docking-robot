import rclpy,time
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data as Q
from std_msgs.msg import Bool
rclpy.init();n=Node('contactwatch');s={'v':None,'t':0,'n':0}
def cb(m):
    s['n']+=1
    if m.data!=s['v']: print(time.strftime('%H:%M:%S'),'닿음' if m.data else '떨어짐',f"(앞 상태 {time.time()-s['t']:.2f}초)" if s['t'] else '',flush=True); s['v']=m.data; s['t']=time.time()
n.create_subscription(Bool,'/dock_contact',cb,Q);t=time.time()
while time.time()-t<240: rclpy.spin_once(n,timeout_sec=.2)
print('끝',s['n'],flush=True)
