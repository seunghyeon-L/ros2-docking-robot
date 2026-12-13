import rclpy,sys,time,numpy as np
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data as Q
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Float32MultiArray
rclpy.init();n=Node('scansave');R=[];S=[];M=[]
n.create_subscription(LaserScan,'/scan',lambda m:(R.append(np.array(m.ranges,np.float32)),M.append((m.angle_min,m.angle_increment))),Q)
n.create_subscription(Float32MultiArray,'/dock/state',lambda m:S.append(list(m.data)),10)
t=time.time()
while time.time()-t<4: rclpy.spin_once(n,timeout_sec=.1)
k=min(map(len,R));np.savez_compressed(sys.argv[1],ranges=np.stack([r[:k] for r in R]),angle=np.array(M[0]),state=np.array(S,np.float32))
print(len(R),k,M[0],len(S))
