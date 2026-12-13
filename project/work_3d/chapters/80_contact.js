/* 접점. 단위 mm. 근거: 주말_하드웨어_안내.md 5-3(e)·6-5~6-7, README 5-4, dock_template/make_templates.py, experiments/실험_절차.md 2장.
   블록 자리: 앞면이 z=0, 로봇 쪽이 +z, 블록 바닥(아래층 판 윗면)이 y=0. 범퍼 맨 앞은 z=40. 충전대 쪽은 70_dock.js와 같은 식. */
GUIDE.add({id:'contact',title:'접점: 닿은 걸 아는 법',guide:'하드웨어 안내서 6-5 ~ 6-7',
cam:[0,400,60,0,0,40],
base:['floor'],
build(c){
  const R3=Math.sqrt(3),FOAM=0xf6f2e6,CU=0xc9713a,CF=0xa04c1c,TOP=80;
  // 로봇이 옆으로 e, 각도 th만큼 어긋나 들어올 때 블록 앞면 가운데가 판에서 떨어진 거리. 벽 조건: z >= max(0,(|x|-40)/tan60)
  c.fit=(e,th,p)=>{const C=Math.cos(th),S=Math.sin(th);let d=0;[[-20,0],[20,0],[-75,p],[75,p]].forEach(([x,z])=>{d=Math.max(d,Math.max(0,(Math.abs(e+x*C+z*S)-40)/R3)-(-x*S+z*C));});return d;};
  c.put=(e,th,p,back)=>{const d=c.fit(e,th,p)+back,g=c.P('rob');g.position.set(e+p*Math.sin(th),0,d+p*Math.cos(th));g.rotation.y=th;};
  const sign=(name,str,w,h,pos,col,o={})=>c.text(str,w,h,pos,{name,bg:'#ffffff',color:col,...o});
  const G='#17663c',B='#a3201c',K='#14181c';
  const res=(name,len,r,pos,bands,o={})=>{const g=c.group(name,pos,o);c.cyl(r,len,0xd8b98a,[0,0,0],{parent:g,axis:'x',rough:.5});bands.forEach((b,i)=>c.cyl(r*1.04,len*.09,b,[len*(-.3+.17*i),0,0],{parent:g,axis:'x'}));return g;};
  const K1=[0x6b3e1c,0x111111,0xc62828,0xc9a227],K10=[0x6b3e1c,0x111111,0xe07b1a,0xc9a227];                 // 갈흑빨금, 갈흑주금
  c.box(900,6,900,0x55707e,[0,-3.2,0],{name:'floor',rough:1});
  // 1장: 전기가 도는 길(크게 벌려 그린 그림). cR = 로봇 쪽 전체
  const cR=c.group('cR',[0,0,0]);c.box(46,5,156,0x24408e,[-140,2.5,8],{parent:cR});
  [['3.3V',-45],['GPIO23',20],['GND',68]].forEach(([s,z])=>{c.box(16,9,18,0x2e9e57,[-122,8,z],{parent:cR});c.cyl(4.5,1,0xc9d0d6,[-122,13,z],{parent:cR,metal:.8});c.text(s,30,13,[-147,5.6,z],{parent:cR,color:'#ffffff'});});
  c.box(26,30,96,FOAM,[-13,15,-5],{parent:cR,rough:.9});
  [-28,18].forEach(z=>{c.box(1,30,16,CU,[.2,15,z],{parent:cR,metal:.6});c.box(20,.8,16,CF,[-9.8,30.3,z],{parent:cR,metal:.5});});
  c.wire([[-118,13,-45],[-104,14,-46],[-60,14,-46],[-34,24,-38],[-14,31.5,-28]],2,0xc62828,{name:'wA',parent:'cR'});res(undefined,24,5.5,[-70,14,-46],K1,{parent:cR});
  c.wire([[-14,31.5,18],[-34,22,20],[-70,10,20],[-104,13,20],[-118,13,20]],2,0x2f80c2,{name:'wB',parent:'cR'});
  c.wire([[-118,13,20],[-102,14,26],[-99,14,44],[-102,14,62],[-118,13,68]],1.6,0xc9d0d6,{name:'w10',parent:'cR',metal:.6});res(undefined,22,5.5,[-99,14,44],K10,{parent:cR,rot:[0,Math.PI/2,0]});
  c.box(5,72,116,FOAM,[4,36,-5],{name:'dk1',rough:.9});[-28,18].forEach(z=>c.box(.8,56,38,CU,[1.2,34,z],{name:'dk1',metal:.6}));
  c.wire([[2,26,-28],[18,26,-28],[34,26,-18],[38,26,-5],[34,26,8],[18,26,18],[2,26,18]],2.2,0x3a3f45,{name:'wP'});
  c.flow(['wA','wP','wB','w10'],0xffd21f,{name:'cur',n:15,r:3.4});
  sign('s0','GPIO23: 0V (안 닿음)',150,22,[-36,2,104],K);sign('s1','GPIO23: 약 3V (닿음!)',150,22,[-36,2,104],G);
  // 2장: 10kΩ 있고 없고. 유리관 높이 110 = 3.3V
  [-48,48].forEach((x,i)=>{c.box(62,4,44,0x3b4650,[x,2,0],{name:'tube'});c.cyl(17,110,0x8fb3c6,[x,59,0],{name:'tube',opacity:.4});const g=c.group(i?'fR':'fL',[x,4,0]);c.cyl(15,1,i?0x2d8a55:0xd5261f,[0,.5,0],{parent:g});
    sign('tube',i?'10kΩ 있음':'10kΩ 없음',60,17,[x,10,30],i?G:B,{face:'front'});});
  c.box(150,1.6,36,0x14181c,[0,4+110*2.475/3.3,0],{name:'lim',opacity:.55});
  [['Lx',-48,'안 닿음',K],['Lo',-48,'닿음?!',B],['Rx',48,'안 닿음',K],['Ro',48,'닿음',G]].forEach(([n,x,s,col])=>sign(n,s,52,17,[x,130,0],col,{face:'front'}));sign('re0','실제: 아무것도 안 닿음',130,19,[0,158,0],K,{face:'front'});sign('re1','실제: 로봇이 닿음',130,19,[0,158,0],G,{face:'front'});
  // 3장: 잘못 이어졌을 때
  [[-34,1],[34,0]].forEach(([z,r],i)=>{const y=12;[[-92,'3.3V',0xc62828],[92,'GND',0x2b3036]].forEach(([x,s,col])=>{c.box(40,16,34,col,[x,8,z],{name:'ln'});c.text(s,34,16,[x,16.4,z],{name:'ln',color:'#ffffff'});});
    c.wire([[-74,y,z],[-30,y,z],[30,y,z],[74,y,z]],2.2,0x8b1c1c,{name:'sw'+i});if(r)res('ln',34,8,[0,y,z],K1);});
  c.flow('sw0',0xffd21f,{name:'f0',n:3,r:4.2});c.flow('sw1',0xff3b1f,{name:'f1',n:22,r:4.2});
  sign('ln','3.3V ÷ 1000Ω = 3.3mA',120,17,[0,1,-64],G);sign('ln','저항 없음: 막을 게 없음',124,17,[0,1,66],B);
  // 4~8장: 접점 블록. 바닥 조각 40×55(z 5~60, 12/13 실물 여유 2cm에 맞춤), 층 40×35 다섯 장(z 5~40), 앞면 판 40×30(z 0~5)
  c.box(40,5,55,0xe2c48d,[0,2.5,32.5],{name:'bBase',rough:.9});for(let i=0;i<7;i++)c.box(3.4,.3,.9,0x222222,[-17.5+5.8*i,5.1,40.6],{name:'bBase'});
  for(let i=0;i<5;i++)c.box(40,4.8,35,i%2?0xe9dcc0:FOAM,[0,7.5+5*i,22.5],{name:'bLay',rough:.9});
  c.box(40,30,5,0xf6f2e6,[0,15,2.5],{name:'bFace',rough:.9});
  c.arrow([-27,15,20],[-27,15,.5],0xd5261f,{name:'d40',r:1.1});c.arrow([-27,15,20],[-27,15,39.5],0xd5261f,{name:'d40',r:1.1});[0,40].forEach(z=>c.box(9,.6,.6,0xd5261f,[-25,15,z],{name:'d40'}));
  // 동테이프 A·B: 앞면 30 + 윗면으로 접는 20. 묶음의 원점이 접는 모서리
  [['A',-8,0xc62828],['B',8,0x2f80c2]].forEach(([n,x,col])=>{const g=c.group('st'+n,[x,30.1,-.25]);c.box(5,30,.4,CU,[0,-15,0],{parent:g,metal:.6});const f=c.group('fd'+n,[0,0,0],{parent:g,rot:[Math.PI/2,0,0]});
    c.box(5,20,.4,CU,[0,10,0],{parent:f,metal:.6});c.sphere(2,0xdde2e6,[0,16,-.6],{parent:f,metal:.85,rough:.16,scale:[1,1.5,.6]});c.cyl(.9,26,col,[0,31,-.6],{parent:f});});
  c.box(64,5,84,0xa9743c,[-98,2.5,30],{name:'wood',rough:.9});
  const ir=c.group('iron',[0,0,0],{rot:[.55,0,.5]});c.cyl(.5,9,0xc7ccd1,[0,4.5,0],{parent:ir,r2:2,metal:.7});c.cyl(2,12,0xaeb5bb,[0,15,0],{parent:ir,metal:.7});c.cyl(4,34,0x2b5b88,[0,38,0],{parent:ir});
  // 7장: 로봇 앞부분(판 모양은 robot_3d의 추정). 판 윗면 y=0, 바닥 y=-47, 바퀴축 z=123
  c.box(900,6,900,0x55707e,[0,-50.2,0],{name:'floor7',rough:1});
  const r7=c.group('r7',[0,0,0]),zp=p=>148-p,bz=[];for(let i=0;i<=12;i++){const t=i/12,u=1-t;bz.push([75*u*u*u+3*75*u*u*t+3*45*u*t*t,zp(76*u*u*u+3*96*u*u*t+3*108*u*t*t+108*t*t*t)]);}
  const half=[[50,zp(-60)],[50,zp(52)],[72,zp(60)],...bz],pl=[...half,...half.slice(0,-1).reverse().map(p=>[-p[0],p[1]])];
  c.prism(pl,3,0xb98f4e,[0,-3,0],{parent:r7,rough:.7});[-62.5,62.5].forEach(x=>{c.cyl(32.5,26,0x1d2024,[x,-14.5,123],{parent:r7,axis:'x'});c.cyl(19,27,0xe0b000,[x,-14.5,123],{parent:r7,axis:'x'});});
  c.box(78,2,52,0x24408e,[0,4,105],{parent:r7});c.box(54,5,28,0x15181b,[0,9,105],{parent:r7});c.box(74,8,7,0x2e9e57,[0,9,83],{parent:r7});
  c.wire([[-8,31.5,44],[-9,30,58],[-13,20,68],[-14,14,80]],1.1,0xc62828,{name:'w7'});res('w7',9,2.2,[-10.3,27,61],K1,{rot:[0,Math.PI/2-.2,.75]});c.wire([[8,31.5,44],[9,30,58],[13,20,68],[14,14,80]],1.1,0x2f80c2,{name:'w7'});
  c.arrow([-84,-14.5,60],[-84,-14.5,122],0xd5261f,{name:'d120',r:1.3});c.arrow([-84,-14.5,60],[-84,-14.5,1],0xd5261f,{name:'d120',r:1.3});[0,123].forEach(z=>c.box(z?20:60,.7,.7,0xd5261f,[z?-80:-56,-14.5,z],{name:'d120'}));
  // 8장: 충전대 뒤 판(바닥 y=-47)과 멀티미터
  c.box(80,200,5,FOAM,[0,53,-2.5],{name:'dk8',rough:.9});for(let i=0;i<14;i++)c.box(4.7,80,.4,CU,[(i<7?-34:4-35)+5*i,13,.2],{name:'dk8',metal:.6,rough:.35});
  const m8=c.group('m8',[92,14,40],{rot:[-.25,-.15,0]});c.box(50,96,16,0xf0b429,[0,0,0],{parent:m8});c.box(44,26,1,0xcfd8c4,[0,29,8.4],{parent:m8});c.cyl(13,4,0x22262a,[0,-10,9],{parent:m8,axis:'z'});c.box(2.4,11,1,0xffffff,[0,-6,11.6],{parent:m8});c.text('V⎓ 20',24,9,[0,10,9],{parent:m8,face:'front',color:K});
  [['v0','0.00'],['v3','2.9~3.0']].forEach(([n,s])=>c.text(s,40,20,[0,29,9.4],{name:n,parent:m8,face:'front',color:K}));
  // 5·9장: 위에서 자른 충전대와 네모난 범퍼(폭 150). 윗면 높이를 80으로 맞춰 위에서 봐도 거리가 맞음
  const al=(s,a,n)=>[s*(40+a*R3/2+n/2),a/2-n*R3/2];
  c.prism([[-40,-5],[40,-5],[40,0],[-40,0]],TOP,FOAM,[0,0,0],{name:'low',rough:.9});[-1,1].forEach(s=>{c.prism([al(s,0,0),al(s,200,0),al(s,200,5),al(s,0,5)],TOP,FOAM,[0,0,0],{name:'low',rough:.9});c.box(35,TOP-.4,1.2,CF,[s*19,TOP/2,.2],{name:'low',metal:.5});});
  const rb=c.group('rob',[0,0,40]);c.prism([[-75,0],[75,0],[75,26],[50,38],[50,170],[-50,170],[-50,38],[-75,26]],TOP-45,0xb98f4e,[0,45,0],{parent:rb,rough:.8});[-62.5,62.5].forEach(x=>c.cyl(32.5,26,0x1d2024,[x,32.5,83],{parent:rb,axis:'x'}));
  c.box(40,30,20,0xf0dca8,[0,TOP-15,-10],{name:'b2',parent:rb});c.box(40,30,40,0xf0dca8,[0,TOP-15,-20],{name:'b4',parent:rb});
  [['b2',-20],['b4',-40]].forEach(([n,z])=>[-8,8].forEach(x=>c.box(5,30.6,20.4,CF,[x,TOP-15,z+10],{name:n,parent:rb,metal:.5})));
  c.box(2.6,.6,150,0xd5261f,[0,TOP+.7,72],{name:'axR',parent:rb});
  c.box(2.6,.6,188,0x14181c,[0,TOP+.4,98],{name:'ax0'});
  [['t2a','블록 2cm',G,62,19,58],['t2b','모서리가 먼저 걸림',B,96,17,82],['t2c','판까지 1.2cm 남음',B,96,17,102],['t4a','블록 4cm',G,62,19,58],['t4b','판에 닿음',G,60,17,82],['t4c','모서리 여유 0.8cm',G,96,17,102]].forEach(([n,s,col,w,h,z])=>sign(n,s,w,h,[0,TOP+1.6,z],n[1]==='2'&&n[2]==='a'?K:n[2]==='a'?K:col,{parent:rb}));
  c.sphere(5,0xd5261f,[95,TOP,(95-40)/R3],{name:'hit',emissive:0xd5261f});
  c.box(40,.5,150,0x2d8a55,[0,TOP+.2,78],{name:'band',opacity:.4});const fan=[[0,2]];for(let a=-10;a<=10;a+=2)fan.push([185*Math.sin(a*Math.PI/180),2+185*Math.cos(a*Math.PI/180)]);c.prism(fan,.5,0x2d8a55,[0,TOP+.1,0],{name:'fan',opacity:.4});
  [['c1','옆 1cm: 통과',G],['c2','옆 3cm: 실패',B],['c3','5°: 통과',G],['c4','15°: 실패',B]].forEach(([n,s,col])=>sign(n,s,n>'c2'?62:86,20,[0,TOP+1.8,84],col,{parent:rb}));
},
steps:[
 {title:'전기가 한 바퀴 도는 길 만들기',do:['가는 길: ESP32 **3.3V** → **1kΩ** 저항 → 로봇 앞 동테이프 **A**.','충전대에서: **판 1** → 뒤의 전선 → **판 2**.','돌아오는 길: 로봇 동테이프 **B** → **GPIO23** → **10kΩ** 저항 → **GND**.','그림에서 **노란 점(전기)**이 언제 흐르는지 봐요.'],
  why:'전기는 길이 **한 바퀴 다 이어져야** 흘러요. 로봇이 충전대에 닿는 순간 끊긴 곳이 이어지고, GPIO23이 전압을 봐요. 스위치를 충전대로 누르는 것과 같아요. 실제 충전은 이번에 하지 않아요.',
  check:'길을 손가락으로 따라가며 3.3V에서 GND까지 갈 수 있어요.',
  cam:[-88,268,245,-64,0,30],show:['floor','cR','wA','wB','w10','dk1','wP','cur','s0','s1'],
  anim(t,c){const k=c.loop(t,8),a=c.ease(k,.8,2.2)-c.ease(k,6.4,7.6),on=a>.995;c.move('cR',-46*(1-a),0,0);c.show('cur',on);c.show('s1',on);c.show('s0',!on);c.P('cur').userData.set(t,.16);},
  labels:[{at:[-70,20,-46],text:'1kΩ',tone:'act',off:[-20,-40]},{at:[-99,18,44],text:'10kΩ',tone:'act',off:[62,16]},{at:[2,64,-28],text:'판 1',off:[44,-40]},{at:[2,50,32],text:'판 2',off:[72,20]},{at:[38,28,-5],text:'뒤의 전선',off:[44,-14]}]},
 {title:'10kΩ은 왜 필요할까: 떠 있는 핀',do:['왼쪽은 10kΩ이 **없는** 핀, 오른쪽은 **있는** 핀이에요.','아무것도 안 닿았는데 왼쪽 전압이 **혼자 오르내리는지** 봐요. 가로판(약 2.5V)을 넘으면 "닿음"으로 읽어요.','10kΩ 저항은 쉴드의 **GPIO23**과 **GND** 사이에 꽂아요.'],
  why:'아무 데도 안 이어진 핀은 둥둥 떠 있는 풍선 같아요. 주변 잡음에 전압이 멋대로 흔들려서 안 닿아도 "닿음"으로 읽혀요. 10kΩ은 핀을 GND 쪽으로 **살짝 묶어 두는 끈**이에요. 평소엔 0V, 닿으면 3.3V 쪽이 이겨서 올라가요.',
  check:'10kΩ 저항을 멀티미터 **Ω 20** 칸으로 재서 **10.0 근처**예요. 색띠는 헷갈리기 쉬우니 꼭 재요.',
  cam:[0,120,345,0,64,0],show:['tube','fL','fR','lim','Lx','Lo','Rx','Ro','re0','re1'],
  anim(t,c){const k=c.loop(t,10),on=k>7,w=Math.min(3.3,Math.max(.05,1.6+1.1*Math.sin(2.3*t)+.8*Math.sin(5.1*t+1))),L=on?3.3:w,R=on?3:.03;c.P('fL').scale.y=L/3.3*110;c.P('fR').scale.y=Math.max(.5,R/3.3*110);c.show('Lo',L>2.475);c.show('Lx',L<=2.475);c.show('Ro',on);c.show('Rx',!on);c.show('re1',on);c.show('re0',!on);},
  labels:[{at:[0,4+110*.75,18],text:'닿음 기준선',off:[0,52]}]},
 {title:'1kΩ은 왜 필요할까: 잘못 이어졌을 때',do:['A 선이 실수로 GND나 금속에 닿았다고 생각해요.','위 줄: **1kΩ이 있으면** 전류가 3.3mA까지만 흘러요.','아래 줄: **저항이 없으면** 막을 것이 없어요.','그래서 1kΩ은 **A 선 중간**에 납땜해요.'],
  why:'로봇 앞의 동테이프는 밖에 드러나 있어요. 언젠가는 다른 금속에 닿아요. 1kΩ이 없으면 ESP32의 3.3V 전원이 그대로 합선돼요.',
  check:'1kΩ 저항을 **Ω 20** 칸으로 재서 **1.0 근처**예요.',
  quiz:{q:'1kΩ 대신 10kΩ을 A 선에 넣으면 더 안전하지 않을까요?',a:'안 돼요. 10kΩ과 10kΩ이 3.3V를 반씩 나눠서 닿아도 **1.65V**밖에 안 나와요. ESP32가 "닿음"으로 못 읽어요. 1kΩ이면 약 3.0V가 나와요.'},
  cam:[0,240,175,0,0,16],show:['floor','ln','sw0','sw1','f0','f1'],
  anim(t,c){c.P('f0').userData.set(t,.12);c.P('f1').userData.set(t,.9);},
  labels:[{at:[0,20,-34],text:'1kΩ',tone:'ok',off:[56,36]}]},
 {title:'접점 블록 쌓기',table:[['조각','크기(mm)','개수'],['바닥 조각','40 × **55**','1'],['층 조각','40 × **35**','5'],['앞면 판','40 × 30','1']],
  do:['바닥 조각의 **앞 35mm 위**에 층 조각 5장을 양면테이프로 쌓아요.','앞면 판을 **맨 앞에** 붙여 층과 바닥 조각의 끝을 덮어요.','앞면에서 뒤로 **40mm** 되는 곳에 점선을 그려요. 여기가 범퍼 맨 앞이 될 자리예요.'],
  why:'앞면 판 두께(5mm)와 층 길이(35mm)를 더해서 40mm가 돼요. 판이 5mm가 아니면 층 조각을 **40 − 판 두께**로 잘라요. 폼보드가 얇거나 두꺼우면 장 수를 바꿔 높이를 약 30mm로 맞춰요.',
  check:'앞면에서 점선까지 **40mm**, 폭 **40mm**, 높이 약 **30mm**예요.',
  cam:[-105,100,-125,4,10,30],show:['floor','bBase','bLay','bFace','d40'],
  anim(t,c){const k=c.loop(t,9);c.parts.bLay.forEach((m,i)=>{const a=.3+.6*i,s=1-c.ease(k,a,a+.55);m.visible=k>a;m.position.y=m.userData.home.p.y+45*s;});const f=1-c.ease(k,3.8,4.8);c.move('bFace',0,0,-45*f);c.show('bFace',k>3.7);c.show('d40',k>5.2);},
  labels:[{at:[8,15,0],text:'앞면 판',tone:'act',off:[-30,78]},{at:[0,32,24],text:'층 5장',off:[-62,-50]},{at:[-8,5.2,52],text:'뒤로 남는 20mm',off:[34,-76]},{at:[-27,16,20],text:'40mm',tone:'ok',off:[56,56]}]},
 {title:'왜 4cm나 튀어나와야 할까',table:[['로봇이 옆으로 어긋남','필요한 돌출'],['0 (똑바로)','2.0cm'],['1cm','2.6cm'],['**2cm**','**3.2cm**']],
  do:['그림은 **2cm 옆으로** 어긋나 들어오는 로봇이에요.','**2cm 블록**은 범퍼 모서리가 날개에 먼저 걸려 판에 못 닿아요.','**4cm 블록**은 모서리가 날개를 비켜 가고 판에 닿아요.'],
  why:'V자는 안으로 갈수록 좁아져요. 범퍼는 폭이 약 15cm(추정)라 판(8cm)까지 못 들어가요. 그래서 좁은 블록만 앞으로 내밀어 먼저 닿게 해요.',
  quiz:{q:'옆으로 2cm 어긋난 데다 각도까지 10° 틀어지면 4cm로 충분할까요?',a:'범퍼가 각진 상자라면 **약 4.6cm**가 필요해서 조금 모자라요. 우리 범퍼는 앞이 둥글어서 여유가 더 있을 것으로 봐요(계산). 그래서 블록을 단 뒤 범퍼의 실제 모양을 재서 다시 계산해요.'},
  cam:[12,405,66,12,0,58],show:['floor','low','rob','b2','b4','axR','ax0','hit','t2a','t2b','t2c','t4a','t4b','t4c'],
  anim(t,c){const k=c.loop(t,12),two=k<6,q=two?k:k-6,p=two?20:40,s=1-c.ease(q,.4,2.4)+c.ease(q,5.3,6),on=s<.002;c.put(20,0,p,95*s);c.show('b2',two);c.show('b4',!two);c.show('t2a',two);c.show('t4a',!two);['t2b','t2c','hit'].forEach(n=>c.show(n,two&&on));['t4b','t4c'].forEach(n=>c.show(n,!two&&on));},
  labels:[{at:[0,80,-3],text:'뒤 판 (폭 8cm)',off:[-40,-34]},{at:[128,80,48],text:'날개',off:[30,-40]},{at:[96,80,36],text:'범퍼 모서리',tone:'act',off:[34,74]}]},
 {title:'동테이프는 먼저 납땜하고, 나중에 붙이기',do:['동테이프 **50mm 조각 2개**를 뒷종이를 떼지 않은 채 **나무판 위**에 놓아요.','금속 면 한쪽 끝에 **A 선**과 **B 선**을 짧게 납땜해요.','식으면 뒷종이를 떼고 앞면에 세로로 **30mm**, 나머지 **20mm는 윗면으로 접어** 붙여요.','A와 B 사이는 **11mm**(가운데에서 8mm씩)예요. 서로 닿으면 안 돼요.'],
  warn:'폼에 붙인 뒤에 납땜하면 **폼이 녹아요.** 납땜이 끝나면 인두기를 거치대에 꽂고 폼보드를 꺼내요.',
  why:'납땜한 자리를 윗면으로 접으면 앞면이 평평해서 판에 골고루 닿아요. 어느 쪽이 A여도 괜찮아요. 충전대 판 1과 판 2가 이어져 있거든요.',
  check:'쉴드에 꽂기 전에, 멀티미터 **Ω 2**로 A와 B 사이를 재서 **"1"(안 통함)**이에요.',
  cam:[-190,150,-150,-42,8,24],show:['floor','wood','bBase','bLay','bFace','stA','stB','fdA','fdB','iron'],
  anim(t,c){const k=c.loop(t,10),P=Math.PI/2;['A','B'].forEach((n,i)=>{const g=c.P('st'+n),h=g.userData.home.p,m=c.ease(k,3.6+.3*i,5.4+.3*i)-c.ease(k,9.4,10),x0=-110+24*i;g.position.set(c.lerp(x0,h.x,m),c.lerp(5.6,h.y,m)+34*Math.sin(Math.PI*m),c.lerp(30,h.z,m));g.rotation.x=P*(1-m);c.P('fd'+n).rotation.x=P*c.ease(k,6,7)*(k<9.4?1:1-c.ease(k,9.4,9.9));});
    const a=c.ease(k,.2,.8)-c.ease(k,1.4,1.7),b=c.ease(k,1.8,2.3)-c.ease(k,2.9,3.4);c.P('iron').position.set(k<1.75?-110:-86,8+46*(1-Math.max(a,b)),46);c.show('iron',k<4);},
  labels:[{at:[-98,5,70],text:'나무판 위에서',tone:'act',off:[30,-104]},{at:[0,31,10],text:'윗면으로 20mm 접기',off:[-30,-82]},{at:[0,3,0],text:'사이 11mm',off:[-40,56]}]},
 {title:'블록을 로봇 앞에 붙이기',do:['**점선을 범퍼 맨 앞**에 맞추고, 뒤 20mm를 쉴드 앞 빈자리에 폼 양면테이프로 붙여요.','위에서 봐서 블록 앞면이 로봇 앞뒤와 **직각**인지 봐요.','23번 줄에 **빨강(A, 1kΩ)은 V**, **파랑(B)은 S**, **검정(10kΩ)은 G**가 꽂혀 있는지 봐요.'],
  table:[['자로 재서 적기','기준'],['범퍼 맨 앞 → 블록 앞면','약 40mm'],['바퀴축 → 블록 앞면','0.12m로 가정 중. **실제 값**을 적기'],['바닥 → 동테이프 아래·위','47~77mm 예상(미확인). **20~100mm 안**이어야 함']],
  why:'블록 앞면이 로봇에서 제일 먼저 닿는 곳이에요. 프로그램은 "바퀴축에서 앞면까지"를 알아야 충전대까지 남은 거리를 맞게 계산해요.',
  check:'손으로 살짝 밀어도 안 흔들려요. 흔들리면 판 **밑에도** 40 × 40 조각을 하나 붙여 위아래로 끼워요(배터리에는 안 닿게).',
  cam:[-215,115,-165,-8,-16,66],show:['floor7','r7','bBase','bLay','bFace','stA','stB','fdA','fdB','w7','d40','d120'],
  anim(t,c){const k=c.loop(t,8),s=1-c.ease(k,.4,2);['bBase','bLay','bFace','stA','stB'].forEach(n=>c.move(n,0,55*s,-45*s));c.show('w7',k>2.4);c.show('d40',k>3);c.show('d120',k>3.8);},
  labels:[{at:[-27,16,20],text:'40mm',tone:'ok',off:[-30,82]},{at:[-84,-14.5,50],text:'0.12m? 재기',tone:'ok',off:[44,50]},{at:[-14,16,80],text:'A → 3.3V',off:[50,-66]},{at:[0,26,0],text:'블록 앞면',tone:'act',off:[-30,-66]}]},
 {title:'손으로 대 보고 전압 재기',do:['ESP32를 **USB로만** 켜요. 모터 전원 스위치는 꺼 둬요.','멀티미터 **V⎓ 20**, 빨강은 **GPIO23의 S 핀**, 검정은 **G 핀**이에요.','블록을 손으로 **판 1에만, 판 2에만, 가운데**에 차례로 대 봐요.'],
  table:[['이렇게 나오면','볼 곳'],['떨어짐 **0V 근처**, 닿음 **약 2.9~3.0V**','정상'],['닿아도 0V','A 선의 1kΩ, 3.3V(V 핀), 동테이프가 눌렸는지'],['떨어져도 3V','10kΩ이 빠졌거나 A와 B가 서로 닿음']],
  why:'3.3V가 다 안 나오는 것이 맞아요. 1kΩ과 10kΩ이 전압을 나눠 가져서 조금 낮아요.',
  check:'세 곳 모두 닿으면 **약 2.9~3.0V**, 떼면 **0V 근처**예요. Pi가 켜져 있으면 `/dock_contact`도 true/false로 바뀌어요.',
  cam:[40,165,250,32,6,20],show:['floor7','dk8','bBase','bLay','bFace','stA','stB','fdA','fdB','m8','v0','v3'],
  anim(t,c){const k=c.loop(t,12),i=Math.floor(k/4),q=k-4*i,e=[-19,19,0][i],s=1-c.ease(q,.2,1.2)+c.ease(q,3,3.8),on=s<.004;['bBase','bLay','bFace','stA','stB'].forEach(n=>c.move(n,e,0,.4+45*s));c.show('v3',on);c.show('v0',!on);},
  labels:[{at:[-24,48,1],text:'판 1',off:[-66,-30]},{at:[24,48,1],text:'판 2',off:[-10,-64]},{at:[92,60,32],text:'GPIO23 ↔ G',tone:'ok',off:[0,-28]}]},
 {title:'"닿음"이 곧 성공은 아니에요',do:['로봇이 닿고 멈추면 **건드리지 않아요.**','블록 가운데와 판 가운데가 옆으로 몇 cm 어긋났는지 **자**로 재요.','차체 옆선이 충전대 축에서 몇 도 틀어졌는지 **각도기**로 재요.'],
  table:[['성공하려면 모두','기준'],['옆으로 어긋남','**2cm 이하**'],['각도','**10° 이하**'],['날개','판보다 **먼저 닿지 않음**']],
  why:'접점 신호는 "전기가 이어졌다"만 알려 줘요. 비뚤어졌는지는 몰라요. 실제로 충전하는 로봇이라면 비뚤어진 채로는 못 쓰니, 사람이 자로 확인한 것만 성공으로 세요.',
  quiz:{q:'`/dock_contact`가 true로 떴는데 재 보니 옆으로 1cm, 각도 13°였어요. 성공일까요?',a:'실패로 적어요. 옆은 괜찮지만 각도가 10°를 넘었어요. 기록은 "접점 닿음, 각도 13°"로 남겨요.'},
  cam:[0,440,72,0,0,62],show:['floor','low','rob','b4','axR','band','fan','c1','c2','c3','c4'],
  anim(t,c){const k=c.loop(t,14),i=Math.min(3,Math.floor(k/3.5)),q=k-3.5*i,s=1-c.ease(q,.2,1.2)+c.ease(q,3,3.5),e=[10,30,0,0][i],a=[0,0,5,15][i]*Math.PI/180;c.put(e,a,40,70*s);['c1','c2','c3','c4'].forEach((n,j)=>c.show(n,j===i&&q>1.2&&q<3.1));c.show('band',i<2);c.show('fan',i>1);},
  labels:[{at:[0,81,10],text:'초록 안이면 통과',tone:'ok',off:[-110,-44]}]}
]});
