/* 배선 2. 근거: 주말_하드웨어_안내.md 5-3 (c)(d), 5-4 W4~W5-1, README 5-1·5-2·5-3, main.cpp 핀 상수(ENC_*, I2C_*). 순서는 안내서(W4 기울기 센서 → W5 엔코더)를 따름.
   그림 부품은 40장의 GUIDE.hw를 씀. 오른쪽 줄(19,18,17,16)의 순서는 ESP32 DevKitC V4 핀 순서이고 쉴드 실물은 미확인. */
GUIDE.add({id:'sensors',title:'(원리) 바퀴 센서와 기울기 센서',guide:'하드웨어 안내서 5장 (W4~W5-1)',
cam:[31,224,54,31,0,4],
base:['sh'],
build(c){
  const H=GUIDE.hw,K=H.K,NX=-25.5;
  const at=H.shield(c,[22,21,19,18,17,16],0,-1);
  // 기울기 센서 GY-521 (핀 순서는 흔한 순서, 실물 인쇄는 미확인)
  const GY=['VCC','GND','SCL','SDA','XDA','XCL','AD0','INT'],gz=n=>(GY.indexOf(n)-3.5)*8;
  c.box(50,4,74,0x1f4fa3,[70,-2,0],{name:'gy',rough:.8});GY.forEach(n=>{H.pins(c,'gy',[[54,gz(n)]]);c.text(n,11,5.6,[66,.12,gz(n)],{name:'gy'});});c.box(9,2.4,9,0x15181b,[83,1.2,-6],{name:'gy'});c.text('GY-521',16,5,[84,.12,27],{name:'gy'});
  const J=(pin,r,k,color,x,o)=>H.jumper(c,'j'+pin,at(r,k),[54,gz(pin)],color,{m:[pin,66],cap:[`${k==='S'?r:k} → ${pin}`,x,49,36],...(k==='S'?{n:String(r),nx:NX}:{}),...o});
  J('VCC',21,'V',K.빨,-40,{via:[[0,30,-28],[30,32,-36]]});J('GND',22,'G',K.검,-1,{via:[[4,21,-25],[34,21,-23]]});
  J('SDA',21,'S',K.파,38,{h:24});J('SCL',22,'S',K.노,77,{h:24});
  // 자이로 설명: 도는 로봇과 눈금
  const bot=c.group('bot',[0,0,-14]);c.box(64,4,50,0xd7dde1,[0,0,0],{parent:bot});[-1,1].forEach(s=>c.cyl(13,8,0x24282c,[-6,0,s*31],{parent:bot,axis:'z'}));c.box(7,7,34,0x5b6672,[35,1,0],{parent:bot});c.box(24,3,32,0x1f4fa3,[0,4,0],{parent:bot});c.box(6,2.4,6,0x15181b,[0,6.6,0],{parent:bot});c.text('앞',9,8,[25,2.2,0],{parent:bot,color:'#1c232b'});
  c.box(116,1,12,0x93a0aa,[0,-.6,46],{name:'gauge'});c.box(1.6,2,16,0x1c232b,[0,.5,46],{name:'gauge'});c.box(1,2,9,0xf07a13,[0,1,46],{name:'gbar'});c.text('왼쪽으로 빠르게',34,6,[-40,.1,57],{name:'gauge',color:'#1c232b'});c.text('0',6,6,[0,.1,59],{name:'gauge',color:'#1c232b'});c.text('오른쪽으로 빠르게',36,6,[40,.1,57],{name:'gauge',color:'#1c232b'});
  // 엔코더 설명: 자석 원판(그림은 6쌍, 실제 개수는 미확인), 홀 센서 A·B, 신호 띠, 숫자
  const ring=c.group('ring',[-24,0,-30]);for(let i=0;i<12;i++){const a=i*Math.PI/6,p=[[0,0]];for(let j=0;j<=5;j++){const b=a+j*Math.PI/30;p.push([26*Math.cos(b),-26*Math.sin(b)]);}c.prism(p,5,i%2?0x3f6fc4:0xd5453d,[0,0,0],{parent:ring});}c.cyl(6,8,0xc7ced4,[0,4,0],{parent:ring,metal:.7});
  [['A',1,'#f0c30e',0xf0c30e],['B',-1,'#2f9e44',0x2f9e44]].forEach(([n,s,h,col])=>{const a=s*37.5*Math.PI/180,x=-24+33*Math.cos(a),z=-30-33*Math.sin(a);c.box(9,7,9,0x2b2f34,[x,3.5,z],{name:'s'+n,rot:[0,a,0]});c.text(n,9,9,[x+10,.1,z-s*3],{name:'enc',color:'#1c232b'});
    const zb=n==='A'?28:50;c.box(112,.6,17,0xfafbfb,[0,-.5,zb],{name:'enc'});c.text(n,8,8,[-62,.1,zb],{name:'enc',color:'#1c232b'});for(let i=0;i<44;i++)c.box(2.4,1.2,1,col,[54-i*2.5,.6,zb],{name:'w'+n});});
  c.box(40,3,28,0x20262b,[46,0,-30],{name:'enc'});for(let i=0;i<=26;i++)c.text(String(i),34,22,[46,1.7,-30],{name:'cnt',color:'#ffe08a'});
  c.text('앞으로: A가 먼저',66,9,[-18,.1,11],{name:'fwd',color:'#17663c'});c.text('뒤로: B가 먼저',60,9,[-18,.1,11],{name:'rev',color:'#a3201c'});
  // th(s): 지금부터 s초(0 이하) 때의 각도(도). 원판 자리, A·B 켜짐, 지나간 신호 띠, 숫자를 모두 이 각도에서 정함
  const on=(d,f)=>{const u=(f+d)/60;return u-Math.floor(u)<.5;};
  c.enc=th=>{const d=th(0);ring.rotation.y=-d*Math.PI/180;[['A',37.5,0xf0c30e],['B',-37.5,0x2f9e44]].forEach(([n,f,col])=>{c.P('s'+n).material.color.set(on(d,f)?col:0x2b2f34).convertSRGBToLinear();c.parts['w'+n].forEach((m,i)=>{m.scale.z=on(th(-i*.09),f)?13:1.4;});});const v=Math.floor((d+7.5)/15);c.parts.cnt.forEach((m,i)=>{m.visible=i===v;});};
  // 모터 두 개와 엔코더 선
  const l=H.motor(c,'mL',[52,9,40],{flip:true,ord:-1,ws:1}),r=H.motor(c,'mR',[52,9,-32],{flip:true,ord:-1,ws:-1});
  const E=(n,s,ro,k,color,o)=>{const p=at(ro,k),g=H.lead(c,n,s,p,color,{sl:[.12,.26],...o});if(k==='S')H.mark(c,g,String(ro),NX,p[1],10.5,color);const q=c.group('L'+n);H.mark(c,q,o.cap,o.cx,o.cz,40,color);};
  E('LV',l(2),16,'V',K.빨,{via:[[28,20,38],[4,24,29]],cap:'왼2 VCC → V',cx:-38,cz:-52});
  E('LG',l(5),16,'G',K.검,{via:[[30,24,27],[4,32,17]],cap:'왼5 GND → G',cx:6,cz:-52});
  E('LA',l(3),16,'S',K.노,{via:[[26,22,28]],cap:'왼3 A → 16',cx:-38,cz:-69});
  E('LB',l(4),17,'S',K.초,{via:[[26,22,20]],cap:'왼4 B → 17',cx:4,cz:-69});
  E('RV',r(2),18,'V',K.빨,{via:[[30,24,-14],[6,30,5]],cap:'오2 VCC → V',cx:-38,cz:-63});
  E('RG',r(5),18,'G',K.검,{via:[[28,26,-30],[0,34,-12]],cap:'오5 GND → G',cx:-38,cz:-53});
  E('RA',r(3),18,'S',K.노,{via:[[27,24,-15],[11,27,2]],cap:'오3 A → 18',cx:46,cz:-69});
  E('RB',r(4),19,'S',K.초,{via:[[27,24,-24],[11,27,-6]],cap:'오4 B → 19',cx:88,cz:-69});
  const free=(n,s,p,color,tag,td=-8)=>{const g=c.group(n);c.wire([s,[s[0]-5,s[1]+3,s[2]],[(s[0]+p[0])/2+4,15,(s[2]+p[2])/2],[p[0]+10,4,p[2]],[p[0]+3,3,p[2]]],1.25,color,{parent:g});c.box(10,5.4,5.4,0x2b2f34,[p[0],2.8,p[2]],{parent:g});if(tag)H.mark(c,g,tag,p[0]+3,p[2]+td,17,color);};
  free('LA0',l(3),[22,0,-2],K.노,'왼3 A');free('LB0',l(4),[22,0,-20],K.초,'왼4 B');free('L16',l(1),[36,0,56],K.갈);free('L16',l(6),[36,0,14],K.주);
  free('RA0',r(3),[18,0,-50],K.노,'오3 A',8);free('RB0',r(4),[18,0,-66],K.초,'오4 B',8);free('R16',r(1),[38,0,-10],K.갈);free('R16',r(6),[40,0,-52],K.주);
  c.box(9,1.6,1.6,K.금,[13.5,2.8,-2],{name:'spare',metal:.7});c.box(2.4,4,4,0x15181b,[15,2.8,-2],{name:'spare'});
  H.meter(c,[86,0,-34],{setV:[1,'20']},{r0:'0.00',r3:'3.30'},.82);H.probe(c,'pr',true,[-.5,0,.45]);H.probe(c,'pk',false,[.5,0,.75]);
},
steps:[
 {title:'기울기 센서가 하는 일',do:['**MPU-6050 GY-521**은 로봇이 **얼마나 빨리 도는지** 재는 부품이에요. 이 부분을 자이로라고 해요.','기울기와 흔들림을 재는 부분(가속도 센서)도 같은 칩에 들어 있어요.','그림에서 로봇이 돌 때만 눈금이 움직이는 것을 봐요. 멈추면 0이에요.'],
  why:'바퀴가 미끄러지면 바퀴 숫자만으로는 얼마나 돌았는지 알 수 없어요. 기울기 센서는 로봇 몸이 실제로 도는 것을 재요. 그래서 로봇에 **평평하고 단단하게** 붙어 있어야 해요.',
  cam:[0,158,104,0,0,16],show:['bot','gauge','gbar'],
  anim(t,c){const k=c.loop(t+.6,8),D=2.2,sp=a=>{const x=(k-a)/D;return x>0&&x<1?x*(1-x)*4:0;};c.P('bot').rotation.y=Math.PI/2+1.9*(c.ease(k,.6,.6+D)-c.ease(k,4,4+D));const w=sp(.6)-sp(4),g=c.P('gbar');g.scale.x=Math.max(.01,Math.abs(w)*54);g.position.x=-w*27;},
  labels:[{at:[0,9,-14],text:'기울기 센서',off:[84,-60]}]},
 {title:'기울기 센서에 네 가닥',do:['**USB 뽑음, 스위치 끔**을 확인해요.','GY-521 핀 이름을 읽고 F-F 점퍼를 하나씩 꽂아요.','**XDA, XCL, AD0, INT**는 비워 둬요.'],
  table:[['GY-521','쉴드','색','하는 일'],['**VCC**','V (3.3V)','빨강','전원'],['**GND**','G','검정','0V 기준'],['**SDA**','**21** S','파랑','데이터가 오가는 선'],['**SCL**','**22** S','노랑','박자를 맞추는 선']],
  warn:'핀 순서가 그림과 다를 수 있어요. 보통 **SCL이 SDA보다 먼저** 나와서 헷갈리기 쉬워요. VCC와 GND를 바꾸면 센서가 망가질 수 있으니 **인쇄된 이름**을 보고 꽂아요.',
  why:'SDA와 SCL 두 가닥으로 ESP32와 센서가 값을 주고받아요(I2C라는 방식이에요). 둘이 바뀌면 센서를 못 찾아요. AD0은 센서의 주소를 바꾸는 핀이라 우리는 쓰지 않아요.',
  check:'네 가닥이 이름끼리 맞아요: V–VCC, G–GND, 21–SDA, 22–SCL.',
  cam:[18,200,40,18,0,6],show:['sh','gy','jVCC','jGND','jSDA','jSCL','LjVCC','LjGND','LjSDA','LjSCL'],
  anim(t,c){GUIDE.hw.plug(c,['jVCC','jGND','jSDA','jSCL'],t,.55);},
  labels:[{at:[54,6,16],text:'비워 두기',tone:'bad',off:[-52,0]}]},
 {title:'엔코더가 하는 일',do:['홀 엔코더 TT 모터 뒤에는 **자석 원판**과 자석을 느끼는 **센서 두 개(A, B)**가 있어요.','그림에서 원판이 돌 때 A와 B가 켜졌다 꺼졌다 하는 것을 봐요.','켜지고 꺼질 때마다 ESP32가 숫자를 하나씩 올려요. 이 숫자로 바퀴가 돈 양을 알아요.'],
  why:'모터에 "돌아"라고 해도 배터리나 바닥에 따라 실제로 도는 양이 달라요. 엔코더가 없으면 로봇은 자기가 얼마나 갔는지 몰라요.',
  quiz:{q:'엔코더 선 A가 빠지면 모터도 멈출까요?',a:'모터 전기는 다른 선(1번, 6번)으로 가니까 바로 멈추지는 않아요. 하지만 ESP32는 바퀴가 안 돈다고 알게 돼요. 속도 제어 중에는 새 펌웨어가 이 상태를 알아채고 멈춰요.'},
  cam:[0,170,78,0,0,16],show:['ring','sA','sB','enc','wA','wB','cnt'],
  anim(t,c){c.enc(s=>42*Math.max(0,c.loop(t,9)+s));},
  labels:[{at:[-40,5,-44],text:'자석 원판',off:[-30,-40]},{at:[46,2,-43],text:'센 숫자',tone:'ok',off:[0,-30]}]},
 {title:'A가 먼저냐, B가 먼저냐',do:['원판이 **앞으로** 돌 때 켜지는 순서를 봐요. A가 켜지고 조금 뒤에 B가 켜져요.','**뒤로** 돌면 순서가 바뀌어요. B가 먼저예요.','ESP32는 이 순서로 방향을 알아요. 앞이면 숫자를 올리고 뒤면 내려요.'],
  why:'선이 하나뿐이면 얼마나 돌았는지만 알고 어느 쪽인지는 몰라요. 그래서 바퀴마다 선이 두 개(A, B)예요.',
  check:'A와 B를 바꿔 꽂으면 숫자가 반대로 세어진다는 것을 이해했어요. 실제로 앞으로 돌 때 숫자가 느는지는 뒤의 첫 모터 시험에서 확인해요.',
  cam:[0,170,78,0,0,16],show:['ring','sA','sB','enc','wA','wB','cnt','fwd','rev'],
  anim(t,c){const k=c.loop(t,9);c.enc(s=>{const x=k+s;return 34*(x<0?0:x<4.5?x:9-x);});c.show('fwd',k<4.5);c.show('rev',k>=4.5);},
  labels:[{at:[46,2,-43],text:'늘었다 줄었다',tone:'ok',off:[0,-30]}]},
 {title:'왼쪽 엔코더: 전원 두 가닥만 먼저',do:['왼쪽 모터 케이블에서 이름표 **왼2 VCC**와 **왼5 GND**를 찾아요.','왼2는 쉴드 16번 줄의 **V**, 왼5는 16번 줄의 **G**에 꽂아요.','**왼3(A)과 왼4(B)는 아직 꽂지 않아요.** 다음 장면에서 먼저 재요.'],
  warn:'왼2와 왼5를 바꿔 꽂으면 전원이 거꾸로 들어가 **엔코더가 망가질 수 있어요.** 레버 커넥터 L0~L4에는 모터 선·엔코더 선을 꽂지 않아요. 배터리 전압이 와요.',
  why:'A와 B에서 3.3V보다 높은 전기가 나오면 ESP32가 망가져요. 그래서 전원만 먼저 넣고, A와 B가 안전한지 잰 다음에 꽂아요.',
  check:'USB는 뽑혀 있어요. 왼2는 쉴드의 V, 왼5는 쉴드의 G에 있고 A와 B는 아무 데도 안 닿아요.',
  show:['sh','mL','LV','LG','LLV','LLG','LA0','LB0','L16'],
  anim(t,c){GUIDE.hw.plug(c,['LV','LG'],t);},
  labels:[{at:[18,6,-11],text:'A와 B는 아직',tone:'bad',off:[112,-84]},{at:[36,3,56],text:'왼1·왼6은 나중에',off:[-110,6]}]},
 {title:'왼쪽 A, B 재기',do:['ESP32 USB를 꽂고 **V와 G 사이**부터 다시 재요. **3.2~3.4V** 그대로여야 해요.','**왼3(A)**의 검은 머리에 **남는 핀헤더 핀**을 하나 꽂고 빨강 프로브를 대요. 검정은 **G 핀**에 대요. 멀티미터는 슬라이드 V⎓, 다이얼 20이에요.','바퀴를 손으로 **아주 조금** 돌리고 멈춰요. 멈출 때마다 숫자를 읽어요.','**왼4(B)**도 똑같이 재요. 끝나면 **USB를 뽑아요.**'],
  table:[['나온 값','할 일'],['0V 근처와 3.3V 근처가 번갈아 나옴','**정상.** 다음으로'],['**3.4V를 넘음**','**ESP32에 꽂지 않아요.** 멈추고 알려 주세요'],['계속 0V','출력 방식이 다를 수 있어요(미확인). 꽂아도 되고, 첫 모터 시험 장에서 다시 봐요'],['V–G가 3.1V 아래','합선이나 과부하예요. 바로 USB를 뽑아요']],
  why:'빨리 돌리면 멀티미터가 중간값을 보여 줘서 알 수가 없어요. 그래서 조금 돌리고 멈춰서 읽어요.',
  check:'A와 B 모두 멈출 때마다 **0V 근처 또는 3.3V 근처**이고, **3.4V를 넘은 적이 없어요.**',
  cam:[31,210,96,31,0,0],show:['sh','mL','LV','LG','LA0','LB0','L16','spare','meter','setV','r0','r3','pr','pk'],dim:['L16'],
  anim(t,c){const n=Math.floor(t/1.7),k=c.loop(t,1.7);c.P('mL').userData.wheel.rotation.z=-.16*(n+c.ease(k,0,.5));const on=n%2===1;c.show('r0',k>.6&&!on);c.show('r3',k>.6&&on);c.P('pr').position.set(9.5,3.4,-2);c.P('pk').position.set(-16,9.6,12);},
  labels:[{at:[102,28,60],text:'조금 돌리고 멈춤',tone:'act',off:[-34,-68]},{at:[86,1,-54],text:'3.4V를 넘으면 멈춰요',tone:'bad',off:[-30,-40]},{at:[-16,9,12],text:'검정은 G',off:[-60,66]}]},
 {title:'오른쪽도 똑같이',do:['**USB를 뽑고** 시작해요.','이름표 **오2 VCC**는 18번 줄의 **V**, **오5 GND**는 18번 줄의 **G**에 꽂아요.','USB를 꽂고 오3(A)과 오4(B)를 앞 장면과 똑같이 재요.','끝나면 **USB를 뽑아요.**'],
  why:'한 번에 한쪽씩 해야, 값이 이상할 때 어느 쪽 때문인지 바로 알 수 있어요.',
  check:'오른쪽 A와 B도 **0V 근처 또는 3.3V 근처**이고 **3.4V를 넘지 않아요.** 네 값(왼 A, 왼 B, 오른 A, 오른 B)을 적어 뒀어요.',
  show:['sh','mL','mR','LV','LG','RV','RG','LRV','LRG','RA0','RB0'],dim:['mL','LV','LG'],
  anim(t,c){GUIDE.hw.plug(c,['RV','RG'],t);},
  labels:[{at:[18,6,-58],text:'재고 나서 꽂아요',tone:'bad',off:[20,-44]},{at:[95,20,-32],text:'오른쪽 모터',off:[0,40]}]},
 {title:'A, B 신호선 네 가닥 꽂기',do:['두 쪽 모두 잰 값이 정상일 때만 해요. **USB 뽑음**을 다시 봐요.','**S 핀**에 번호대로 하나씩 꽂아요.'],
  table:[['이름표','쉴드','색'],['**왼3** A','**16** S','노랑'],['**왼4** B','**17** S','초록'],['**오3** A','**18** S','노랑'],['**오4** B','**19** S','초록']],
  why:'A와 B가 바뀌면 숫자가 반대로 셀 뿐이라 프로그램에서 고칠 수 있어요. **왼쪽과 오른쪽이 바뀌면** 로봇이 엉뚱한 바퀴를 고치려고 해서 선을 다시 꽂아야 해요.',
  check:'16, 17은 왼쪽이고 18, 19는 오른쪽이에요. 색이 그림과 다르면 이름표로 확인해요. 도킹 접점 선은 뒤의 접점 장에서 꽂아요.',
  show:['sh','mL','mR','LV','LG','RV','RG','LA','LB','RA','RB','LLA','LLB','LRA','LRB'],dim:['LV','LG','RV','RG'],
  anim(t,c){GUIDE.hw.plug(c,['LA','LB','RA','RB'],t,.55);},
  labels:[{at:[95,18,40],text:'왼쪽 모터',off:[0,0]},{at:[95,18,-32],text:'오른쪽 모터',off:[0,0]}],
  quiz:{q:'앞으로 밀었는데 왼쪽 숫자가 줄어들어요. 선을 다시 꽂아야 할까요?',a:'아니에요. 방향은 나중에 프로그램의 부호로 뒤집어요. 먼저 왼쪽 바퀴를 돌릴 때 **왼쪽 숫자**가 변하는지만 확인하면 돼요.'}}
]});
