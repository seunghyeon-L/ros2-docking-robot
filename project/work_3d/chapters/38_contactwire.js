/* 접점 선 만들기(마지막 납땜). 단위 mm, 선 길이는 화면에 맞게 줄임. 근거: 주말_하드웨어_안내.md 5-3 (e), 6-6 2번.
   쉴드에 나사 단자가 없어서(12/13 실물 확인) 10kΩ은 B 선과 검정 점퍼 반쪽 사이에 납땜한다. */
{
const PI=Math.PI,RED=0xd2413a,BLU=0x2566c8,BLK=0x23272b,TIN=0xdde2e6,COP=0xd07a3c,CU=0xc9713a,Y=1.25,AZ=-12,BZ=8,GZ=21,JB=-8,QZ=12.6;                       // QZ: 10kΩ이 놓이는 줄
const geo=(c,n,pts,r=.6)=>{const m=c.P(n);m.geometry.dispose();m.geometry=new c.T.TubeGeometry(new c.T.CatmullRomCurve3(pts.map(p=>Array.isArray(p)?new c.T.Vector3(...p):p),false,'catmullrom',.5),40,r,8);};
const probe=(c,n,p,rot,end)=>{const V=c.T.Vector3,g=c.P(n);g.position.set(...p);g.rotation.set(...rot);g.updateMatrix();geo(c,n+'w',[new V(0,30,0).applyMatrix4(g.matrix),new V(0,37,0).applyMatrix4(g.matrix),...end]);};
const pop=(c,n,k)=>{const m=c.P(n);m.visible=k>.02;m.scale.copy(m.userData.home.s).multiplyScalar(Math.max(.05,k));};
const A=['aH','aW','aR'],B=['bH','bW','bR','gH'],METER=['meter','slide','dial','prR','prB','prRw','prBw'];
GUIDE.add({id:'contactwire',title:'접점 선 만들기 (마지막 납땜)',guide:'하드웨어 안내서 5-3 (e)',
cam:[-2,146,106,-2,0,3],
base:['bench'],
build(c){
  const T=c.T;c.box(230,3,190,0xd9c3a0,[10,-1.5,0],{name:'bench',rough:.95});
  const tube=(n,L,pos)=>{const g=c.group(n,pos),m=new T.Mesh(new T.CylinderGeometry(1.75,1.75,L,24,1,true).rotateZ(PI/2),c.mat(0x3f4952,{double:true,rough:.5}));g.add(m);return g;};
  const head=(g,x,z)=>{c.box(14,2.5,2.5,0x22262a,[x-7,Y,z],{parent:g});c.box(3,.1,1.1,0xb9c0c6,[x-4.8,Y+1.27,z],{parent:g,metal:.7});};
  const bare=(g,x0,x1,z,col=TIN,y=Y)=>c.cyl(.42,Math.abs(x1-x0),col,[(x0+x1)/2,y,z],{parent:g,axis:'x',metal:.8,rough:.25});
  /* 저항: 몸통 길이 6.5, 색띠. 다리는 따로 */
  const body=(g,x,z,b)=>{c.cyl(1.2,6.5,0xd8b98a,[x,Y,z],{parent:g,axis:'x',rough:.5});b.forEach((k,i)=>c.cyl(1.26,.7,k,[x-2+i*1.25,Y,z],{parent:g,axis:'x'}));};
  const K1=[0x6b3e1c,0x111111,0xc62828,0xc9a227],K10=[0x6b3e1c,0x111111,0xe07b1a,0xc9a227];
  /* A 선: 빨강 반쪽 - 1kΩ - 빨강 반쪽 */
  const aH=c.group('aH');head(aH,-48,AZ);c.cyl(.75,20,RED,[-38,Y,AZ],{parent:aH,axis:'x'});bare(aH,-28,-23,AZ);
  const aR=c.group('aR');body(aR,-13,AZ,K1);c.cyl(.28,22,0xc9d0d6,[-13,Y+.65,AZ],{parent:aR,axis:'x',metal:.8});
  const aW=c.group('aW');bare(aW,-3,2,AZ);c.wire([[2,Y,AZ],[14,Y,AZ],[24,Y,AZ]],.75,RED,{parent:aW});bare(aW,24,29,AZ);
  for(const [n,x,z] of [['aJ1',-24.5,AZ],['aJ2',-1.5,AZ]])c.sphere(1,TIN,[x,Y+.35,z],{name:n,metal:.85,rough:.16,scale:[2.3,.85,.8]});
  tube('aT',32,[-13,Y+.2,AZ]);
  /* B 선: 파랑 반쪽 둘과 10kΩ 다리가 한 점에서 만남. 10kΩ의 다른 다리는 검정 반쪽에 */
  const bH=c.group('bH');head(bH,-48,BZ);c.cyl(.75,36,BLU,[-30,Y,BZ],{parent:bH,axis:'x'});bare(bH,-12,-6.5,BZ);
  const bW=c.group('bW');bare(bW,-9.5,-4,BZ+.75);c.wire([[-4,Y,BZ+.75],[8,Y,BZ+.4],[24,Y,BZ]],.75,BLU,{parent:bW});bare(bW,24,29,BZ);
  const bR=c.group('bR');body(bR,-22,QZ,K10);c.wire([[-18.7,Y,QZ],[-15.5,Y,QZ-.2],[-13.4,Y+.5,BZ+2.2],[-11.5,Y+.8,BZ+.6],[-6.5,Y+.8,BZ+.4]],.28,0xc9d0d6,{parent:bR,metal:.8,seg:50});c.cyl(.28,7,0xc9d0d6,[-28.5,Y+.5,QZ],{parent:bR,axis:'x',metal:.8});
  const gH=c.group('gH');head(gH,-48,GZ);c.wire([[-48,Y,GZ],[-43,Y,GZ-1],[-38.5,Y,QZ+1.5],[-34,Y,QZ]],.75,BLK,{parent:gH});bare(gH,-34,-29,QZ);
  c.sphere(1,TIN,[JB,Y+.5,BZ+.4],{name:'bJ',metal:.85,rough:.16,scale:[2.4,1,1.25]});c.sphere(1,TIN,[-31,Y+.3,QZ],{name:'gJ',metal:.85,rough:.16,scale:[2.2,.85,.8]});
  tube('bT',14,[JB,Y+.3,BZ+.4]);tube('gT',22,[-25,Y+.2,QZ]);
  /* 동테이프 50x5와 뒷종이, 나무판 */
  c.box(66,.8,46,0xc9a878,[52,.4,-2],{name:'wood',rough:1});
  for(const [n,z] of [['tpA',AZ],['tpB',BZ]]){const g=c.group(n);c.box(50,.15,7,0xf6f2e6,[49,.9,z],{parent:g,rough:1});c.box(50,.15,5,CU,[49,1.02,z],{parent:g,metal:.6});}
  for(const [n,z] of [['jA',AZ],['jB',BZ]])c.sphere(1,TIN,[27.5,1.25,z],{name:n,metal:.85,rough:.16,scale:[2.6,.75,1.3]});
  /* 이름표 */
  for(const [n,s,z,k] of [['t33','3.3V (V)',AZ,'#c8372d'],['t23','GPIO23 (S)',BZ,'#2566c8'],['tg','GND (G)',GZ,'#23272b']])c.text(s,15,4,[-71,.1,z],{name:n,bg:k});
  /* 자르기 장면: 자르기 전 점퍼 세 가닥. 가운데 x=0 */
  [['r',RED,-14],['b',BLU,0],['k',BLK,14]].forEach(([n,k,z])=>{for(const s of [-1,1]){const g=c.group('c'+n+(s<0?'L':'R'),[0,0,z]);c.cyl(.75,34,k,[s*17,Y,0],{parent:g,axis:'x'});const h=c.group('c'+n+(s<0?'Lh':'Rh'),[0,0,0],{parent:g});c.cyl(.75,5,k,[s*36.5,Y,0],{parent:h,axis:'x'});c.box(14,2.5,2.5,0x22262a,[s*46,Y,0],{parent:h});}});
  for(const z of [-14,0,14])c.box(.4,.12,7,0xd9590f,[0,.1,z],{name:'mk'});for(const z of [-14,0])c.box(.4,.12,7,0xd9590f,[34,.1,z],{name:'mk2'});
  /* 저항 재기 장면 */
  for(const [n,z,k] of [['r1',-9,K1],['r10',11,K10]]){const g=c.group(n,[-26,0,z]);g.scale.setScalar(1.8);c.cyl(1.2,6.5,0xd8b98a,[0,Y,0],{parent:g,axis:'x',rough:.5});k.forEach((q,i)=>c.cyl(1.26,.7,q,[-2+i*1.25,Y,0],{parent:g,axis:'x'}));c.cyl(.28,30,0xc9d0d6,[0,Y,0],{parent:g,axis:'x',metal:.8});}
  const ir=c.group('iron');c.cyl(.28,7,0xc7ccd1,[0,3.5,0],{parent:ir,r2:1.5,metal:.7});c.cyl(1.5,9,0xaeb5bb,[0,11.5,0],{parent:ir,metal:.7});c.cyl(2.6,16,0x2b5b88,[0,24,0],{parent:ir});c.cyl(.36,1.6,0xf4f7f9,[0,.8,0],{parent:ir,r2:.66,metal:.95,rough:.12});
  /* 멀티미터 SMG M300: 다이얼 20 */
  const me=c.group('meter');c.box(32,7,44,0x343a40,[0,3.5,0],{parent:me});c.box(26,.3,11,0xc3cdb4,[0,7.1,-14],{parent:me});
  for(const [n,s,w,x] of [['l1','1',6,-9],['lk','1.00',17,2],['lz','0.00',17,2],['lt','10.0',17,2]])c.text(s,w,8.8,[x,7.4,-14],{parent:me,name:n,color:'#14181b'});
  c.box(27,.3,3.4,0x14181b,[0,7.1,-2],{parent:me});['V~','V=','A=','Ω'].forEach((s,i)=>c.text(s,5,3.6,[-9.6+i*6.4,7.2,-6.4],{parent:me,color:s==='Ω'?'#ffd166':'#dfe5e9'}));c.box(4,1.6,3,0xffd166,[9.6,7.7,-2],{parent:me,name:'slide'});
  [['2',45],['20',90],['200',135],['500',180],['OFF',-90]].forEach(([s,a])=>{const r=a*PI/180;c.text(s,5,3.6,[Math.sin(r)*10.4,7.2,10.5-Math.cos(r)*9.4],{parent:me,color:s==='20'?'#ffd166':'#dfe5e9'});});
  const di=c.group('dial',[0,7,10.5],{parent:me,rot:[0,-PI/2,0]});c.cyl(6.4,2.2,0x1b1f23,[0,1.1,0],{parent:di});c.box(1.3,.5,5.4,0xffd166,[0,2.4,-3.4],{parent:di});
  for(const [n,k] of [['prR',0xc8372d],['prB',BLK]]){const g=c.group(n);c.cyl(.12,3,0xd5dade,[0,1.5,0],{parent:g,r2:.5,metal:.8});c.cyl(.5,5,0xd5dade,[0,5.5,0],{parent:g,metal:.8});c.cyl(1.9,22,k,[0,19,0],{parent:g});c.cyl(2.6,1.2,k,[0,9,0],{parent:g});c.wire([[0,0,0],[0,1,0]],.6,k,{name:n+'w'});}
},
steps:[
 {title:'무엇을 만드나: 선 두 개',do:['**A 선(빨강):** 검은 머리 → **1kΩ** → 동테이프 A','**B 선(파랑):** 검은 머리 → 동테이프 B. 가운데에서 **10kΩ**이 갈라져 **검정** 검은 머리로 가요.','로봇이 충전대에 닿으면 A와 B가 충전대의 동테이프로 이어져서, ESP32가 "닿음"을 알아요.'],
  table:[['검은 머리','나중에 꽂을 곳 (쉴드 23번 줄)'],['빨강','**V** (3.3V)'],['파랑','**S** (GPIO23)'],['검정','**G** (GND)']],
  why:'1kΩ은 동테이프가 다른 금속에 닿아도 전기가 조금만 흐르게 막아요. 10kΩ은 안 닿았을 때 값이 혼자 흔들리지 않게 0V로 붙잡아요.',
  check:'그림에서 저항이 어느 선에 들어가는지 찾을 수 있어요. 색이 없으면 다른 색을 써도 되지만 종이에 적어요.',
  show:['bench','aH','aW','aT','bH','bW','bT','gH','gT','tpA','tpB','jA','jB','t33','t23','tg'],
  labels:[{at:[-13,3,AZ],text:'속에 1kΩ',tone:'act',off:[0,-44]},{at:[-26,3,QZ],text:'속에 10kΩ',tone:'act',off:[10,62]},{at:[56,1.2,AZ],text:'동테이프 A',off:[-10,-36]},{at:[56,1.2,BZ],text:'동테이프 B',off:[-10,42]}]},
 {title:'저항 두 개 재기',do:['키트에서 **1kΩ 1개, 10kΩ 1개**를 꺼내요.','멀티미터를 **Ω, 다이얼 20**에 놓아요.','저항 양쪽 다리에 침을 하나씩 대요. 저항은 앞뒤가 없어요.'],
  table:[['저항','화면 (다이얼 20)'],['1kΩ','**1.0 근처**'],['10kΩ','**10.0 근처**']],
  why:'둘은 색띠만 조금 달라요. 바꿔 넣으면 닿아도 전압이 절반쯤만 올라가서 ESP32가 "닿음"을 못 알아봐요.',
  warn:'양손으로 쇠 다리를 같이 잡으면 값이 조금 달라져요. 저항을 책상에 놓고 재요.',
  check:'잰 저항 옆에 1k, 10k라고 적어 두었어요.',
  cam:[8,94,72,8,0,0],show:['bench','r1','r10',...METER,'lk','lt'],
  anim(t,c){const k=c.loop(t,7),e=c.ease(k,3,3.9)-c.ease(k,6.2,7),z=c.lerp(-9,11,e),h=6*Math.sin(PI*e),q=k<3||k>6.95;c.P('meter').position.set(40,0,0);c.show('lk',k<3);c.show('lt',k>3.9&&k<6.2);probe(c,'prR',[-47,2.8+h,z],[.35,0,.35],[[-40,30,-30],[0,14,-40],[34,4,-24]]);probe(c,'prB',[-5,2.8+h,z],[.5,0,-.55],[[26,22,34],[40,5,34],[40,4,21]]);},
  labels:[{at:[-26,4,-9],text:'1kΩ → 1.0',tone:'ok',off:[0,-46]},{at:[-26,4,11],text:'10kΩ → 10.0',tone:'ok',off:[0,50]}]},
 {title:'점퍼선 자르고 벗기기',do:['**빨강, 파랑, 검정** 점퍼선을 가운데에서 반으로 잘라요.','빨강과 파랑은 **반쪽 하나의 검은 머리도 잘라 내요.** 동테이프에 붙일 쪽이에요.','검정은 **반쪽 하나만** 써요. 나머지는 예비예요.','자른 끝을 모두 **5mm** 벗기고, 꼬아서 납을 얇게 먹여요.'],
  why:'검은 머리가 남은 쪽은 쉴드 핀에 꽂고, 머리가 없는 쪽은 동테이프에 납땜해요.',
  check:'빨강 2개(머리 있는 것, 없는 것), 파랑 2개(있는 것, 없는 것), 검정 1개(있는 것)예요. 모두 **5가닥**이에요.',
  cam:[0,116,86,0,0,2],show:['bench',...['r','b','k'].flatMap(n=>['c'+n+'L','c'+n+'R','c'+n+'Lh','c'+n+'Rh']),'mk','mk2'],
  anim(t,c){const e=c.ease,k=c.loop(t,9),bk=e(k,8.1,8.8);['r','b','k'].forEach((n,i)=>{const a=e(k,.8+i*.6,1.6+i*.6)*(1-bk);c.move('c'+n+'L',-5*a,0,0);c.move('c'+n+'R',5*a,0,0);if(n!=='k')c.move('c'+n+'Rh',9*e(k,3.6+i*.6,4.4+i*.6)*(1-bk),0,0);});c.fade('ckR',1-.8*e(k,5.4,6.2)*(1-bk));c.show('mk',k<1.2);c.show('mk2',k>2.8&&k<4.4);},
  labels:[{at:[-46,2,-14],text:'쉴드에 꽂는 쪽',tone:'ok',off:[20,-40]},{at:[46,2,-7],text:'머리도 잘라 내기',tone:'act',off:[-10,-64]},{at:[30,2,14],text:'예비로 보관',off:[16,50]}]},
 {title:'A 선: 빨강 사이에 1kΩ 잇기',do:['1kΩ의 양쪽 다리를 **10mm씩** 남기고 잘라요.','수축튜브 **30mm**를 빨강 선에 **먼저** 끼워 멀리 밀어 둬요.','빨강 끝과 저항 다리를 **5mm 겹쳐** 나란히 놓고 1~2초 녹여 붙여요. 양쪽 다 해요.','식으면 살짝 당겨 보고, 튜브를 **저항까지 덮어** 줄여요.'],
  why:'모터 케이블을 이을 때와 같은 방법이에요. 저항은 어느 쪽으로 넣어도 똑같아요.',
  warn:'튜브 먼저예요. 저항 몸통에 인두를 대지 않아요.',
  check:'당겨도 안 빠지고, 은색이 안 보여요.',
  cam:[-12,58,44,-12,0,AZ+2],show:['bench',...A,'aJ1','aJ2','aT','iron'],
  anim(t,c){const e=c.ease,k=c.loop(t,11),bk=e(k,10.1,10.9),r=e(k,1.4,2.4)*(1-bk),j1=e(k,3.3,4)*(1-bk),j2=e(k,5.2,5.9)*(1-bk),s=e(k,7.4,8.8)*(1-bk),on=e(k,2.6,3.2)-e(k,6.1,6.8),mv=e(k,4.3,5),ir=c.P('iron');c.move('aR',0,16*(1-r),0);pop(c,'aJ1',j1);pop(c,'aJ2',j2);c.P('aT').position.x=c.lerp(14,-13,s);ir.rotation.set(-.8,0,.3);ir.position.set(c.lerp(-24.5,-1.5,mv),Y+1.2+17*(1-on)+5*Math.sin(PI*mv),AZ-.5-9*(1-on));},
  labels:[{at:[-13,2.5,AZ],text:'1kΩ',tone:'act',off:[0,64]},{at:[14,2.8,AZ],text:'튜브 먼저',tone:'ok',off:[14,-50],when:t=>t%11<7.4},{at:[-34,2,AZ],text:'머리 있는 빨강',off:[0,46]}]},
 {title:'B 선: 파랑 둘과 10kΩ을 한곳에',do:['10kΩ의 양쪽 다리를 **10mm씩** 남기고 잘라요.','튜브 **15mm**를 머리 없는 파랑에, **30mm**를 검정 선에 먼저 끼워요.','**파랑 둘과 10kΩ 다리 하나**를 나란히 겹쳐 한 번에 붙여요. 세 가닥이 한 점에서 만나요.','10kΩ의 **다른 다리**에는 검정 선을 붙여요.','당겨 보고, 튜브 두 개를 덮어 줄여요. 은색이 남으면 **절연테이프**로 감아요.'],
  why:'파랑은 "닿음" 신호가 가는 길이고, 10kΩ과 검정은 그 길을 평소에 0V로 묶어 두는 끈이에요.',
  warn:'세 가닥을 한 번에 잡기 어려우면 **파랑 둘을 먼저** 붙이고, 식은 뒤 10kΩ 다리를 얹어 다시 녹여요.',
  check:'세 가닥이 납 하나로 뭉쳐 있고, 은색이 안 보여요. 검정이 파랑에 **바로** 닿은 곳은 없어요.',
  cam:[-24,66,54,-24,0,BZ+4],show:['bench',...B,'bJ','gJ','bT','gT','iron'],
  anim(t,c){const e=c.ease,k=c.loop(t,12),bk=e(k,11.1,11.9),w=e(k,.6,1.6)*(1-bk),r=e(k,1.8,2.8)*(1-bk),j1=e(k,3.7,4.5)*(1-bk),j2=e(k,6.2,7)*(1-bk),s=e(k,8.3,9.6)*(1-bk),on=e(k,3,3.6)-e(k,7.2,7.9),mv=e(k,5,5.8),ir=c.P('iron');c.move('bW',14*(1-w),0,0);c.move('bR',0,15*(1-r),5*(1-r));pop(c,'bJ',j1);pop(c,'gJ',j2);c.P('bT').position.x=c.lerp(14+14*(1-w),JB,s);const g=c.P('gT');g.position.set(c.lerp(-54,-25,s),Y+.2,c.lerp(GZ,QZ,s));c.show('gT',s>.15);
    ir.rotation.set(-.85,0,-.2);ir.position.set(c.lerp(JB,-31,mv),Y+1.4+17*(1-on)+5*Math.sin(PI*mv),c.lerp(BZ,QZ-.3,mv)-9*(1-on));},
  labels:[{at:[JB,2.6,BZ],text:'세 가닥이 만나는 곳',tone:'act',off:[60,-56]},{at:[-22,2.6,QZ],text:'10kΩ',tone:'act',off:[20,58]},{at:[-52,2.6,GZ],text:'검정 → GND',off:[10,48]}]},
 {title:'동테이프에 선 납땜하기',do:['**50mm** 동테이프 2조각을 뒷종이째 **나무판** 위에 놓아요.','동테이프 한쪽 끝에 납을 **조금 먼저** 녹여 둬요.','머리 없는 **빨강 끝**을 그 납 위에 올리고 **1~2초** 눌러 붙여요.','**파랑 끝**도 다른 조각에 똑같이 해요.'],
  why:'나중에 이 동테이프를 로봇 앞 블록에 붙여요. 폼에 붙인 뒤 납땜하면 폼이 녹아서, 지금 해 두는 거예요.',
  warn:'얇은 동테이프는 금방 뜨거워져요. 오래 대면 접착제가 타고 연기가 나요. 창문을 열고 짧게 대요.',
  check:'납이 동테이프에 납작하게 퍼져 있고, 살짝 당겨도 안 떨어져요. 이제 **인두 플러그를 뽑아요.**',
  cam:[40,66,54,40,0,-2],show:['bench','wood','tpA','tpB','aW','bW','jA','jB','iron'],
  anim(t,c){const e=c.ease,k=c.loop(t,10),bk=e(k,9.1,9.9),a=e(k,1.2,1.9)*(1-bk),w=e(k,2.4,3.3)*(1-bk),a2=e(k,5,5.7)*(1-bk),w2=e(k,6.1,7)*(1-bk),on=e(k,.5,1.1)-e(k,4,4.4)+e(k,4.4,4.9)-e(k,7.8,8.4),mv=e(k,4,4.8),ir=c.P('iron');pop(c,'jA',a);pop(c,'jB',a2);c.move('aW',-9*(1-w),9*(1-w),0);c.move('bW',-9*(1-w2),9*(1-w2),0);ir.rotation.set(-.75,0,-.45);ir.position.set(28,2+15*(1-on),c.lerp(AZ,BZ,mv)-.6-7*(1-on));},
  labels:[{at:[60,1.2,AZ],text:'동테이프 A (빨강)',tone:'act',off:[0,-44]},{at:[60,1.2,BZ],text:'동테이프 B (파랑)',tone:'act',off:[0,46]}]},
 {title:'다 만든 뒤 네 번 재기',do:['멀티미터는 **Ω, 다이얼 20** 그대로예요.','아래 표의 두 곳에 침을 하나씩 대요. 검은 머리에는 핀헤더 핀을 꽂고 대면 쉬워요.','맞으면 동테이프를 구기지 않게 잠깐 치워 둬요.'],
  table:[['재는 곳','정상'],['빨강 머리 – 동테이프 A','**1.0 근처**'],['파랑 머리 – 동테이프 B','**0.00**'],['파랑 머리 – 검정 머리','**10.0 근처**'],['동테이프 A – 동테이프 B','**"1"** (안 이어짐)']],
  why:'저항이 제자리에 들어갔는지, 이음이 끊기지 않았는지를 한 번에 볼 수 있어요.',
  check:'네 줄이 모두 맞아요. **이제 조립에 필요한 납땜은 끝이에요!**',
  cam:[2,132,98,2,0,-12],show:['bench','aH','aW','aT','bH','bW','bT','gH','gT','tpA','tpB','jA','jB',...METER,'l1','lk','lz','lt'],
  anim(t,c){const D=2.8,L=[[[-55,AZ],[60,AZ],'lk'],[[-55,BZ],[60,BZ],'lz'],[[-55,BZ],[-55,GZ],'lt'],[[60,AZ],[60,BZ],'l1']],u=c.loop(t,4*D),q=Math.floor(u/D),e=c.ease(u-q*D,0,.8),p=L[(q+3)%4],w=L[q],h=7*Math.sin(PI*e),f=j=>[c.lerp(p[j][0],w[j][0],e),c.lerp(p[j][1],w[j][1],e)],a=f(0),b=f(1);c.P('meter').position.set(4,0,-48);['l1','lk','lz','lt'].forEach(n=>c.show(n,e>.99&&n===w[2]));
    probe(c,'prR',[a[0],2.6+h,a[1]],[-.15,0,.5],[[-60,30,-40],[-34,10,-58],[-8,4,-52]]);probe(c,'prB',[b[0],2.2+h,b[1]],[.25,0,-.5],[[70,28,-24],[44,10,-50],[19,4,-48]]);},
  labels:[['빨강 머리–A: 1.0'],['파랑 머리–B: 0.00'],['파랑–검정 머리: 10.0'],['A–B: "1"']].map(([s],q)=>({at:[4,9,-70],text:s,tone:'ok',off:[0,-30],when:t=>{const u=t%11.2;return Math.floor(u/2.8)===q&&u-q*2.8>.8;}}))}
]});
}
