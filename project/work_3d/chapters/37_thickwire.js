/* 모터 드라이버 TB6612에 굵은 선 2곳. 단위 mm. 근거: 주말_하드웨어_안내.md 5-3 (b), 5-4 W2·W7-0.
   보드 자리는 12/13 실물 앞뒤 사진대로: 글자 TB6612FNG가 바로 보이게 놓으면(금색 콘덴서가 위) 왼쪽 줄 위→아래가 VM VCC GND AO1 AO2 BO2 BO1 GND. */
{
const PI=Math.PI,P=2.54,X=7.62,pz=i=>(i-3.5)*P,TIN=0xdde2e6,COP=0xd07a3c,RED=0xc8372d,BLK=0x23272b,J=1.15;   // J: 핀에서 모서리 쪽으로 선이 붙는 거리
const geo=(c,n,pts,r=.6)=>{const m=c.P(n);m.geometry.dispose();m.geometry=new c.T.TubeGeometry(new c.T.CatmullRomCurve3(pts.map(p=>Array.isArray(p)?new c.T.Vector3(...p):p),false,'catmullrom',.5),40,r,8);};
const probe=(c,n,p,rot,end)=>{const V=c.T.Vector3,g=c.P(n);g.position.set(...p);g.rotation.set(...rot);g.updateMatrix();geo(c,n+'w',[new V(0,30,0).applyMatrix4(g.matrix),new V(0,37,0).applyMatrix4(g.matrix),...end]);};
const grow=(m,g)=>{m.visible=g>.01;m.scale.set(.5+.5*g,Math.max(.03,g),.5+.5*g);};
/* 구리 가닥: tw=꼬인 정도, sp=퍼진 정도. x0에서 -x쪽으로 len */
const strands=(c,x0,len,tw,sp,y,z)=>c.parts.sw.forEach((m,i)=>{const p=[];for(let k=0;k<=10;k++){const u=k/10,a=i/7*PI*2+tw*u,r=.36+sp*u*u*(1+.5*(i%3));p.push(new c.T.Vector3(x0-len*u,y+r*Math.cos(a),z+r*Math.sin(a)));}m.geometry.dispose();m.geometry=new c.T.TubeGeometry(new c.T.CatmullRomCurve3(p),14,.21,7);});
const RL=['lr','lre','lrc'],BL=['lb','lbe','lbc'],WY=1.1,RZ=-7,BZ=7;
const METER=['meter','slide','dial','prR','prB','prRw','prBw'];
GUIDE.add({id:'thickwire',title:'모터 드라이버에 굵은 선 납땜',guide:'하드웨어 안내서 5-3',
cam:[0,42,30,0,2,0],
base:['bench','bd'],
build(c){
  const T=c.T;
  c.box(190,3,150,0xd9c3a0,[10,-1.5,0],{name:'bench',rough:.95});
  const tubeY=(par,h,r,color,o={})=>{const m=new T.Mesh(new T.CylinderGeometry(r,r,h,24,1,true),c.mat(color,{double:true,rough:.5,...o}));m.position.y=h/2;par.add(m);return m;};
  /* 보드: 부품 면이 위, 긴 핀이 위 */
  const bd=c.group('bd',[0,1.2,0]),q={parent:bd};c.box(21,1.6,21,0xb5392b,[0,.8,0],{...q,rough:.8});
  for(const s of [-1,1]){for(let i=0;i<8;i++){c.box(2.3,2.5,2.34,0x1d2023,[s*X,2.85,pz(i)],q);c.box(.64,11,.64,0xd9b24c,[s*X,4.4,pz(i)],{...q,metal:.6});}c.box(1.8,2.1,20,0x1d2023,[s*X,2.85,0],q);}
  c.cyl(.9,.1,0x2a1512,[0,1.63,-9.2],q);c.box(3.8,2,3,0xd9a441,[0,2.6,-6.4],q);for(const s of [-1,1])c.box(.8,1,2.6,0xc9ced2,[s*2.3,2.1,-6.4],{...q,metal:.6});
  c.box(5.2,1.1,8,0x1b1d20,[0,2.2,1],q);for(let i=0;i<11;i++)c.box(7.6,.25,.35,0xc9ced2,[0,1.75,-2.6+i*.72],{...q,metal:.6});c.text('TB6612FNG',8.4,1.9,[0,1.66,7.2],q);
  /* 핀 이름표(실물 앞면에는 글자가 없음) */
  for(const [s,i,color] of [['VM',0,'#c8372d'],['VCC',1,'#7a828a'],['GND',2,'#7a828a'],['GND',7,'#23272b']])c.text(s,4.8,2.1,[-13.2,.12,pz(i)],{name:'nm',bg:color});
  for(const [s,i] of [['PWMA',0],['GND',7]])c.text(s,4.8,2.1,[13.2,.12,pz(i)],{name:'nm',bg:i?'#23272b':'#7a828a'});
  for(const [n,i,col] of [['ringV',0,RED],['ringG',7,0x3c8dff]]){const m=new T.Mesh(new T.TorusGeometry(1.9,.22,10,36),c.mat(col));m.rotation.x=PI/2;m.position.set(-X,11.4,pz(i));c.group(n).add(m);}
  /* 붙일 선: 원점이 검은 플라스틱 윗면 높이의 핀 자리. 벗긴 끝이 아래, 선은 위에서 내려옴 */
  for(const [n,i,k,s] of [['wV',0,RED,-1],['wG',7,BLK,1]]){const g=c.group(n,[-X,5.4,pz(i)+s*J]);c.cyl(.62,5,TIN,[0,2.6,0],{parent:g,metal:.85,rough:.2});c.wire([[0,5,0],[0,13,0],[-1,22,s*1],[-7,30,s*4],[-18,34,s*7]],1.05,k,{parent:g});
    const t=c.group(n+'t',[-X,5.4,pz(i)+s*J*.75]);tubeY(t,8,1.9,0x3a434b);
    c.sphere(1,TIN,[-X,7.9,pz(i)+s*.55],{name:n+'b',metal:.85,rough:.16,scale:[.85,2.1,1.15]});}
  c.sphere(1,TIN,[-X,7.9,pz(0)-.35],{name:'tin1',metal:.85,rough:.16,scale:[.55,1.7,.5]});
  /* 나무판에 절연테이프로 고정 */
  for(const z of [-1,1])c.box(34,.18,3.2,0x2a2e33,[4,1.3,z*12],{name:'fix',rough:.6});c.box(4.4,.18,15,0x2a2e33,[11.6,3,0],{name:'fix0',rough:.6});
  const ir=c.group('iron');c.cyl(.28,7,0xc7ccd1,[0,3.5,0],{parent:ir,r2:1.5,metal:.7});c.cyl(1.5,9,0xaeb5bb,[0,11.5,0],{parent:ir,metal:.7});c.cyl(2.6,16,0x2b5b88,[0,24,0],{parent:ir});c.cyl(.36,1.6,0xf4f7f9,[0,.8,0],{parent:ir,r2:.66,metal:.95,rough:.12});
  const so=c.group('wire');c.cyl(.4,22,0xb9c0c6,[0,11,0],{parent:so,metal:.8,rough:.3});
  /* 2단계: 187 리드와이어. 왼쪽이 끼움 단자, 오른쪽이 원래 벗겨진 끝 */
  for(const [n,z,k] of [['lr',-7,RED],['lb',7,BLK]]){const g=c.group(n,[0,1.1,z]);c.cyl(1.05,44,k,[3,0,0],{parent:g,axis:'x'});c.cyl(.62,6,COP,[28,0,0],{parent:g,axis:'x',metal:.45});
    const e=c.group(n+'e',[-19,0,0],{parent:g});c.cyl(1.05,5,k,[-2.5,0,0],{parent:e,axis:'x'});
    const t=c.group(n+'t',[-24,0,0],{parent:g});c.cyl(1.05,4,k,[-2,0,0],{parent:t,axis:'x'});c.cyl(2.1,11,0xdfe9ee,[-8,0,0],{parent:t,axis:'x',opacity:.45});c.box(9,1,4,0xd3bd74,[-9.5,0,0],{parent:t,metal:.7});
    c.cyl(.62,5,COP,[-21.5,0,0],{parent:g,axis:'x',name:n+'c',metal:.45});c.cyl(.7,5,TIN,[-21.5,0,0],{parent:g,axis:'x',name:n+'s',metal:.85,rough:.2});
    const h=c.group(n+'h',[-8,0,0],{parent:g,rot:[0,0,PI/2]});tubeY(h,9,1.75,0x4a5560);c.cyl(1.7,9,0xe8c52e,[28,0,0],{parent:g,axis:'x',name:n+'tp',rough:.6});}
  for(let i=0;i<7;i++)c.wire([[-19,WY,RZ],[-24,WY,RZ]],.21,COP,{name:'sw',metal:.45});c.cyl(.22,5,COP,[-21.5,WY,RZ],{axis:'x',name:'sw0',metal:.45});
  /* 리드 커터와 와이어 스트리퍼: 원점이 선이 지나는 자리, 날이 -x, 손잡이가 +x */
  const grip=(h,sg,x0,k)=>{const pt=[[x0,-2*sg],[x0+11,-7*sg],[x0+42,-9.5*sg]];for(let i=0;i<2;i++){const [a,b]=pt[i],[d,e]=pt[i+1],L=Math.hypot(d-a,e-b);c.cyl(i?2.7:2,L,i?k:0x8b959c,[(a+d)/2,(b+e)/2,1.2],{parent:h,rot:[0,0,Math.atan2(e-b,d-a)-PI/2]});c.sphere(2.7,k,[d,e,1.2],{parent:h});}};
  const jaw=(h,sg,pts,holes,col)=>{const sh=new T.Shape();pts.forEach((p,i)=>i?sh.lineTo(p[0],p[1]*sg):sh.moveTo(p[0],p[1]*sg));holes.forEach(([x,r])=>{const n=new T.Path();n.absarc(x,0,r,0,PI*2,false);sh.holes.push(n);});return sh;};
  {const g=c.group('cut'),ci=c.group(undefined,[13,0,0],{parent:g});for(const [n,sg] of [['cutA',1],['cutB',-1]]){const h=c.group(n,[0,0,0],{parent:ci}),m=new T.Mesh(new T.ExtrudeGeometry(jaw(h,sg,[[-17,0],[-17,.9],[-11,3.6],[-2,6],[3.5,5],[5,0],[4,-3],[0,-1],[-4,0]],[]),{depth:2.3,bevelEnabled:false}),c.mat(0x9aa5ad,{metal:.7,double:true}));m.position.z=sg>0?0:.05;h.add(m);grip(h,sg,3,0x2d6fb3);}c.cyl(3,3.2,0x6b757d,[0,0,1.2],{parent:ci,axis:'z',metal:.7});}
  {const g=c.group('strip'),ci=c.group(undefined,[16,0,0],{parent:g});for(const [n,sg] of [['stA',1],['stB',-1]]){const h=c.group(n,[0,0,0],{parent:ci}),q=new T.Shape();   // 반원 홈 세 개: 1.0, 1.6, 2.0
      const N=[[-21.5,.6],[-16,.95],[-10,1.25]];q.moveTo(-26,0);N.forEach(([x,r])=>{q.lineTo(x-r,0);for(let k=1;k<=10;k++){const a=PI-k/10*PI;q.lineTo(x+r*Math.cos(a),sg*r*Math.sin(a));}});q.lineTo(-4,0);q.lineTo(0,-1*sg);q.lineTo(4,-3*sg);q.lineTo(5,0);q.lineTo(3.5,5.5*sg);q.lineTo(-4,6.5*sg);q.lineTo(-24,4.6*sg);q.lineTo(-26,3*sg);
      const m=new T.Mesh(new T.ExtrudeGeometry(q,{depth:1.6,bevelEnabled:false}),c.mat(0x7f8a92,{metal:.6,double:true}));m.position.z=-.8;h.add(m);grip(h,sg,3,0xd9a520);if(sg>0)[['1.0',-21.5],['1.6',-16],['2.0',-10]].forEach(([t,x])=>c.text(t,4.6,2.5,[x,3.1,.9],{parent:h,face:'front',color:t==='1.6'?'#ffd166':'#ffffff',bg:t==='1.6'?'#1c232b':undefined}));}
    c.cyl(3.2,3,0x5b656d,[0,0,0],{parent:ci,axis:'z',metal:.7});}
  for(const z of [RZ,BZ])c.box(.4,.15,6,0xd9590f,[-24,.1,z],{name:'mark'});
  for(const x of [-24,-19])c.box(.16,1.2,.16,0xb4460a,[x,.5,RZ+3.6],{name:'dim'});c.box(5,.16,.16,0xb4460a,[-21.5,.2,RZ+3.6],{name:'dim'});
  /* 뒤 단계: 짧게 줄인 굵은 선과 벗겨진 끝 */
  for(const [n,i,k,s] of [['mV',0,RED,-1],['mG',7,BLK,1]]){const x=-X,z=pz(i)+s*J;const g=c.group(n);const t=c.group(undefined,[x,5.4,pz(i)+s*J*.75],{parent:g});tubeY(t,8,1.6,0x3a434b);c.wire([[x,12,z],[x,17,z],[x-4,21,z+s*2],[x-11,14,z+s*4],[x-16,3,z+s*3],[x-21,1.1,z+s*2]],1.05,k,{parent:g});c.cyl(.6,5,COP,[x-23.4,1.1,z+s*2],{parent:g,axis:'x',metal:.45});}
  /* 멀티미터 SMG M300 (모양은 단순화) */
  const me=c.group('meter',[44,0,-4]);me.scale.setScalar(.95);c.box(32,7,44,0x343a40,[0,3.5,0],{parent:me});c.box(26,.3,11,0xc3cdb4,[0,7.1,-14],{parent:me});
  for(const [n,s,w,x] of [['l1','1',6,-9],['l0','0.003',18,2]])c.text(s,w,8.8,[x,7.4,-14],{parent:me,name:n,color:'#14181b'});
  c.box(27,.3,3.4,0x14181b,[0,7.1,-2],{parent:me});['V~','V=','A=','Ω'].forEach((s,i)=>c.text(s,5,3.6,[-9.6+i*6.4,7.2,-6.4],{parent:me,color:s==='Ω'?'#ffd166':'#dfe5e9'}));c.box(4,1.6,3,0xffd166,[9.6,7.7,-2],{parent:me,name:'slide'});
  [['2',45],['20',90],['200',135],['500',180],['OFF',-90]].forEach(([s,a])=>{const r=a*PI/180;c.text(s,5,3.6,[Math.sin(r)*10.4,7.2,10.5-Math.cos(r)*9.4],{parent:me,color:s==='2'?'#ffd166':'#dfe5e9'});});
  const di=c.group('dial',[0,7,10.5],{parent:me,rot:[0,-PI/4,0]});c.cyl(6.4,2.2,0x1b1f23,[0,1.1,0],{parent:di});c.box(1.3,.5,5.4,0xffd166,[0,2.4,-3.4],{parent:di});
  for(const [n,k] of [['prR',RED],['prB',BLK]]){const g=c.group(n);c.cyl(.12,3,0xd5dade,[0,1.5,0],{parent:g,r2:.5,metal:.8});c.cyl(.5,5,0xd5dade,[0,5.5,0],{parent:g,metal:.8});c.cyl(1.9,22,k,[0,19,0],{parent:g});c.cyl(2.6,1.2,k,[0,9,0],{parent:g});c.wire([[0,0,0],[0,1,0]],.6,k,{name:n+'w'});}
},
steps:[
 {title:'VM과 GND 자리 찾기',do:['보드를 **금색 네모 부품이 위, 글자 TB6612FNG가 바로** 보이게 놓아요.','**왼쪽 줄 맨 위가 VM**, **왼쪽 줄 맨 아래가 GND**예요.','멀티미터 Ω 2로 **맨 아래 양쪽 모서리 핀**을 재요. 둘 다 GND라서 **0 근처**가 나와요.','**맨 위 양쪽 모서리 핀**도 재요. VM과 PWMA라서 **0 근처가 아니에요.**'],
  why:'핀 이름은 뒷면에만 인쇄돼 있어요. 뒷면과 앞면은 **좌우가 뒤집혀** 보여서 헷갈리기 쉬워요. VM과 GND를 바꿔 이으면 전기가 거꾸로 들어가 보드가 망가져요.',
  check:'아래 모서리끼리 0 근처, 위 모서리끼리 "1"이에요. VM 옆에 빨간 펜이나 테이프로 표시해 두면 좋아요.',
  cam:[19,80,52,19,0,0],show:['bench','bd','nm','ringV','ringG',...METER,'l0','l1'],
  anim(t,c){const k=c.loop(t,8),e=c.ease(k,3.4,4.3)-c.ease(k,7.2,8),z=c.lerp(pz(7),pz(0),e),h=5*Math.sin(PI*e),on=k>.3&&k<3.4,tp=k>4.3&&k<7.2;c.show('l0',on);c.show('l1',!on);
    probe(c,'prR',[-X,11.2+h,z],[.1,0,.75],[[-34,30,z-14],[-20,16,-34],[16,4,-40],[40,4,-28]]);probe(c,'prB',[X,11.2+h,z],[.5,0,-.5],[[30,30,z+22],[46,8,36],[46,4,18]]);},
  labels:[{at:[-X,11.4,pz(0)],text:'VM: 왼쪽 맨 위',tone:'act',off:[-40,-52]},{at:[-X,11.4,pz(7)],text:'GND: 왼쪽 맨 아래',tone:'act',off:[-30,78]},{at:[0,3.6,-6.4],text:'금색 부품이 위',off:[74,-48]}]},
 {title:'선 준비 ①: 클램프 잘라 내기',do:['**187 리드와이어** 빨강 1가닥, 검정 1가닥을 꺼내요. 전원 배선에 쓰고 남은 선이에요.','한쪽 끝에 투명 커버가 달린 쇠 **클램프(끼움 단자)**가 있어요. 반대쪽 끝에는 구리가 보이는지 봐요.','**투명 커버 바로 아래**를 리드 커터로 잘라요. 선은 **10~15cm** 남겨요.','두 가닥 모두 똑같이 잘라요.'],
  table:[['끝','어디에 쓰나','벗기기','납'],['**자른 쪽**','보드의 VM, GND 핀','5mm 벗겨요','먹여요'],['**반대쪽**','나중에 XL4016 나사','구리가 보이면 그대로, 안 보이면 7~10mm','안 먹여요']],
  why:'모터 전기는 양이 많아서 가는 점퍼선 대신 굵은 선을 써요. 클램프는 스위치에 끼우는 용도라 보드의 핀에는 안 맞아요.',
  warn:'잘린 클램프가 튈 수 있어요. 다른 손으로 가리고 잘라요.',
  check:'빨강과 검정 선이 하나씩 있고, 자른 쪽에는 클램프가 없어요.',
  cam:[-6,64,54,-6,0,4],show:['bench','mark','cut','cutA','cutB',...RL,...BL,'lrt','lbt'],
  anim(t,c){const e=c.ease,k=c.loop(t,9),bk=e(k,8,8.8),inn=e(k,.3,1.2)-e(k,5.6,6.4),z=c.lerp(RZ,BZ,e(k,3,3.9)),a=e(k,1.4,1.8)-e(k,2.2,2.7)+e(k,4.3,4.7)-e(k,5,5.5),g=c.P('cut');g.rotation.set(-.32,-PI/2,0);g.position.set(-24,WY+20*(1-inn),z+34*(1-inn));c.P('cutA').rotation.z=-.3*(1-a);c.P('cutB').rotation.z=.3*(1-a);
    c.move('lrt',-7*e(k,1.75,2.5)*(1-bk),0,0);c.move('lbt',-7*e(k,4.65,5.4)*(1-bk),0,0);c.show('mark',k<1.8||k>8);},
  labels:[{at:[-34,2,RZ],text:'클램프(버림)',off:[10,-42]},{at:[-24,1.5,RZ],text:'여기를 잘라요',tone:'act',off:[64,-56]},{at:[28,1.5,BZ],text:'반대쪽 끝',tone:'ok',off:[-24,46]}]},
 {title:'선 준비 ②: 자른 쪽 5mm 벗기기',do:['와이어 스트리퍼에서 **1.6**이라고 적힌 홈을 찾아요.','자른 끝에서 **5mm** 되는 곳을 그 홈에 넣고 손잡이를 꽉 쥐어요.','쥔 채로 살짝 좌우로 돌린 다음, **끝 쪽으로 당겨요.**','반대쪽 끝은 **구리가 이미 보이면 그대로** 둬요. 피복으로 막혀 있으면 그쪽은 **7~10mm** 벗겨요.'],
  why:'보드 핀의 긴 쪽이 6mm쯤이라 5mm면 핀 옆에 딱 맞아요. 길게 벗기면 맨 구리가 남아서 옆 핀에 닿을 수 있어요.',
  warn:'더 작은 홈(1.0)에 넣으면 구리 가닥까지 잘려요. 가닥이 여러 개 끊겼으면 잘라 내고 다시 벗겨요.',
  check:'구리 가닥이 **5mm** 보이고, 끊긴 가닥이 없어요.',
  cam:[-46,24,25,-19,2,-4],show:['bench','lr','lre','lrc','strip','stA','stB','dim'],
  anim(t,c){const e=c.ease,k=c.loop(t,8),inn=e(k,.3,1.4)-e(k,5.2,6.2),cl=e(k,1.5,2)-e(k,4.7,5.1),tw=.35*Math.sin((k-2.1)*5)*(k>2.1&&k<3.4?1:0),pull=e(k,3.5,4.6),bk=e(k,7.2,7.8),g=c.P('strip');g.rotation.set(-.12+tw*.5,-PI/2,0);g.position.set(-19-9*pull,WY+13*(1-inn),RZ+36*(1-inn));c.P('stA').rotation.z=-.2*(1-cl);c.P('stB').rotation.z=.2*(1-cl);
    const d=e(k,4.9,5.6);c.move('lre',-9*pull,-1.1*0-.02*d,0);c.show('lre',k<6.6||k>7.6);if(k>7.6)c.move('lre',0,0,0);c.show('lrc',k>3.6&&k<7.6);c.show('dim',k>5&&k<7.6);},
  labels:[{at:[-21.5,1,RZ+3.6],text:'5mm',tone:'act',off:[10,56],when:t=>t%8>5&&t%8<7.6},{at:[8,2,RZ],text:'반대쪽은 구리가 보이면 그대로',off:[-60,-56]}]},
 {title:'선 준비 ③: 꼬아서 납 먹이기',do:['벗긴 구리 가닥을 손가락으로 **한 방향으로 꼬아요.**','인두로 가닥을 데우고, 실납을 **가닥에** 대요.','은색이 되면 실납을 먼저, 인두를 나중에 떼요.','**자른 쪽만** 해요. 반대쪽에는 납을 안 먹여요.'],
  why:'미리 납을 먹여 두면 핀에 붙일 때 2~3초면 돼요. 반대쪽은 나중에 나사로 조이는데, 납을 먹이면 눌려서 서서히 납작해지고 헐거워질 수 있어요.',
  warn:'굵은 선은 모터 케이블보다 열을 많이 먹어요. **3~4초** 걸려도 괜찮아요. 손으로 잡은 곳까지 뜨거워지니 구리에서 멀리 잡아요.',
  check:'가닥이 한 덩어리로 은색이에요. 방울이 크게 맺혔으면 인두로 쓸어 덜어 내요.',
  cam:[-33,17,12,-20.5,1.6,RZ],show:['bench','lr','sw','sw0','lrs','iron','wire'],
  anim(t,c){const e=c.ease,k=c.loop(t,9),bk=e(k,8.1,8.8),tw=e(k,.3,1.9)*(1-bk),on=e(k,2.2,3)-e(k,6,6.9),w=e(k,3.2,3.8)-e(k,5.2,5.8),g=e(k,3.9,5.3)*(1-bk),ir=c.P('iron'),so=c.P('wire'),q=c.P('lrs');strands(c,-19,5,6*tw,.55*(1-tw),WY,RZ);
    ir.rotation.set(-.9,0,.25);ir.position.set(-21.2-2*(1-on),WY+.5+13*(1-on),RZ-.6-8*(1-on));so.rotation.set(.75,0,.8);so.position.set(-21.8-9*(1-w),WY+.75+11*(1-w),RZ+.5+6*(1-w));q.visible=g>.01;q.scale.set(Math.max(.05,g),1.12,1.12);q.position.x=-19-2.5*Math.max(.05,g);},
  labels:[{at:[-22,1.8,RZ],text:'자른 쪽: 꼬고 납',tone:'act',off:[-30,70]},{at:[-14,2.2,RZ],text:'피복',off:[30,50]}]},
 {title:'선 준비 ④: 튜브 끼우고, 반대쪽 감기',do:['납이 **식은 다음** 수축튜브를 **10mm**로 잘라요.','납 먹인 끝으로 끼워서 선 **가운데까지** 밀어 둬요.','반대쪽 벗겨진 끝은 **절연테이프**로 감아요.','빨강, 검정 둘 다 해요.'],
  why:'튜브는 붙인 뒤에는 못 끼워요. 이은 자리 가까이에 두면 인두 열에 미리 줄어들어요. 반대쪽 맨 구리는 감아 두지 않으면 다른 곳에 닿을 수 있어요.',
  check:'선마다 한쪽은 **은색 5mm**, 가운데에 **튜브**, 반대쪽은 **테이프**예요. 사진을 찍어 보내 주세요.',
  cam:[0,60,50,0,0,3],show:['bench','lr','lb','lrs','lbs','lrh','lbh','lrtp','lbtp'],
  anim(t,c){const e=c.ease,k=c.loop(t,8);['lr','lb'].forEach((n,j)=>{const h=e(k,.5+j*.5,2.3+j*.5)*(1-e(k,7.3,7.9)),q=c.P(n+'tp'),w=e(k,3.6+j*.5,4.4+j*.5)*(1-e(k,7.3,7.9));c.P(n+'h').position.x=c.lerp(-34,2,h);q.visible=w>.02;q.position.x=28+9*(1-w);});},
  labels:[{at:[-21.5,1.6,BZ],text:'은색 5mm',tone:'ok',off:[-6,48]},{at:[2,2.5,RZ],text:'튜브는 멀리',tone:'act',off:[0,-46]},{at:[28,2,BZ],text:'납 없이 테이프',tone:'ok',off:[-24,48]}]},
 {title:'핀 바깥쪽에 나란히 붙이기',do:['보드를 칩이 위로 오게 나무판에 놓고 **절연테이프로 고정**해요.','VM 핀의 **모서리 쪽 옆면**에 납을 조금 먼저 먹여요.','**빨간 선**을 위에서 내려, 핀 바깥쪽에 **나란히** 대요.','인두를 핀과 선에 같이 대고 **2~3초**. 납이 합쳐지면 떼고 식을 때까지 안 움직여요.','왼쪽 줄 맨 아래 **GND에 검은 선**도 똑같이 해요.'],
  warn:'VM 바로 옆은 **VCC(3.3V)**예요. 납이나 선이 VCC에 닿으면 모터의 6V가 ESP32로 들어가요. **빨강은 VM, 검정은 GND**예요. 바뀌면 보드가 망가져요.',
  why:'핀과 선 양쪽에 미리 납이 있으면 짧게 대도 붙어요. 4초 넘게 대면 검은 플라스틱이 녹아서 핀이 기울어요. 안 붙으면 떼고 식힌 뒤 다시 해요.',
  check:'핀과 선이 은색 납 하나로 이어져 있고, 옆의 VCC 핀과는 **틈이 보여요.** 식은 뒤 살짝 당겨도 안 빠져요.',
  cam:[-30,30,15,-6,7.5,-3.5],show:['bench','bd','fix','fix0','wV','wG','wGb','wVb','tin1','iron','wire','wVt','wGt'],
  anim(t,c){const e=c.ease,k=c.loop(t,12),bk=e(k,11.1,11.9),w1=e(k,.3,1)-e(k,3,3.6),s1=e(k,1,1.6)-e(k,2.5,3),w2=e(k,5.4,6.1)-e(k,8.6,9.4),d=e(k,3.8,5.2)*(1-bk),ir=c.P('iron'),so=c.P('wire'),on=Math.max(w1,w2);
    grow(c.P('tin1'),e(k,1.5,2.5)*(1-bk));c.move('wV',-3*(1-d),20*(1-d),-5*(1-d));c.move('wVt',-3*(1-d),9+20*(1-d),-5*(1-d));c.move('wGt',0,9,0);grow(c.P('wVb'),e(k,6.6,8)*(1-bk));
    ir.rotation.set(-.75,0,.62);ir.position.set(-X-.5-14*(1-on),7.6+15*(1-on),pz(0)-.7-(w2>w1?J*.6:0)-10*(1-on));so.rotation.set(-.3,0,1.15);so.position.set(-X-.4-14*(1-s1),8.3+7*(1-s1),pz(0)-.2);},
  labels:[{at:[-X,9.8,pz(0)],text:'VM에 빨강',tone:'act',off:[-84,44]},{at:[-X,9.8,pz(1)],text:'VCC: 닿으면 안 돼요',tone:'bad',off:[92,-56]},{at:[-X,9.8,pz(7)],text:'GND에 검정',tone:'act',off:[34,58]}],
  quiz:{q:'왜 핀의 안쪽이 아니라 모서리 쪽에 붙이나요?',a:'안쪽에는 VCC 핀이 2.5mm 옆에 있어요. 선 굵기만큼 VCC와 가까워져서 닿기 쉽고, 나중에 VCC에 점퍼선의 검은 머리를 꽂을 자리도 좁아져요.'}},
 {title:'튜브를 내려 덮기',do:['튜브를 **검은 플라스틱에 닿을 때까지** 내려요. 은색이 안 보여야 해요.','인두 **옆면**으로 쓸어서 줄여요.','식으면 선을 보드 **바깥쪽으로** 살짝 눕혀요.','빨강과 검정 둘 다 해요.'],
  why:'VM 옆의 VCC 핀에는 나중에 점퍼선을 꽂아요. 맨 납이 보이면 로봇이 흔들릴 때 닿을 수 있어요.',
  warn:'튜브가 안 들어가면 억지로 밀지 말고 **절연테이프**로 감아요. 선을 꺾을 때 이은 자리를 비틀지 않아요.',
  check:'두 핀 모두 은색이 안 보여요. VCC 핀은 깨끗하게 남아 있어요. 끝났으면 **인두 플러그를 뽑아요.**',
  cam:[-32,32,16,-7,9,-1.5],show:['bench','bd','fix','fix0','wV','wG','wGb','wVb','iron','wVt','wGt'],
  anim(t,c){const e=c.ease,k=c.loop(t,9),bk=e(k,8.1,8.9),a=e(k,.4,1.8)*(1-bk),q=e(k,2.8,4.6)*(1-bk),on=e(k,2,2.8)-e(k,5,5.8),ir=c.P('iron'),g=c.P('wVt');c.move('wVt',0,10*(1-a),0);g.scale.set(1-.2*q,1,1-.2*q);const h=c.P('wGt');h.scale.set(.8,1,.8);
    ir.rotation.set(-1.1,0,.5);ir.position.set(-X-2.4-12*(1-on),9+2.5*Math.sin(t*3)*on+14*(1-on),pz(0)-1-2-8*(1-on));},
  labels:[{at:[-X,6,pz(0)-1],text:'여기까지 내리기',tone:'act',off:[-70,56]},{at:[-X,10,pz(1)],text:'VCC는 비워 두기',tone:'ok',off:[96,-40]}]},
 {title:'붙인 뒤 네 번 재기',do:['멀티미터는 Ω 2예요. 배터리와 USB는 안 이어진 상태예요.','선 끝의 테이프를 잠깐 벗기고 표대로 재요.','다 재면 두 선 끝을 **따로따로 다시** 테이프로 감아요.'],
  table:[['재는 곳','정상'],['빨강 선 끝 – 뒷면 **VM** 납땜','**0 근처** (잘 붙음)'],['검정 선 끝 – 뒷면 **GND** 납땜','**0 근처** (잘 붙음)'],['빨강 선 끝 – **VCC 핀**','0 근처가 **아님**'],['빨강 선 끝 – 검정 선 끝','0 근처가 **아님**']],
  why:'위의 두 줄은 잘 붙었는지, 아래의 두 줄은 엉뚱한 곳에 닿지 않았는지 보는 거예요. 빨강–검정은 숫자가 **천천히 커질 수** 있어요. 금색 부품(콘덴서)에 전기가 차는 거라 괜찮아요.',
  warn:'빨강–VCC나 빨강–검정이 0 근처에 **계속 머물면** 여기서 멈추고 알려 주세요. 전원을 이으면 안 돼요.',
  check:'네 줄 모두 정상이고, 두 선 끝이 테이프에 싸여 있어요.',
  cam:[9,88,62,9,0,-1],show:['bench','bd','nm','mV','mG',...METER,'l1'],
  anim(t,c){const k=c.loop(t,7),e=c.ease(k,3,3.9)-c.ease(k,6.2,7),h=6*Math.sin(PI*e),ex=-X-23.6;probe(c,'prR',[ex,1.9,pz(0)-J-2],[-.2,0,-.5],[[-8,34,-30],[14,14,-38],[38,4,-26]]);
    probe(c,'prB',[c.lerp(-X,ex,e),c.lerp(11.2,1.9,e)+h,c.lerp(pz(1),pz(7)+J+2,e)],[.55,0,c.lerp(-.6,-.5,e)],[[20,24,32],[36,6,32],[44,4,17]]);},
  labels:[{at:[-X-23.6,1.5,pz(0)-J-2],text:'빨강 선 끝',tone:'act',off:[6,36]},{at:[-X,11,pz(1)],text:'VCC 핀',tone:'act',off:[58,-50],when:t=>t%7<3},{at:[-X-23.6,1.5,pz(7)+J+2],text:'검정 선 끝',tone:'act',off:[10,40]},{at:[44,8,-25],text:'0 근처가 아니면 정상',tone:'ok',off:[-30,-38]}]}
]});
}
