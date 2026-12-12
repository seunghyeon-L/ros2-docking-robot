/* 로봇이 움직이는 전체 그림. 단위 mm. 근거: README 1·2·4장, 주말_런북.md 0장.
   GUIDE.kit은 이 장과 A0_lidar, B0_docking이 같이 쓰는 부품·로봇·충전대 모형(이 파일이 먼저 읽혀야 함).
   크기는 robot_3d/index.html(±5mm 근삿값)과 learning/dock_config.py. 모양은 단순화했다.
   로봇: 원점 = 바퀴축 가운데의 바닥, 앞 = +x, 왼쪽 = -z.  충전대: 원점 = 접점판 가운데의 바닥, 입구 = +x. */
/* 이름표 when에 쓰는 시간 조건: 주기 T초마다 a초부터 b초 전까지 보임 */
GUIDE.on=(T,a,b)=>t=>t%T>=a&&t%T<b;
GUIDE.kit=c=>{
  const b=(g,w,h,d,col,x,y,z,o)=>c.box(w,h,d,col,[x,y+h/2,z],{parent:g,...o});            // y = 밑면 높이
  const cy=(g,r,h,col,x,y,z,o)=>c.cyl(r,h,col,[x,y,z],{parent:g,...o});                    // y = 가운데 높이
  const K={
    lidar(g){b(g,55.6,16,55.6,0x2f3338,0,0,0);const h=c.group(undefined,[0,0,0],{parent:g});cy(h,27,25.3,0x1d1f23,0,28.6,0,{seg:40});cy(h,27.4,7,0x8f2327,0,28,0,{seg:40,rough:.2});
      cy(h,21,1.6,0x3a3f45,0,41.6,0,{seg:40});b(h,17,1,3.4,0xf4f6f7,10,42.2,0);return h;},    // 돌려주는 것 = 도는 머리
    pi(g){b(g,85,1.6,56,0x2a8a48,0,4,0);b(g,40,9,40,0x3a3f45,-4,5.6,3);cy(g,14,2.4,0x23262a,-4,15.8,3,{seg:32});cy(g,4,3,0x9aa3aa,-4,16.4,3);
      [[-35.5,16,19],[-35.5,16,1],[-33.5,13.5,-17]].forEach(([x,h,z])=>b(g,18,h,15,0xcfd5da,x,5.6,z,{metal:.6}));b(g,51,8.5,5,0x17191c,6,5.6,-24.5);b(g,9,3.2,7,0xcfd5da,31,5.6,25.5,{metal:.6});},
    esp(g){b(g,78,1.6,52.5,0x2b4da6,0,3,0);[-22,22].forEach(z=>{b(g,74,9,8,0x35ad63,0,4.6,z);for(let i=0;i<14;i++)cy(g,1.5,.6,0xdfe5e8,-33.8+i*5.2,13.8,z,{metal:.7,seg:12});});
      [-11,11].forEach(z=>b(g,50,8.5,2.5,0x17191c,0,4.6,z));b(g,54.4,1.6,27.9,0x24272b,0,13.1,0);b(g,24,3,18,0xcfd5da,-12,14.7,0,{metal:.65});b(g,6,3,8,0xcfd5da,25.5,14.7,0,{metal:.65});},
    tb(g){[-9,9].forEach(x=>b(g,2.5,8,20,0x17191c,x,0,0));b(g,21,1.6,21,0xd03138,0,8,0);b(g,8,1.4,6,0x17191c,0,9.6,0);[-9,9].forEach(x=>{for(let i=0;i<8;i++)cy(g,.7,1.6,0xe3c060,x,10.4,-8.8+i*2.5,{metal:.6,seg:10});});},
    wheel(g,s){cy(g,32.5,26,0x26282b,0,0,0,{axis:'z',seg:44,rough:.95});cy(g,21,27,0xf2c200,0,0,0,{axis:'z',seg:40});cy(g,6,28.4,0xb98f00,0,0,0,{axis:'z'});
      for(let i=0;i<5;i++)cy(g,4,27.8,0x6b5600,13.5*Math.cos(i*1.2566),13.5*Math.sin(i*1.2566),0,{axis:'z',seg:16});},
    motor(g){b(g,36,22.5,19,0x3a3e44,-7,21.2,0);cy(g,10,30,0xcfd5da,-40,32.5,0,{axis:'x',metal:.6});b(g,18,22,19,0x2b2f34,-64,21.5,0);b(g,4,7,13,0xf4f4f1,-75,29,0);},   // 바퀴축이 x=0
    battery(g){[-19,0,19].forEach(z=>cy(g,9.4,66,0x2f6f9f,0,9.4,z,{axis:'x'}));b(g,44,.6,40,0xf1f3f4,0,18.9,0);b(g,5,19,57,0x2b2f34,-35.5,0,0);},
    xl(g){b(g,60,1.6,38,0x2360bd,0,3,0);[-12,11].forEach(x=>{for(let f=0;f<4;f++)b(g,2,24,13,0x2b2f34,x-6+f*4,4.6,-12);b(g,17,4,13,0x2b2f34,x,4.6,-12);});cy(g,9,8,0xb87333,0,9,8,{metal:.3});[-26,26].forEach(x=>b(g,8,9,16,0x3c8ce0,x,4.6,3));},
    dfr(g){b(g,46,14,28,0x24272b,0,0,0);b(g,30,.5,17,0xf1f3f4,0,14,0);},
    sw(g){b(g,15,14,21,0x24272b,0,0,0);b(g,11,5,17,0xb8302c,0,13,0,{rot:[.16,0,0]});},
    fuse(g){cy(g,5,45,0xf2f0ea,0,6,0,{axis:'x'});cy(g,5.3,5,0xc9ced3,0,6,0,{axis:'x'});},
    plate(g,y){c.prism([[-131.5,-40],[-122,-50],[27,-50],[35,-72],[51,-75],[66,-68],[77,-48],[82,-22],[83,0],[82,22],[77,48],[66,68],[51,75],[35,72],[27,50],[-122,50],[-131.5,40]],3,0xcfa25a,[0,y-3,0],{parent:g,opacity:.78,rough:.6});},
    /* 로봇 한 대. tag를 주면 부품마다 이름이 붙어(tag+lidar 등) 따로 켜고 끌 수 있다. lift = 위층을, mid = 아래층 판과 그 위 부품을 띄우는 높이(속을 보여 줄 때) */
    robot(name,o={}){
      const G=c.group(name,o.pos||[0,0,0],{rot:o.rot}),u=o.lift||0,m=o.mid||0,s=(n,x,y,z)=>c.group(o.tag?o.tag+n:undefined,[x,y,z],{parent:G});
      const low=s('plates',0,0,0),cas=s('caster',0,0,0);K.plate(low,47+m);K.plate(s('top',0,0,0),110+u);[[47,46],[47,-46],[-107,46],[-107,-46]].forEach(([x,z])=>cy(low,3.2,60,0xcaa640,x,77+m,z,{metal:.6,seg:6}));
      b(cas,26,18,20,0xb9c0c6,-119,24,0,{metal:.4});cy(cas,12.5,11,0xeeeeea,-122,12.5,0,{axis:'z'});
      const wheels=[-1,1].map(q=>{K.motor(s('motor',0,0,q*40.5));const w=s('wheel',0,32.5,q*62.5);K.wheel(w);return w;});
      K.battery(s('battery',-37,24,0));K.esp(s('esp',22,47+m,0));K.tb(s('tb',-33,47+m,32));K.xl(s('xl',-45,47+m,-29));K.dfr(s('dfr',-84,47+m,30));
      const ct=s('contact',0,m,0);b(ct,37,30,40,0xf0ddb0,101.5,47,0,{rough:.9});[-8,8].forEach(z=>b(ct,.8,30,5,0xc0641f,120,47,z,{metal:.5}));b(ct,30,4,40,0xe0cb98,68,47,0);
      const head=K.lidar(s('lidar',0,110+u,0));K.pi(s('pi',-72,110+u,0));K.sw(s('switch',-122,110+u,-38));
      return {G,wheels,head};
    },
    /* 잘린 V자 충전대: 뒤 판 80mm, 날개 200mm, 축에서 60도씩, 높이 200mm */
    dock(name,o={}){const G=c.group(name,o.pos||[0,0,0],{rot:o.rot,parent:o.parent}),op=o.opacity?{opacity:o.opacity}:{},col=o.color||0xeed49a;
      b(G,5,200,80,col,-2.5,0,0,{rough:.95,...op});[-1,1].forEach(q=>b(G,200,200,5,col,47.8,0,q*127.9,{rough:.95,rot:[0,-q*Math.PI/3,0],...op}));
      if(!o.plain)[-19,19].forEach(z=>b(G,1,80,35,0xc0641f,.4,20,z,{metal:.5}));return G;},
    shadow(g,w,d,y=.6){const m=c.cyl(1,.2,0x2a343c,[0,y,0],{parent:g,opacity:.13,seg:40});m.scale.set(w/2,1,d/2);return m;},
    glow(name,k,hex=0xe8680f){(c.parts[name]||[]).forEach(m=>m.traverse(q=>{if(q.material&&q.material.emissive){q.material.emissive.setHex(hex);q.material.emissiveIntensity=k;}}));},
    bump:(k,a,e,f=.25)=>c.ease(k,a,a+f)-c.ease(k,e-f,e),                                     // a에서 켜지고 e에서 꺼짐
    along(name,k,list){const m=c.P(name),cv=list[0];m.visible=k>0&&k<1;m.position.copy(cv.getPointAt(Math.min(1,Math.max(0,k))));},
    /* 여기부터 A0·B0의 바닥 장면용: 충전대가 원점, 입구가 +z, 로봇 회전각 th는 rotation.y(pi/2면 충전대를 똑바로 봄) */
    dockSegs:[[-213.2,100,-40,0,'wl'],[-40,0,40,0,'pl'],[40,0,213.2,100,'wr']],
    scan(x,z,th,segs,n=240){return [...Array(n)].map((_,i)=>{const a=i/n*2*Math.PI-Math.PI,dx=Math.cos(th+a),dz=-Math.sin(th+a);let r=1e9,id=null;   // 선분과 광선이 만나는 가장 가까운 점
      segs.forEach(([x1,z1,x2,z2,q])=>{const ex=x2-x1,ez=z2-z1,D=dx*ez-dz*ex;if(Math.abs(D)<1e-9)return;const s=((x1-x)*ez-(z1-z)*ex)/D,u=((x1-x)*dz-(z1-z)*dx)/D;if(s>0&&u>=0&&u<=1&&s<r){r=s;id=q;}});
      return {a,r,id,x:x+dx*r,z:z+dz*r};}).filter(q=>q.id);},
    dots(name,pts,r,color,y=138){const g=c.group(name),geo=new c.T.SphereGeometry(r,8,6),m=c.mat(color,{rough:.5});return pts.map(q=>{const d=new c.T.Mesh(geo,m);d.position.set(q.x,y,q.z);d.q=q;g.add(d);return d;});},
    bar(name,w,h,color,o={}){return c.box(1,h,w,color,[0,0,0],{name,...o});},
    setBar(m,a,e,y){const dx=e[0]-a[0],dz=e[1]-a[1];m.position.set((a[0]+e[0])/2,y,(a[1]+e[1])/2);m.rotation.y=Math.atan2(-dz,dx);m.scale.x=Math.max(.01,Math.hypot(dx,dz));}
  };
  return K;
};

