/* 라이다 방향 맞추고 충전대 찾기. 단위 mm. 근거: 주말_런북.md 2·3장, README_dock_robot.md 4장, dock_robot/v_detector.py, scan_check_node.py.
   충전대가 원점이고 입구가 +z. 로봇은 -z를 보고 선다. 라이다 점은 이 그림의 벽·충전대에 광선을 쏘아 계산한 것이다(잡음 없음). 모형은 00_overview.js의 GUIDE.kit. */
GUIDE.add({id:'lidar',title:'라이다 방향 맞추고 충전대 찾기',guide:'런북 2·3장',
cam:[-430,1260,1760,0,30,500],
base:['floor','room','dock','things','bot'],
build(c){
  const K=GUIDE.kit(c),o=c.o={K},H=Math.PI/2,RZ=700;o.RZ=RZ;
  c.box(1300,4,1240,0xf4f5f4,[0,-2,560],{name:'floor',rough:1});
  c.box(1300,170,10,0xb9c6d0,[0,85,-45],{name:'room',rough:1});[-1,1].forEach(q=>c.box(10,170,1230,0xb9c6d0,[q*645,85,565],{name:'room',rough:1,opacity:q>0?.95:.5}));
  K.dock('dock',{rot:[0,-H,0]});
  c.box(150,190,150,0xb98a52,[-430,95,400],{name:'things',rough:.9});[[400,300],[500,300]].forEach(([x,z])=>c.cyl(16,260,0x7a5230,[x,130,z],{name:'things'}));
  o.bot=K.robot('bot',{pos:[0,0,RZ],rot:[0,H,0]});K.shadow(o.bot.G,250,170);
  // 방 전체를 훑은 점
  const box=(x,z,w,id)=>[[x-w,z-w,x+w,z-w,id],[x-w,z+w,x+w,z+w,id],[x-w,z-w,x-w,z+w,id],[x+w,z-w,x+w,z+w,id]];
  const walls=[[-640,-40,640,-40,'bw'],[-640,-40,-640,1180,'sw'],[640,-40,640,1180,'sw']],things=[...box(-430,400,75,'box'),...box(400,300,14,'leg'),...box(500,300,14,'leg')];
  o.pts=K.dots('dots',K.scan(0,RZ,H,[...K.dockSegs,...walls,...things]),7,0xd42a2a);
  K.bar('beam',5,5,0xe02020,{opacity:.75});c.box(1280,1,1216,0xe02020,[0,138,568],{name:'slice',opacity:.1});
  // 0도와 도는 방향
  c.arrow([0,6,RZ-140],[0,6,RZ-380],0x17864a,{r:8,name:'front'});
  const z=c.group('zero',[0,168,RZ]);c.arrow([0,0,0],[0,0,-260],0xd42a2a,{r:8,parent:z});
  const gh=c.group('ghost',[0,0,RZ]);K.dock(undefined,{parent:gh,pos:[0,0,-RZ],rot:[0,-H,0],color:0xf07a1c,opacity:.5,plain:true});
  
  // 텀블러 시험: 라이다에서 물건 앞면까지 300mm, 둘레 600mm는 비움
  const tu=c.group('cup',[0,0,RZ-338]);c.cyl(33,150,0x1f9aa8,[0,75,0],{parent:tu,r2:38,seg:40});c.cyl(40,14,0x2b2f34,[0,157,0],{parent:tu,seg:40});c.cyl(34.5,10,0xcfd5da,[0,12,0],{parent:tu,metal:.5,seg:40});
  [[0,RZ-338],[-338,RZ]].forEach(([x,zz])=>c.cyl(52,1.5,0xc3cbd1,[x,.8,zz],{name:'spot',rough:1,seg:40}));
  c.box(1500,3,1500,0xf4f5f4,[0,-1.6,RZ],{name:'floor3',rough:1});const cl=new c.T.Mesh(new c.T.RingGeometry(592,600,96),c.mat(0x8c99a5,{rough:1,double:true}));cl.rotation.x=-H;cl.position.set(0,1,RZ);c.group('clear').add(cl);
  const arc=(q,name,col)=>{const p=[...Array(13)].map((_,i)=>{const a=H+q*(.25+i/12*1.25);return [165*Math.cos(a),172,RZ-165*Math.sin(a)];});c.wire(p,6,col,{name});const a=H+q*1.5,e=H+q*1.78;c.arrow([165*Math.cos(a),172,RZ-165*Math.sin(a)],[165*Math.cos(e),172,RZ-165*Math.sin(e)],col,{r:7,name});};
  arc(1,'ccw',0x2f6fd0);arc(-1,'cw',0xc2410c);
  // 옆에서 잰 값 (카메라가 오른쪽에서 봄)
  const dim=(a,e,col)=>{const m=a.map((v,i)=>(v+e[i])/2);c.arrow(m,a,col,{r:2.6,name:'dims'});c.arrow(m,e,col,{r:2.6,name:'dims'});};
  dim([90,0,RZ+165],[90,138,RZ+165],0xd42a2a);c.box(2,1.6,175,0xd42a2a,[90,138,RZ+84],{name:'dims'});dim([90,20,RZ],[90,20,RZ-120],0x1d4f91);c.box(2,32,1.6,0x1d4f91,[90,18,RZ],{name:'dims'});c.box(2,60,1.6,0x1d4f91,[90,40,RZ-120],{name:'dims'});
  K.dock('dock2',{pos:[0,0,RZ-330],rot:[0,-H,0],opacity:.5});K.bar('beam2',3,3,0xe02020);K.setBar(c.P('beam2'),[0,RZ-28],[0,RZ-329],138);dim([90,0,RZ-345],[90,200,RZ-345],0x5b6672);
  c.box(420,3,760,0xf4f5f4,[0,-1.6,RZ-130],{name:'floor2',rough:1});
  // 점 -> 직선 조각 -> V
  const sg=[[[-600,-40],[-218,-40]],[[218,-40],[600,-40]],[[-213,100],[-40,0]],[[-40,0],[40,0]],[[40,0],[213,100]],[[-505,475],[-355,475]],[[-355,325],[-355,475]]];
  o.segs=sg.map(([a,e],i)=>({a,e,ok:i>1&&i<5,m:K.bar('segs',13,13,i>1&&i<5?0x17a35a:0x7a5bd0)}));
  const fit=c.group('fit',[0,138,0]);K.dockSegs.forEach(([x1,z1,x2,z2])=>{const m=c.box(Math.hypot(x2-x1,z2-z1)+14,26,20,0x2fc274,[(x1+x2)/2,0,(z1+z2)/2],{parent:fit,opacity:.6});m.rotation.y=Math.atan2(-(z2-z1),x2-x1);});
  
  // d와 alpha
  K.bar('dbar',9,9,0x1d4f91);c.sphere(13,0x1d4f91,[0,62,0],{name:'dend'});c.sphere(13,0x1d4f91,[0,62,0],{name:'dend0'});K.bar('fwd',5,5,0x17864a);K.bar('aim',5,5,0xe0700f);for(let i=0;i<9;i++)c.sphere(7,0xe0700f,[0,172,0],{name:'arc'});
  
  // 못 찾는 경우
  const bw=c.group('blackwing');c.box(200,201,5,0x111315,[125.4,100.5,52],{parent:bw,rough:.15,rot:[0,-Math.PI/6,0]});
  o.cor=[[-480,280,-290,268,'c'],[-480,280,-466,470,'c']];
  o.cor.forEach(([x1,z1,x2,z2])=>{const m=c.box(Math.hypot(x2-x1,z2-z1),190,8,0x9fb0bd,[(x1+x2)/2-(z2-z1>50?5:0),95,(z1+z2)/2-(z2-z1>50?0:5)],{name:'corner',rough:1});m.rotation.y=Math.atan2(-(z2-z1),x2-x1);});
  const S=s=>K.scan(0,RZ,H,s);
  o.fA=K.dots('fdots',S([...K.dockSegs,...walls]).filter(q=>q.id!=='wr'),7,0xd42a2a);o.fB=K.dots('fdots',S(walls),7,0xd42a2a);o.fC=K.dots('fdots',S([...K.dockSegs,...walls,...o.cor]),7,0xd42a2a);
  
},
steps:[
 {title:'라이다는 빙글빙글 도는 줄자예요',do:['**라이다(RPLIDAR C1)**는 머리가 돌면서 레이저를 쏘고, 되돌아온 빛으로 **거리**를 재요.','한 바퀴 돌면 "이 각도에는 몇 m"라는 숫자가 빙 둘러 나와요. 1초에 10바퀴쯤이에요(우리 것은 아직 안 재 봤어요).','보는 곳은 **바닥에서 12~15cm 높이의 납작한 한 겹**뿐이에요.'],
  why:'그 높이보다 낮은 문턱이나 높은 책상 판은 라이다에게 **없는 것**과 같아요. 그래서 충전대 판을 20cm로 높게 만들어 이 한 겹이 꼭 지나가게 해요.',
  add:['dots','beam','slice'],
  anim(t,c){const o=c.o,K=o.K,n=Math.floor(t/5),k=c.loop(t,5)/4.4,i=Math.min(o.pts.length-1,Math.floor(k*o.pts.length)),q=o.pts[i].q;o.pts.forEach((m,j)=>m.visible=j<=i||n>0);o.bot.head.rotation.y=q.a;
   K.setBar(c.P('beam'),[0,o.RZ],[q.x,q.z],138);c.P('beam').visible=k<1;},
  labels:[{at:[0,160,700],text:'라이다',off:[96,30]},{at:[-430,138,700],text:'이 높이 한 겹만 봄',tone:'bad',off:[36,52]},{at:[0,200,0],text:'충전대',off:[0,-46]},{at:[-430,190,400],text:'상자',off:[-10,-40]}]},
 {title:'로봇에게 세상은 점이에요',do:['그림의 물건이 사라지면, 남은 **빨간 점**이 로봇이 아는 전부예요.','색도 글자도 없어요. 점이 늘어선 **모양**으로만 무엇인지 알아내야 해요.'],
  why:'그래서 충전대를 **V자**로 만들었어요. 평평한 판이면 벽과 구별이 안 돼요. 로봇 쪽으로 벌어진 V는 방에 흔하지 않은 모양이에요.',
  cam:[0,1650,1180,0,0,520],add:['dots'],
  anim(t,c){const o=c.o,k=c.loop(t,8),f=1-c.ease(k,1.2,2.4)+c.ease(k,6.6,7.6);['room','dock','things'].forEach(n=>c.fade(n,Math.max(.0,f)));o.pts.forEach(m=>m.visible=true);o.bot.head.rotation.y=t*6;},
  labels:[{at:[0,138,0],text:'V자: 충전대',tone:'ok',off:[0,54]},{at:[-420,138,-40],text:'벽',off:[0,44]},{at:[-430,138,475],text:'상자: 보이는 면만',off:[0,44]},{at:[450,138,310],text:'의자 다리',off:[0,44]}],
  quiz:{q:'카메라를 쓰면 더 쉽지 않나요? 왜 라이다로만 하나요?',a:'카메라 그림은 조명과 바닥 무늬에 따라 많이 달라져서, 시뮬레이션에서 배운 것이 실제에서 잘 안 통해요. 라이다 거리는 시뮬레이션에서도 거의 똑같이 만들 수 있어요. 이 프로젝트는 시뮬레이션에서 배워 실제로 옮기는 게 핵심이라 라이다를 골랐어요.'}},
 {title:'0도가 어느 쪽인지 아직 몰라요',do:['라이다는 자기만의 **0도 방향**이 있어요(빨간 화살표). 로봇 앞(초록 화살표)과 같다는 보장이 없어요.','각도를 세는 방향이 **시계 방향인지 반시계 방향인지**도 아직 몰라요.','그래서 숫자 두 개를 정해 줘요. **SCAN_YAW** = 0도가 돌아간 만큼, **SCAN_FLIP** = 세는 방향이 반대인지.'],
  why:'그림은 라이다의 0도가 **왼쪽**을 보고 있는 예예요. 로봇은 그걸 "앞"으로 믿어서, 앞에 있는 충전대를 **오른쪽에 있다**고 생각해요. 이 두 값이 틀리면 도킹이 매번 엉뚱한 곳으로 가요.',
  warn:'**2층 조립을 끝내고** 라이다를 마지막 자리에 붙인 뒤에 정해요. 나중에 돌려 붙이면 다시 해야 해요.',
  cam:[120,1560,1560,110,0,560],show:['floor','dock','bot','front','zero','ghost'],
  anim(t,c){const k=c.loop(t,9),f=c.ease(k,3.4,5.2)*(1-c.ease(k,8.4,9));c.P('zero').rotation.y=Math.PI/2;c.P('ghost').rotation.y=-Math.PI/2*(1-f);c.o.bot.head.rotation.y=t*6;},
  labels:[{at:[640,100,800],text:'로봇 생각: 여기 있다',tone:'act',off:[-56,74],when:GUIDE.on(9,0,3.5)},{at:[130,190,60],text:'알려 주면 딱 맞음',tone:'ok',off:[70,-34],when:GUIDE.on(9,5.2,8.4)},{at:[0,6,400],text:'로봇 앞',tone:'ok',off:[58,0]},{at:[-230,168,700],text:'라이다의 0도',tone:'bad',off:[-10,-34]},{at:[-120,190,60],text:'진짜 충전대',off:[-60,-34]}]},
 {title:'텀블러 시험: 정면, 그다음 왼쪽',do:['2층 조립 뒤에 해요. 창 두 개에서 `lidar`, `scancheck`를 켜고, 로봇 둘레 **60cm 안을 비워요.**','**텀블러처럼 둥근 물건**을 로봇 **정면 30cm**에 둬요. 화면의 "가장 가까운 점 … @ B deg"에서 **B**를 적어요.','물건을 **왼쪽 30cm**로 옮기고 다시 읽어요.','정면보다 약 **+90**이면 `SCAN_FLIP=false`, 약 **−90**이면 `SCAN_FLIP=true`예요.'],
  why:'**둥근 물건인 이유:** 넓은 상자는 조금만 비뚤게 놓여도 모서리가 가장 가까운 점이 되어 각도가 틀려요. **두 번 재는 이유:** 로봇 프로그램은 왼쪽으로 갈수록 각도가 커진다고 약속했어요. 왼쪽으로 옮겼는데 숫자가 작아졌다면 라이다가 거꾸로 세는 거예요. 그때는 뒤집어 주면 돼요.',
  warn:'`/dev/rplidar`가 없다고 나오면 아직 USB 이름을 안 정한 거예요. 런북 2장 1번의 긴 명령으로 라이다를 켜요.',
  check:'두 숫자를 적었고, 차이가 약 +90이나 −90이에요. **±270으로 나오면 360을 빼거나 더해요**(270은 −90, −270은 +90). 359 다음이 0이라서 그래요.',
  cam:[-60,1430,1330,-30,0,700],show:['floor3','clear','bot','cup','spot','beam','ccw','cw'],
  anim(t,c){const o=c.o,k=c.loop(t,13),u=c.ease(k,3,4.4)*(1-c.ease(k,12,12.9)),a=Math.PI/2*(1+u),x=338*Math.cos(a),z=o.RZ-338*Math.sin(a),hop=Math.sin(Math.PI*u)*90;c.P('cup').position.set(x,hop,z);
   const on=hop<5;o.K.setBar(c.P('beam'),[0,o.RZ],[300*Math.cos(a),o.RZ-300*Math.sin(a)],138);c.P('beam').visible=on;o.bot.head.rotation.y=k>8.2&&k<12?-t*6:t*6;const p=u>.99&&k<8.2,m=u>.99&&k>=8.2;c.show('ccw',p);c.show('cw',m);},
  labels:[{at:[50,2,362],text:'정면 30cm',off:[70,10]},{at:[-380,2,668],text:'왼쪽 30cm',off:[-28,-62]},{at:[0,164,362],text:'읽은 값: B',off:[0,-36],when:GUIDE.on(13,0,3)},{at:[-338,6,750],text:'B + 90 → false',tone:'ok',off:[0,34],when:GUIDE.on(13,4.4,8.2)},{at:[-338,6,750],text:'B − 90 → true',tone:'act',off:[0,66],when:GUIDE.on(13,8.2,12)},{at:[424,2,276],text:'60cm 안은 비우기',off:[-6,-40]}],
  quiz:{q:'왜 같은 물건을 두 번 놓나요? 한 번이면 안 되나요?',a:'모르는 게 두 개라서요. 정면 한 번으로는 0도가 얼마나 돌아갔는지만 알아요. 왼쪽으로 옮겨 봐야 각도가 커지는지 작아지는지, 즉 세는 방향을 알 수 있어요.'}},
 {title:'값을 계산해서 한 파일에 적어요',do:['정한 값으로 다시 봐요. `scancheck true 0.0` 또는 `scancheck false 0.0`. 텀블러를 정면에 두고 **B**를 읽어요.','**SCAN_YAW = 0.0 − B × 0.01745**. 도(°)를 로봇이 쓰는 각도 단위(라디안)로 바꾸는 계산이에요. 예: B가 90이면 −1.57.','`scancheck <flip> <yaw>`로 확인해요. 정면 0, 왼쪽 +90, 오른쪽 −90.','이때 **LASER_Z**와 **CONTACT_OFFSET**도 자로 재요. `nano ~/dock_params.env`에 넷을 다 적고 Ctrl+O, Enter, Ctrl+X로 저장해요.'],
  table:[['이름','뜻'],['SCAN_FLIP','`true` 또는 `false`'],['SCAN_YAW','소수점을 꼭 붙여요(예: 0.0)'],['LASER_Z','바닥~라이다 창 가운데(m)'],['CONTACT_OFFSET','바퀴축~접점 끝(m)']],
  why:'퍼지, 학습 정책, 기록 프로그램이 **모두 이 파일 하나를 읽어요.** 한 곳만 고치면 되고, 프로그램마다 값이 달라질 일이 없어요. `=` 앞뒤에는 빈칸을 넣지 않아요. LASER_Z와 CONTACT_OFFSET에는 재기 전 가정 0.12가 들어 있으니 **잰 값으로 바꿔요.**',
  check:'정면 0±3도, 왼쪽 +90±5도. LASER_Z가 충전대 높이 **0.20m보다 확실히 낮아요**(목표 0.12~0.15m). 라이다 가운데가 바퀴축 바로 위가 아니면 몇 cm 앞인지 뒤인지도 알려 주세요.',
  cam:[790,170,590,0,92,588],show:['floor2','bot','dims','dock2','beam2'],
  anim(t,c){c.o.bot.head.rotation.y=t*6;},
  labels:[{at:[90,74,865],text:'LASER_Z',tone:'bad',off:[-6,-84]},{at:[90,20,640],text:'CONTACT_OFFSET',tone:'act',off:[14,44]},{at:[90,196,355],text:'충전대 0.20m',off:[-6,-40]},{at:[0,138,530],text:'레이저',off:[-6,-64]}]},
 {title:'점에서 충전대 찾기',do:['가까이 이어진 점들을 묶어 **직선 조각**으로 만들어요.','길이 20cm쯤인 조각 둘이 **120°로 벌어졌는지** 봐요. 그게 날개예요.','충전대 모양(판 8cm + 날개 20cm 두 개)을 통째로 대 보고, 점이 잘 맞으면 **"찾음"**이에요.'],
  why:'이 방법은 배운 것이 아니라 **사람이 정한 규칙**이에요. 그래서 틀렸을 때 "날개 하나가 안 보였다"처럼 이유를 말할 수 있어요. 대신 규칙에 없는 상황에는 약해요.',
  cam:[0,1230,960,0,10,210],show:['floor','room','dock','things','dots','segs','fit'],
  anim(t,c){const o=c.o,K=o.K,k=c.loop(t,12);['room','dock','things'].forEach(n=>c.fade(n,.28));o.pts.forEach(m=>m.visible=true);
   o.segs.forEach(({a,e,ok,m},i)=>{const g=c.ease(k,.9+i*.22,1.7+i*.22);m.visible=g>.01&&(ok?k<11.4:k<5.2);K.setBar(m,a,[a[0]+(e[0]-a[0])*g,a[1]+(e[1]-a[1])*g],138);});
   const f=c.ease(k,6.6,8);c.P('fit').position.y=138+190*(1-f);c.show('fit',k>6.6&&k<11.4);},
  labels:[{at:[60,4,300],text:'① 직선 조각',off:[0,0],when:GUIDE.on(12,.9,12)},{at:[60,4,405],text:'② 벌어진 각 120°',off:[0,0],when:GUIDE.on(12,4.6,12)},{at:[60,4,510],text:'③ 모양이 맞음: 찾음',tone:'ok',off:[0,0],when:GUIDE.on(12,7.6,12)},{at:[-150,138,62],text:'날개',tone:'ok',off:[-30,56]},{at:[150,138,62],text:'날개',tone:'ok',off:[30,56]},{at:[0,138,0],text:'접점판',tone:'ok',off:[0,-50]},{at:[-430,138,475],text:'상자',off:[0,50]}],
  quiz:{q:'충전대를 찾는 부분도 인공지능인가요?',a:'아니요. 점을 직선으로 묶고 길이와 각도를 재는 계산이에요. 사람이 정한 규칙이죠. 비교하는 학습 정책은 충전대를 따로 찾지 않고 라이다 거리에서 바로 속도를 내요. 이 차이를 비교하는 게 이 프로젝트예요.'}},
 {title:'거리 d와 각도 α',do:['충전대를 **벽에 붙여** 세우고(틈 10cm 이하), 로봇의 **바퀴축**이 접점판에서 0.80m 앞에 오게 둬요.','`bringup use_agent:=false`를 켜요. 모터 없이 라이다만으로 볼 수 있어요. USB 이름을 아직 안 정했으면 뒤에 `lidar_port:=/dev/ttyUSB0`을 붙여요.','로그의 `충전대 찾음: d=… alpha=…`를 봐요. d는 **약 0.68**이 나와야 해요(0.80 − CONTACT_OFFSET 0.12).','로봇을 들어 왼쪽·오른쪽, 0.5~1.2m로 옮겨 보며 계속 따라오는지 봐요.'],
  why:'**d**는 로봇 앞 **접점 끝에서 접점판 가운데까지**예요. 0이 되면 닿은 거예요. **α(알파)**는 로봇 정면에서 충전대가 벗어난 각도예요. 왼쪽이면 +예요. 이 두 숫자가 다음 장의 퍼지 규칙에 들어가요.',
  check:'0.8m에서 거리 오차 **2cm 안**, 각도 오차 **5도 안**. 되면 영상을 찍어 두세요. 모터가 안 되어도 보여 줄 수 있는 실물 시연이에요.',
  cam:[-260,1120,1560,0,20,470],show:['floor','room','dock','bot','dbar','dend','dend0','fwd','aim','arc'],
  anim(t,c){const o=c.o,K=o.K,k=c.loop(t,12),P=[[0,800],[220,760],[-220,700],[0,800]],i=Math.min(2,Math.floor(k/4)),u=c.ease(k-i*4,3,4),x=c.lerp(P[i][0],P[i+1][0],u),z=c.lerp(P[i][1],P[i+1][1],u),y=90*Math.sin(Math.PI*u),b=c.P('bot');b.position.set(x,y,z);o.bot.head.rotation.y=t*6;
   const on=u<.01||u>.99;['dbar','dend','dend0','fwd','aim','arc'].forEach(n=>c.show(n,on));K.setBar(c.P('dbar'),[x,z-120],[0,0],62);c.P('dend').position.set(x,62,z-120);c.P('dend0').position.set(0,62,0);K.setBar(c.P('fwd'),[x,z],[x,z-430],172);K.setBar(c.P('aim'),[x,z],[0,0],172);
   const al=Math.atan2(x,z);c.parts.arc.forEach((m,j)=>{const a=al*j/8;m.position.set(x-330*Math.sin(a),172,z-330*Math.cos(a));m.visible=on&&Math.abs(al)>.02;});c.show('aim',on&&Math.abs(al)>.02);},
  labels:[{at:[0,62,400],text:'d ≈ 0.68m',tone:'act',off:[-84,-4],when:GUIDE.on(12,0,3)},{at:[0,172,470],text:'α = 0',off:[62,0],when:GUIDE.on(12,0,3)},{at:[150,172,450],text:'α는 + (왼쪽)',tone:'bad',off:[84,-18],when:GUIDE.on(12,4,7)},{at:[-150,172,390],text:'α는 − (오른쪽)',tone:'bad',off:[104,70],when:GUIDE.on(12,8,11)},{at:[0,62,0],text:'접점판 가운데',off:[-96,-30]},{at:'bot',text:'바퀴축 0.80m 앞',off:[106,24],when:GUIDE.on(12,0,3)}],
  quiz:{q:'거리를 왜 라이다부터가 아니라 접점 끝부터 재나요?',a:'성공은 로봇 앞 접점이 판에 닿는 거예요. 라이다는 바퀴축 위에 있어서 닿는 순간에도 판까지 약 12cm(재기 전 가정)가 남아요. 그래서 바퀴축에서 접점 끝까지의 길이를 빼서, 닿으면 0이 되게 했어요.'}},
 {title:'못 찾게 만드는 것들',do:['못 찾으면 프로그램보다 **눈에 보이는 것**부터 봐요.'],
  table:[['이러면','이렇게'],['점이 빠짐','판이 검거나 반짝이지 않는지. **흰 종이**를 붙여 봐요'],['아예 안 보임','LASER_Z가 충전대보다 높지 않은지. 날개가 60°씩인지(입구 426mm)'],['엉뚱한 곳을 잡음','방 모서리나 상자의 자리를 바꿔 봐요'],['d가 늘 똑같이 틀림','CONTACT_OFFSET을 자로 다시 재요']],
  why:'검은 면은 빛을 먹고, 반짝이는 면은 빛을 다른 데로 튕겨서 되돌아오는 빛이 없거나 거리가 흔들려요. 그래서 충전대의 동테이프도 **라이다 높이에는 붙이지 않아요.**',
  cam:[-330,1030,1440,-60,20,400],show:['floor','room','dock','bot','fdots','blackwing','corner','beam'],
  anim(t,c){const o=c.o,k=c.loop(t,13.5),A=k<4.5,B=k>=4.5&&k<9,C=k>=9;[[o.fA,A],[o.fB,B],[o.fC,C]].forEach(([l,v])=>l.forEach(m=>m.visible=v));c.show('blackwing',A);c.show('corner',C);
   c.P('dock').scale.y=B?.5:1;const b=c.P('beam');b.visible=B;o.K.setBar(b,[60,o.RZ-20],[60,-40],138);o.bot.head.rotation.y=t*6;},
  labels:[{at:[0,138,700],text:'라이다',off:[90,30]},{at:[126,60,56],text:'검은 날개: 점이 빠짐',tone:'bad',off:[16,62],when:GUIDE.on(13.5,0,4.5)},{at:[60,138,60],text:'레이저가 위로 넘어감',tone:'bad',off:[30,-76],when:GUIDE.on(13.5,4.5,9)},{at:[-480,60,300],text:'모서리: 충전대로 착각?',tone:'bad',off:[42,96],when:GUIDE.on(13.5,9,13.5)}],
  quiz:{q:'방 모서리를 충전대로 착각하지 않나요?',a:'그럴 수 있어서 걸러요. 방 모서리는 90도로 만나고 벽이 길게 이어져요. 충전대는 120도이고 날개가 20cm에서 끝나요. 날개 끝 너머로 같은 직선이 이어지면 벽으로 보고 버려요.'}}
]});