GUIDE.add({id:'overview',title:'로봇이 움직이는 전체 그림',guide:'README 1·2장',
cam:[0,430,345,0,0,14],
base:['mat','f_lidar','f_pi','f_esp','f_tb','f_motor','f_wheel','s_lp','s_pe','s_et','s_tm','s_me'],
build(c){
  const K=GUIDE.kit(c),o=c.o={K},W=c.wire,f=(n,x,z,k=1)=>{const g=c.group('f_'+n,[x,0,z]);g.scale.setScalar(k);return g;};
  // 1) 층을 벌린 로봇
  const M=62;o.bot=K.robot(undefined,{tag:'r_',lift:150,mid:M});
  c.cyl(1,.2,0x2a343c,[-20,.3,0],{name:'r_floor',opacity:.12,seg:40}).scale.set(140,1,95);
  // 오늘 할 일 표시용 선 (로봇 위)
  [-1,1].forEach(q=>W([[-75,33,q*41],[-96,44,q*54],[-92,86,q*62],[-60,M+66,q*56],[-42,M+60,q*(q>0?38:22)+(q>0?0:46)]],2.6,0x2f9d5c,{name:'r_mcable'}));
  W([[-24,M+58,28],[-14,M+78,36],[-2,M+74,32],[8,M+62,23]],2.2,0xe0a800,{name:'r_wires'});W([[-24,M+58,38],[-8,M+88,46],[14,M+78,36],[22,M+62,23]],2.2,0x3c78c8,{name:'r_wires'});
  K.dock('r_dock',{pos:[315,0,0],rot:[0,Math.PI,0]});c.cyl(1,.2,0x2a343c,[290,.3,0],{name:'r_dock',opacity:.12,seg:40}).scale.set(110,1,235);
  // 2) 작업대에 펼친 부품: 신호 고리
  c.box(430,3,330,0xf8f9f9,[0,-1.6,10],{name:'mat',rough:1});
  o.head=K.lidar(f('lidar',-140,-85));K.pi(f('pi',-5,-95,1.15));K.esp(f('esp',130,-40,1.1));K.tb(f('tb',125,78,1.7));
  o.fw=[60,118].map(z=>{const m=f('motor',-30,z,.95);m.rotation.y=Math.PI;K.motor(m);const w=f('wheel',-30,z+(z<90?-17:17),.95);w.position.y=31;K.wheel(w);return w;});
  W([[-110,9,-85],[-90,9,-96],[-70,10,-82],[-50,12,-78]],2.6,0x3a4149,{name:'s_lp'});
  W([[-50,12,-98],[-72,24,-122],[-20,16,-146],[90,10,-140],[178,14,-90],[180,18,-45],[160,17,-40]],2.6,0x3a4149,{name:'s_pe'});
  W([[130,14,-14],[134,20,14],[126,22,44],[125,18,60]],2.4,0xd9a400,{name:'s_et'});
  [[60,62],[118,96]].forEach(([z,y])=>W([[108,16,y-8+(z>90?-6:0)],[84,20,z],[60,24,z],[44,31,z]],2.4,0xc24a2c,{name:'s_tm'}));
  [[60,-6],[118,0]].forEach(([z,q])=>W([[42,36,z-5],[62,52,z-32],[84,44,z-70+q],[100,16,-18+q*.2]],1.9,0x2f9d5c,{name:'s_me'}));
  W([[-72,4,88],[-128,4,78],[-160,4,20],[-150,4,-40]],2.2,0x8c99a5,{name:'s_world'});c.arrow([-153,4,-22],[-146,4,-52],0x8c99a5,{r:3,name:'s_world'});
  ['p1','p2','p3','p4','p5','p4b','p5b','p6'].forEach(n=>c.sphere(n==='p6'?6:7,n[1]==='5'?0x18a957:0xff6a00,[0,0,0],{name:n,rough:.4}));
  // 3) 박자 비교
  K.pi(f('piT',-150,-62,1));K.esp(f('espT',-150,62,1));
  const X0=-78,LEN=262;o.X=s=>X0+LEN*s/.2;
  [[-62,0xdfe8f5],[62,0xdff2e6]].forEach(([z,col])=>c.box(LEN+14,3,54,col,[X0+LEN/2,1,z],{name:'rail',rough:1}));
  o.bp=[.0333,.1,.1667].map(s=>c.box(17,30,30,0x2f6fd0,[o.X(s),2.5,-62],{name:'beat'}));o.bl=c.box(17,30,30,0xe0572b,[o.X(.145),2.5,-62],{name:'beat'});
  o.be=[...Array(20)].map((_,i)=>c.box(5,20,30,0x23985a,[o.X(.005+i*.01),2.5,62],{name:'beat'}));
  c.box(2.4,36,200,0x1c232b,[X0,18,0],{name:'cursor',opacity:.75});
  // 4) Pi가 조용해질 때
  c.box(128,4,18,0xc3cbd1,[-146,2,6],{name:'bar',rough:1});c.box(120,8,12,0xe0480a,[-146,4,6],{name:'barfill'});
  // 5) 전기 길
  const g=(n,x,z,k=1)=>{const q=c.group('e_'+n,[x,0,z]);q.scale.setScalar(k);return q;};
  K.battery(g('bat',-178,0));K.fuse(g('fuse',-112,0));K.sw(g('sw',-68,0,1.1));K.xl(g('xl',-5,74));K.tb(g('tb',72,74,1.5));const em=g('motor',172,74,.85);K.motor(em);
  o.ew=g('wheel',172,96,.85);o.ew.position.y=28;K.wheel(o.ew);K.dfr(g('dfr',-5,-74));K.pi(g('pi',92,-82,.95));o.eh=K.lidar(g('lidar',182,-118,.85));K.esp(g('esp',182,-34,.75));
  const red=0xd0312d,org=0xf08a1c,blu=0x2f6fd0;
  W([[-143,10,0],[-134,8,0]],2.6,red,{name:'e_main'});W([[-90,6,0],[-78,7,0]],2.6,red,{name:'e_main'});
  W([[-60,7,0],[-48,7,4],[-46,7,60],[-34,9,76]],2.6,red,{name:'e_inM'});W([[-60,7,0],[-48,7,-4],[-46,7,-60],[-28,8,-74]],2.6,red,{name:'e_inP'});
  W([[24,9,76],[40,12,76],[56,14,74]],3.2,org,{name:'e_mot'});W([[88,14,74],[98,18,74],[108,26,74]],3.2,org,{name:'e_mot'});
  W([[18,8,-74],[34,12,-62],[60,8,-44],[96,8,-44],[121,9,-58]],2.8,blu,{name:'e_5v'});W([[52,13,-100],[70,20,-134],[120,14,-140],[158,9,-122]],2.2,blu,{name:'e_usb'});W([[52,13,-78],[40,26,-40],[110,10,-18],[154,9,-30]],2.2,blu,{name:'e_usb'});
  o.fm=c.flow(['e_inM','e_mot'],0xffb000,{n:9,r:4.4,name:'e_flow'});o.fp=c.flow(['e_inP','e_5v'],0x58b0ff,{n:8,r:4,name:'e_flow'});
  // 7) 바닥 위: 오늘과 내일
  c.box(1300,4,1250,0xf4f5f4,[0,-2,560],{name:'z_floor',rough:1});c.box(1300,240,12,0xb9c6d0,[0,120,-60],{name:'z_floor',rough:1});
  K.dock('z_dock',{rot:[0,-Math.PI/2,0]});
  const P=o.path=[[-200,760],[-190,690],[-160,610],[-115,520],[-70,430],[-35,340],[-12,250],[-3,180],[0,121]].map(([x,z])=>[x,3,z]);
  W(P,5,0x2f6fd0,{name:'z_path'});c.arrow([0,4,200],[0,4,132],0x2f6fd0,{r:6,name:'z_path'});
  o.zb=K.robot('z_bot',{pos:[-200,0,760]});K.shadow(o.zb.G,250,170);
  o.zg=c.group('z_ghost',[0,0,0]);c.box(190,60,150,0x2f6fd0,[-24,78,0],{parent:o.zg,opacity:.3});c.box(38,30,40,0x2f6fd0,[101,62,0],{parent:o.zg,opacity:.3});c.cyl(27,26,0x2f6fd0,[0,138,0],{parent:o.zg,opacity:.3});
},
steps:[
 {title:'부품과 맡은 일',do:['위층을 들어 올려 속을 보여 준 그림이에요. 부품마다 **맡은 일이 하나**씩 있어요.'],
  table:[['산 부품','맡은 일'],['RPLIDAR C1 (라이다)','**본다.** 둘레의 거리를 재요'],['Raspberry Pi 5','**판단한다.** 얼마나 앞으로, 얼마나 돌지 정해요'],['ESP32 DevKitC','**제때 조종한다.** 두 바퀴 속도를 맞춰요'],['TB6612FNG 모터 드라이버','ESP32의 약한 신호를 모터용 센 전기로 바꿔요'],['홀 엔코더 TT 모터 2개','**움직이고 느낀다.** 엔코더가 바퀴가 돈 만큼을 세요'],['10.8V 배터리팩','모든 부품에 전기를 줘요'],['앞쪽 동테이프 접점','충전대에 **닿았는지** 알려요']],
  why:'일을 나누면 고장 난 곳을 찾기 쉬워요. "못 본 건지, 판단이 틀린 건지, 바퀴가 안 돈 건지"를 따로 볼 수 있어요.',
  cam:[300,350,400,-18,138,0],show:['r_plates','r_top','r_caster','r_motor','r_wheel','r_battery','r_esp','r_tb','r_xl','r_dfr','r_contact','r_lidar','r_pi','r_switch','r_floor'],
  anim(t,c){c.o.bot.head.rotation.y=t*4;},
  labels:[{at:[0,296,0],text:'라이다',off:[66,-26]},{at:[-76,276,0],text:'Raspberry Pi 5',off:[-40,-40]},{at:[44,124,6],text:'ESP32',off:[60,-44]},{at:[-33,118,36],text:'TB6612',off:[-82,-40]},{at:[-50,43,14],text:'배터리',off:[-84,4]},{at:[0,40,74],text:'모터+엔코더',off:[-72,44]},{at:[121,124,10],text:'접점',off:[30,44]}]},
 {title:'보고, 판단하고, 움직이고, 느끼기',do:['**라이다**가 둘레의 거리를 재서 Pi에 보내요.','**Pi**가 "앞으로 얼마, 돌기 얼마"를 정해 ESP32에 보내요. 이 명령을 **속도 명령**이라고 해요.','**ESP32**가 두 바퀴의 속도로 바꾸고, **TB6612**가 모터를 돌려요.','**엔코더**(모터에 붙은 회전 세는 센서)가 실제로 돈 만큼을 ESP32에 돌려줘요.'],
  why:'로봇이 움직이면 라이다가 보는 장면이 바뀌고, 다시 1번부터예요. 한 번 보고 끝까지 가는 게 아니라 **계속 고쳐 가며** 가기 때문에 출발 자리가 조금 달라도 붙을 수 있어요.',
  add:['s_world','p1','p2','p3','p4','p5','p4b','p5b','p6'],
  anim(t,c){const o=c.o,K=o.K,k=c.loop(t,11),q=(a,e)=>(k-a)/(e-a),cv=(n,i=0)=>[c.parts[n][i].userData.curve];
   o.head.rotation.y=t*6;K.glow('f_lidar',.5*K.bump(k,0,1.2));K.along('p1',q(1,2.2),cv('s_lp'));K.glow('f_pi',.5*K.bump(k,2.2,3.4));K.along('p2',q(3.2,4.8),cv('s_pe'));
   K.glow('f_esp',.5*(K.bump(k,4.8,5.8)+K.bump(k,8.7,9.7)));K.along('p3',q(5.6,6.4),cv('s_et'));K.glow('f_tb',.5*K.bump(k,6.4,7.1));
   K.along('p4',q(6.9,7.7),cv('s_tm',0));K.along('p4b',q(6.9,7.7),cv('s_tm',1));K.along('p5',q(7.8,8.8),cv('s_me',0));K.along('p5b',q(7.8,8.8),cv('s_me',1));
   K.along('p6',q(8.9,10.6),cv('s_world'));const turn=3*(Math.floor(t/11)*2.6+c.ease(k,7.4,10)*2.6);o.fw.forEach(w=>w.rotation.z=-turn);},
  labels:[{at:[-140,44,-85],text:'① 라이다: 본다',tone:'act',off:[20,-52]},{at:[0,22,-95],text:'② Pi: 판단',tone:'act',off:[26,-62]},{at:[158,20,-34],text:'③ ESP32',tone:'act',off:[-4,50]},{at:[125,24,78],text:'TB6612',off:[0,46]},{at:[-30,24,148],text:'모터',off:[-58,30]},{at:[70,52,18],text:'④ 엔코더',tone:'ok',off:[-62,-12]},{at:[-158,4,30],text:'장면이 바뀜',off:[34,36]}],
  quiz:{q:'엔코더가 왜 필요한가요? 모터에 전기만 주면 돌지 않나요?',a:'같은 전기를 줘도 배터리 상태나 바닥에 따라 바퀴가 도는 속도가 달라요. 엔코더로 실제 속도를 재야 ESP32가 모자라면 더 주고 넘치면 줄일 수 있어요. 이렇게 결과를 보고 다시 고치는 것을 **되먹임 제어**라고 해요.'}},
 {title:'왜 컴퓨터가 두 대인가요',do:['검은 막대가 **0.2초**를 아주 느리게 지나가요. 막대가 지날 때 튀어나오는 것이 "일 한 번"이에요.','두 번째로 지나갈 때는 Pi의 일 하나가 **늦게**(주황) 나와요. 이때도 ESP32는 박자를 지켜요.'],
  table:[['','Raspberry Pi 5','ESP32'],['하는 일','라이다 읽기, 충전대 찾기, 판단','바퀴 속도 맞추기'],['얼마나 자주','1초에 약 10~15번','1초에 **100번**'],['약점','가끔 수십 ms 멈칫','무거운 계산은 못 함']],
  why:'Pi에는 컴퓨터용 운영체제 **리눅스**가 들어 있어요. 여러 일을 나눠 하느라 정해진 순간을 꼭 지켜 주지는 않아요. 모터는 박자가 어긋나면 덜컥거려요. 그래서 생각은 Pi, 박자는 ESP32가 맡아요.',
  cam:[0,400,345,-4,0,2],show:['mat','f_piT','f_espT','rail','beat','cursor'],
  anim(t,c){const o=c.o,k=c.loop(t,11),late=k>=5.5,s=.2*Math.min(1,(late?k-5.5:k)/4.4),pop=(m,at,h)=>{const u=c.ease(s,at,at+.004);m.visible=u>0;m.scale.y=Math.max(.01,u);m.position.y=2.5+h/2*u;};
   c.P('cursor').position.x=o.X(s);o.be.forEach((m,i)=>pop(m,.005+i*.01,20));o.bp.forEach((m,i)=>pop(m,late&&i===1?9:[.0333,.1,.1667][i],30));pop(o.bl,late?.145:9,30);},
  labels:[{at:[-150,22,-62],text:'Pi: 생각',tone:'act',off:[10,-62]},{at:[-150,22,62],text:'ESP32: 박자',tone:'ok',off:[16,76]},{at:[53,4,-88],text:'0.2초에 약 3번',off:[20,-66]},{at:[53,4,92],text:'0.2초에 20번',off:[10,42]}],
  quiz:{q:'Raspberry Pi 하나로 다 하면 안 되나요?',a:'돌릴 수는 있지만 위험해요. Pi의 리눅스는 가끔 수십 ms씩 멈칫하는데, 그동안 바퀴는 마지막 명령대로 계속 돌아요. 그래서 바퀴는 ESP32가 1초에 100번씩 따로 챙기고, Pi가 멈추면 ESP32가 세워요.'}},
 {title:'Pi가 조용해지면 ESP32가 세워요',do:['평소에는 Pi의 속도 명령(주황 점)이 쉬지 않고 와요.','명령이 끊기면 ESP32가 시간을 재요. **0.2초**가 차면 바퀴를 세워요.','Pi의 프로그램이 멈추거나 꺼져도 ESP32는 따로 돌고 있어서 세울 수 있어요.'],
  why:'이게 없으면 Pi 프로그램이 멈춘 순간의 명령대로 로봇이 계속 달려서 벽이나 사람에게 가요. 이렇게 지켜보다가 세우는 장치를 **워치독(감시 장치)**이라고 해요. 평소에 끌 때 로커 스위치가 마지막인 건 Pi 때문이에요. 먼저 끄면 배터리로 켠 Pi의 전기가 갑자기 끊겨 microSD가 망가질 수 있어요.',
  warn:'코드와 컴퓨터 시험으로만 확인했고 **실물로는 아직 안 재 봤어요.** 0.2초에 멈추기 시작해서 모터 전기가 0이 되기까지 최대 0.2초가 더 걸려요. ESP32는 Pi의 USB에서 전기를 받아서, 케이블이 빠지면 ESP32도 꺼져요. 그때도 바퀴가 서는지는 미확인이에요.',
  table:[['언제','이렇게'],['지금 당장 세울 때','**로커 스위치**(전원 스위치). 배터리로 켠 Pi도 같이 꺼지니 비상일 때만'],['평소에 끌 때','`stop` → 켠 창들 Ctrl+C → **Pi 전원 버튼, 빨간 불 확인** → 마지막에 로커 스위치']],
  cam:[0,430,345,0,0,14],show:['mat','f_pi','f_esp','f_tb','f_motor','f_wheel','s_pe','s_et','s_tm','bar','barfill','p1','p2','p3','p4'],
  anim(t,c){const o=c.o,K=o.K,k=c.loop(t,11),cut=3.4,w=c.parts.s_pe[0].userData.curve;
   ['p1','p2','p3','p4'].forEach((n,i)=>{const born=i*.85-1.7+Math.floor((k-(i*.85-1.7))/3.4)*3.4,u=(k-born)/1.7;c.P(n).visible=false;if(born<cut-.2&&u>0&&u<1)K.along(n,u,[w]);});
   const dead=c.ease(k,cut,cut+.3)*(1-c.ease(k,10.4,10.9));c.fade('f_pi',1-.72*dead);
   const f=Math.min(1,Math.max(0,(k-4.8)/2.4)),m=c.P('barfill');m.visible=f>0&&k<10.4;m.scale.x=Math.max(.01,f);m.position.x=-206+60*f;K.glow('f_esp',f>=1&&k<8.6?.5:0);
   const a=7.2,e=8.4,ang=x=>x<a?x:x<e?a+(x-a)-(x-a)**2/(2*(e-a)):a+(e-a)/2;o.fw.forEach(q=>q.rotation.z=-3*(ang(k)+Math.floor(t/11)*ang(11)));},
  labels:[{at:[-5,22,-95],text:'Pi가 조용해요',tone:'bad',off:[0,-58],when:GUIDE.on(11,3.6,10.6)},{at:[-32,62,60],text:'바퀴 멈춤',tone:'ok',off:[-104,52],when:GUIDE.on(11,8.4,10.4)},{at:[-146,6,2],text:'끊긴 시간: 0.2초까지',tone:'act',off:[18,-36]},{at:[158,20,-34],text:'ESP32',off:[-4,50]},{at:[125,24,78],text:'TB6612',off:[0,46]}]},
 {title:'전기 길은 두 갈래예요',do:['배터리 전기가 **퓨즈 → 전원 스위치**를 지나 둘로 갈라져요. 퓨즈는 전기가 너무 많이 흐르면 끊어지는 안전장치예요.','**모터 길:** XL4016이 6V로 낮춰 TB6612와 모터로 보내요.','**두뇌 길:** DFR0884가 5V로 낮춰 Pi로 보내요. 라이다와 ESP32는 Pi의 USB에서 전기를 받아요.','그림에는 + 선만 그렸어요. − 선(GND)은 **모두 이어져** 있어요. 기준이 같아야 ESP32와 TB6612가 서로 신호를 알아들어요.'],
  why:'모터는 출발하거나 방향을 바꿀 때 전기를 확 끌어가요. 같은 길을 쓰면 그 순간 전압이 푹 꺼져서 Pi가 꺼질 수 있어요. 필요한 전압도 6V와 5V로 달라요.',
  cam:[0,430,345,2,0,0],show:['mat','e_bat','e_fuse','e_sw','e_xl','e_tb','e_motor','e_wheel','e_dfr','e_pi','e_lidar','e_esp','e_main','e_inM','e_inP','e_mot','e_5v','e_usb','e_flow'],
  anim(t,c){const o=c.o,n=Math.floor(t/5),k=c.loop(t,5),run=c.ease(k,1.2,1.8)-c.ease(k,4.2,4.8),S=x=>x<1.2?0:x<4.8?(x-1.2)*1.06:3.82,s=n*3.82+S(k);
   o.fm.userData.set(s*.34+.001,1);o.fp.userData.set(t*.16,1);o.eh.rotation.y=t*6;o.ew.rotation.z=-s*3;c.parts.e_mot.forEach(m=>m.material.color.setRGB(.86,.25+.1*(1-run),.02));},
  labels:[{at:[-178,20,0],text:'배터리',off:[8,-44]},{at:[-112,10,0],text:'퓨즈',off:[-12,44]},{at:[-68,18,0],text:'스위치',off:[6,-46]},{at:[-5,8,92],text:'XL4016: 6V',tone:'act',off:[-20,44]},{at:[172,8,108],text:'모터',off:[-10,28]},{at:[-5,16,-74],text:'DFR0884: 5V',tone:'ok',off:[-38,-52]},{at:[92,20,-82],text:'Pi',off:[-6,-50]}],
  quiz:{q:'배터리 하나인데 전원을 왜 둘로 나눴나요?',a:'모터가 전기를 확 끌어갈 때 Pi까지 같이 꺼지지 않게 하려고요. 배터리에서 갈라진 뒤 모터는 XL4016이 6V로, Pi는 DFR0884가 5V로 따로 낮춰 줘요. 대신 −선은 전부 이어서 기준을 맞췄어요.'}},
 {title:'손으로 하는 일은 이 그림의 어디일까요',do:['주황으로 깜빡이는 ①②가 **오늘 밤** 납땜하는 곳이에요. 초록 이름표 ③~⑥은 **내일 오전**에 해요.'],
  table:[['작업','그림에서','이게 없으면'],['① 핀헤더 납땜','TB6612에 다리를 달아요','ESP32와 이을 수 없음'],['② 모터 케이블 납땜','모터 전기 2가닥 + 엔코더 4가닥','움직임도 느낌도 없음'],['③ 점퍼선 배선','ESP32 ↔ TB6612','명령이 모터까지 못 감'],['④ 충전대 만들기','라이다가 찾을 **V자 모양**','도착할 곳이 없음'],['⑤ 접점 붙이기','"닿았다"는 신호','끝났는지 모름'],['⑥ 2층 조립','라이다와 Pi를 위층에','보는 높이와 방향을 못 정함']],
  why:'"보고 판단하는" 프로그램은 이미 만들어 컴퓨터 안에서 시험했어요. 남은 것은 그 프로그램이 **진짜 바퀴와 진짜 충전대**에 닿게 하는 일이에요.',
  cam:[-60,560,660,92,128,0],show:['r_plates','r_top','r_caster','r_motor','r_wheel','r_esp','r_tb','r_contact','r_lidar','r_pi','r_floor','r_mcable','r_wires','r_dock'],hi:['r_tb','r_mcable'],
  labels:[{at:[-33,120,32],text:'① 핀헤더',tone:'act',off:[-88,-20]},{at:[-94,70,58],text:'② 모터 케이블',tone:'act',off:[-10,66]},{at:[12,128,30],text:'③ 배선',tone:'ok',off:[46,86]},{at:[121,126,20],text:'⑤ 접점',tone:'ok',off:[16,52]},{at:[285,190,-110],text:'④ 충전대',tone:'ok',off:[0,-40]},{at:[-70,268,10],text:'⑥ 2층',tone:'ok',off:[-56,-40]}]},
 {title:'오늘 밤 끝낼 것과 내일 할 것',do:['**오늘 밤은 납땜이 먼저예요.** 모터 케이블 12곳이 가장 오래 걸리고, 뒤의 일이 모두 여기에 걸려 있어요. 피곤하면 납땜을 멈추고 충전대를 만들어요.','**내일 오전**에 배선, 충전대, 2층을 끝내요. **오후**에는 파란 길을 로봇이 스스로 가게 해요.'],
  table:[['언제','되어 있을 것'],['**토 밤**','납땜: 연습 → 핀헤더 → 모터 케이블'],['일 오전','배선 → 바퀴 시험(든 채) → 2층 → 라이다. 사이사이 충전대'],['일 13시','바닥에서 달리기'],['**일 15시**','규칙(퍼지)으로 실물 도킹 1번'],['일 16시','학습한 정책이 실물에서 움직임'],['일 17~18시','사람이 고친 데이터로 다시 학습'],['일 20~21시','측정 끝'],['일 22시','결과와 영상을 발표 자료에']],
  why:'시각은 목표일 뿐이에요. 늦어지면 **욕심을 줄이고 된 것까지만 정직하게** 발표해요. 되는 순간마다 영상을 찍어 두면 현장에서 로봇이 안 움직여도 보여 줄 수 있어요.',
  cam:[-480,920,1400,-60,30,460],show:['z_floor','z_dock','z_path','z_bot','z_ghost'],
  anim(t,c){const o=c.o,cv=c.P('z_path').userData.curve,k=c.ease(c.loop(t,7),.8,5.4),p=cv.getPointAt(k),d=cv.getTangentAt(k),g=c.P('z_ghost');g.position.set(p.x,0,p.z);g.rotation.y=Math.atan2(-d.z,d.x);
   const b=c.P('z_bot'),d0=cv.getTangentAt(0);b.rotation.y=Math.atan2(-d0.z,d0.x);o.zb.head.rotation.y=t*5;},
  labels:[{at:[-138,40,770],text:'오늘 밤: 납땜',tone:'act',off:[84,12]},{at:[-212,150,740],text:'일 오전: 배선, 2층',tone:'ok',off:[-92,-34]},{at:[60,198,40],text:'일 오전: 충전대',tone:'ok',off:[20,-44]},{at:[-40,6,350],text:'일 오후: 스스로 도킹',off:[82,-8]}],
  quiz:{q:'이 프로젝트를 한 문장으로 말해 보세요.',a:'시뮬레이션에서 배운 라이다 도킹 정책을 실제 로봇으로 옮기고 사람이 바로잡은 데이터로 다시 가르친 뒤, 사람이 쓴 규칙으로 하는 도킹과 비교해서 어떤 환경에서 무엇이 강한지 보는 프로젝트예요.'}}
]});
