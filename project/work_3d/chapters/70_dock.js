/* 충전대 만들기. 단위 mm. 근거: 주말_하드웨어_안내.md 6-1~6-5, dock_template/make_templates.py, experiments/실험_절차.md 1장.
   자리: 뒤 판 안쪽 면이 z=0, 충전대 축이 +z(로봇 쪽). 날개 안쪽 면은 (±40,0)에서 (±(40+200·sin60°), 200·cos60°)까지. */
GUIDE.add({id:'dock',title:'충전대 만들기',guide:'하드웨어 안내서 6장',
cam:[0,520,480,0,40,20],
base:['floor'],
build(c){
  const S=Math.sin(Math.PI/3),C=.5,TH=5,HW=40,L=200,H=200;                          // 60°, 판 두께 5(예시), 뒤 판 반폭, 날개 길이, 높이
  const FOAM=0xf6f2e6,CU=0xc9713a,CF=0xa04c1c,out=s=>[s*C,-S],dir=s=>[s*S,C];                     // out: 날개 바깥쪽(뒤쪽) 방향, dir: 날개가 뻗는 방향
  const along=(s,a,n=0)=>[s*HW+dir(s)[0]*a+out(s)[0]*n,dir(s)[1]*a+out(s)[1]*n];      // 날개 안쪽 면에서 a만큼 가고 바깥으로 n만큼
  // 바닥에 긋는 선(시작점에서 자라게 하려면 scale.x)
  const ln=(name,a,b,w,y,col,o={})=>{const dx=b[0]-a[0],dz=b[1]-a[1],l=Math.hypot(dx,dz),g=c.group(name,[a[0],y,a[1]],{rot:[0,-Math.atan2(dz,dx),0],parent:o.parent});c.box(l,o.h||.5,w,col,[l/2,0,0],{parent:g,...o.m});return g;};
  c.box(1500,6,1500,0x55707e,[0,-3.2,150],{name:'floor',rough:1});
  // 세운 충전대
  c.box(80,H,TH,FOAM,[0,H/2,-TH/2],{name:'back',rough:.9});
  [-1,1].forEach(s=>c.prism([along(s,0),along(s,L),along(s,L,TH),along(s,0,TH)],H,FOAM,[0,0,0],{name:s<0?'wingL':'wingR',rough:.9}));
  const X=[];for(let i=0;i<7;i++)X.push(-34+5*i);for(let i=0;i<7;i++)X.push(4+5*i);   // 동테이프 14줄의 가운데: 판 1 -36.5~-1.5, 판 2 1.5~36.5
  X.forEach(x=>c.box(4.7,80,.4,CU,[x,60,.2],{name:'cu',metal:.6,rough:.35}));
  // 버스 전선: 판 1 앞 → 구멍(높이 13) → 뒤 → 구멍 → 판 2 앞
  c.wire([[-2,26,1.4],[-18,26,1.4],[-34,25.5,1.4],[-35,20,1.6],[-24,14,1.8],[-19,13,0],[-19,13,-6]],.8,0xdfe4e8,{name:'bus1',metal:.7,rough:.25});
  c.wire([[-19,13,-6],[-10,10.5,-7],[10,10.5,-7],[19,13,-6]],1.1,0xc0392b,{name:'busB'});
  c.wire([[19,13,-6],[19,13,0],[24,14,1.8],[35,20,1.6],[34,25.5,1.4],[18,26,1.4],[2,26,1.4]],.8,0xdfe4e8,{name:'bus2',metal:.7,rough:.25});
  [-19,19].forEach(x=>c.box(37,14,.3,0xbfe0f5,[x,26,2.6],{name:'clear',opacity:.35}));
  c.flow(['bus1','busB','bus2'],0xffd21f,{name:'cur',n:9,r:1.9});[-19,19].forEach(x=>c.cyl(1.6,.3,0x14181c,[x,13,.3],{name:'hole',axis:'z'}));
  // 1장: 라이다가 보는 한 줄
  const LID=[0,560],hits=[];
  c.box(1000,260,6,0xb9c6cc,[0,130,-78],{name:'wall',rough:.95});
  c.box(120,150,120,0xb98d5a,[-360,75,90],{name:'obst',rough:.9});c.cyl(38,210,0x5aa0c8,[330,105,170],{name:'obst'});
  const bot=c.group('bot',[0,0,0]);
  c.box(150,3,60,0xd8c497,[0,45,502],{parent:bot});c.box(100,3,160,0xd8c497,[0,45,612],{parent:bot});c.box(100,3,190,0xd8c497,[0,109,590],{parent:bot});
  [-62.5,62.5].forEach(x=>c.cyl(32.5,26,0x23262a,[x,32.5,560],{parent:bot,axis:'x'}));[[-46,512],[46,512],[-46,666],[46,666]].forEach(p=>c.cyl(3,60,0xc9a227,[p[0],77,p[1]],{parent:bot,metal:.5}));
  c.box(40,30,40,0xf6f2e6,[0,62,452],{parent:bot});c.cyl(27,40,0x1d2024,[0,130,560],{name:'lidar'});c.cyl(27.6,7,0xb3261e,[0,138,560],{name:'lidar'});
  {const segs=[[[-HW,0],[HW,0]],[along(-1,0),along(-1,L)],[along(1,0),along(1,L)],[along(-1,L),along(-1,L,TH)],[along(1,L),along(1,L,TH)],[[-500,-75],[500,-75]],[[-420,150],[-300,150]],[[-300,150],[-300,30]]];
   for(let d=-69;d<=69;d+=1.5){const a=d*Math.PI/180,u=[Math.sin(a),-Math.cos(a)];let best=1e9;
    segs.forEach(([p,q])=>{const e=[q[0]-p[0],q[1]-p[1]],D=u[0]*e[1]-u[1]*e[0];if(Math.abs(D)<1e-9)return;const w=[p[0]-LID[0],p[1]-LID[1]],r=(w[0]*e[1]-w[1]*e[0])/D,k=(w[0]*u[1]-w[1]*u[0])/D;if(r>0&&k>=0&&k<=1)best=Math.min(best,r);});
    const w=[LID[0]-330,LID[1]-170],b=w[0]*u[0]+w[1]*u[1],q=b*b-(w[0]*w[0]+w[1]*w[1]-38*38);if(q>0)best=Math.min(best,-b-Math.sqrt(q));
    if(best<1e8)hits.push([LID[0]+u[0]*best,LID[1]+u[1]*best,best,u]);}}
  c.hits=hits;const dots=c.group('dots',[0,138,0]),dg=new c.T.SphereGeometry(5.5,10,8),dm=new c.T.MeshBasicMaterial({color:new c.T.Color(0xd5261f).convertSRGBToLinear(),toneMapped:false});
  hits.forEach(h=>{const m=new c.T.Mesh(dg,dm);m.position.set(h[0],0,h[1]);dots.add(m);});
  c.prism([LID,...hits.map(h=>[h[0],h[1]])],.5,0xd5261f,[0,137.5,0],{name:'fan',opacity:.16});
  const ray=c.group('ray',[LID[0],138,LID[1]]);c.box(1,2.4,2.4,0xff3b30,[.5,0,0],{parent:ray,emissive:0xd5261f});
  // 2장: 바닥 배치도 2장 (배치도 좌표에서 x-235, y-70). 1쪽 x -243~54, 2쪽은 이음선 x=27에서 자름
  [['pg1',-243,54],['pg2',27,243]].forEach(([n,a,b],i)=>{const g=c.group(n,[0,0,0]),y=i?.9:.4;c.box(b-a,.4,210,0xfdfdfa,[(a+b)/2,y,25],{parent:g,rough:1});
    const s=i?1:-1,K=0x14181c,l=(p,q,w,col=K)=>ln(undefined,p,q,w,y+.3,col,{parent:g,h:.2});
    l(i?[27,0]:[-HW,0],i?[HW,0]:[27,0],4);l(along(s,0),along(s,L),4);
    const bx=i?127:-227;l([bx,-39],[bx+100,-39],2.4);for(let k=0;k<=10;k++){const q=k%5?3:5;l([bx+10*k,-39-q],[bx+10*k,-39+q],.8);}
    c.text('이 막대 = 100mm',96,12,[bx+50,y+.6,-25],{parent:g,color:'#14181c'});
    if(!i){for(let z=-76;z<128;z+=12)l([27,z],[27,z+7],1.6,0x7a838a);for(let z=6;z<126;z+=12)l([0,z],[0,z+7],.8,0x7a838a);}});
  const ru=c.group('ruler',[-227,3,-41]);c.box(116,1.4,24,0xd9a21b,[50,0,-12],{parent:ru,rough:.6});for(let k=0;k<=10;k++)c.box(.9,.4,k%5?6:10,0x222222,[10*k,.8,k%5?-3:-5],{parent:ru});['0','5','10cm'].forEach((s,k)=>c.text(s,k>1?24:10,10,[50*k-(k>1?3:0),1.2,-17],{parent:ru,color:'#111111'}));
  // 3장: 바닥에 테이프로 그리기
  const TP=0xd99a00;ln('m80',[-HW,0],[HW,0],6,1,TP);ln('mAx',[0,0],[0,100],4,1.2,0xffffff);ln('mX',[0,100],[-HW-L*S,100],4,1.2,0xffffff);ln('mX',[0,100],[HW+L*S,100],4,1.2,0xffffff);
  [-1,1].forEach(s=>ln('mW',along(s,0),along(s,L),6,1.4,TP));[-1,1].forEach(s=>c.cyl(5,1.2,0xd5261f,[along(s,L)[0],2,100],{name:'mEnd'}));c.cyl(4.5,1.2,0xd5261f,[0,2.2,0],{name:'mMid'});c.cyl(4.5,1.2,0xd5261f,[0,2.2,100],{name:'mPt'});
  // 재단 배치: A3(420×297) 2장. 조각 [장, 왼쪽, 위, 가로, 세로, 글, 색]. 크기는 안내서 6-2 표. 겹침·벗어남은 c.layCheck()로 확인
  const PCS=[[0,0,0,200,200,'날개 200×200',0xdbe9f8],[0,200,0,200,200,'날개 200×200',0xdbe9f8],[0,0,200,200,80,'뒤 판 200×80',0xffe0c2],...[0,1,2,3,4].map(i=>[0,200+40*i,200,40,35,'층',0xd9efdf]),[0,200,235,55,40,'바닥',0xd9efdf],[0,255,235,40,30,'앞',0xd9efdf],[1,0,0,150,60,'',0],[1,150,0,150,60,'',0]];
  c.layCheck=()=>{const e=[];PCS.forEach((a,i)=>{if(a[1]<0||a[2]<0||a[1]+a[3]>420||a[2]+a[4]>297)e.push('종이 밖 '+a);PCS.slice(i+1).forEach(b=>{if(a[0]===b[0]&&a[1]<b[1]+b[3]&&b[1]<a[1]+a[3]&&a[2]<b[2]+b[4]&&b[2]<a[2]+a[4])e.push('겹침 '+a+' / '+b);});});return e.length?e:['배치 문제 없음'];};
  const at=(s,x,y)=>[x-210,(s?16:-313)+y],LY=5.4;
  [0,1].forEach(s=>{const [X,Z]=at(s,210,148.5);c.box(420,5,297,FOAM,[X,2.5,Z],{name:'a3',rough:.95});});
  PCS.forEach(([s,x,y,w,h,tx,col])=>{if(!tx)return;const [X,Z]=at(s,x+w/2,y+h/2),g=c.group('a3',[X,LY,Z]);c.box(w,.3,h,0x3a4650,[0,0,0],{parent:g});c.box(w-1.6,.4,h-1.6,col,[0,.1,0],{parent:g,rough:.95});c.text(tx,w>90?160:w*.8,w>90?30:20,[0,.6,0],{parent:g,color:'#1c232b'});});
  // 버팀 삼각형: 150×60 네모 하나에서 둘, 옆에서 하나
  [[[0,0],[150,0],[0,60]],[[150,60],[150,0],[0,60]],[[150,0],[300,0],[150,60]]].forEach((q,i)=>{const g=c.group('a3',[0,LY-.2,0]),P=q.map(([x,y])=>at(1,x,y)),m=[0,1].map(k=>(P[0][k]+P[1][k]+P[2][k])/3);c.prism(P,.3,0x3a4650,[0,0,0],{parent:g});c.prism(P.map(v=>v.map((w,k)=>m[k]+(w-m[k])*.95)),.4,[0xfff0b8,0xf7dd8a,0xfff0b8][i],[0,.1,0],{parent:g,rough:.95});c.text('버팀',44,20,[m[0],.8,m[1]],{parent:g,color:'#1c232b'});});
  c.text('남는 곳: 실패하면 여기서 다시',300,26,[0,LY,at(1,0,180)[1]],{name:'a3',color:'#66727c'});c.text('60',34,24,[at(1,322,0)[0],LY,at(1,0,30)[1]],{name:'a3',color:'#b4460a'});c.text('150',44,24,[at(1,75,0)[0],LY,at(1,0,76)[1]],{name:'a3',color:'#b4460a'});
  // 긴 선부터: ① 위에서 200 가로, ② 날개 사이와 끝, ③ 뒤 판
  [['k1',0,200,420,200],['k2',200,0,200,200],['k2',400,0,400,200],['k3',200,200,200,297],['k3',0,280,200,280]].forEach(([n,x1,y1,x2,y2])=>ln(n,at(0,x1,y1),at(0,x2,y2),4,LY+1,0xd5261f));
  // 4장: 자르기
  c.box(570,5,430,0xa47c48,[0,2.5,5],{name:'sheet',rough:1});
  const fp=(n,w,d,x,z)=>c.box(w,5,d,FOAM,[x,3.4,z],{name:n,rough:.9});fp('pBack',80,200,-225,-95);fp('pW',200,200,-65,-95);fp('pW',200,200,155,-95);
  [-225,-130,-35].forEach(x=>c.prism([[x-30,185],[x+30,185],[x-30,35]],5,FOAM,[0,.9,0],{name:'pTri',rough:.9}));
  const kn=c.group('knife',[-185,6,5],{rot:[-.55,0,0]});c.box(1.6,26,9,0xc9d0d6,[0,13,0],{parent:kn,metal:.8,rough:.2});c.box(13,90,17,0xe0662a,[0,68,0],{parent:kn});
  // 5장: 눕힌 뒤 판. 바닥에서 높이 h인 곳 = z 100-h
  c.box(80,5,200,FOAM,[0,2.5,0],{name:'fl',rough:.9});X.forEach(x=>c.box(4.7,.4,80,CF,[x,5.4,40],{name:'cs',metal:.6,rough:.35}));
  c.box(80,.3,30,0xd5261f,[0,5.3,-35],{name:'flNo',opacity:.3});
  const fr=c.group('flR',[-46,0,0]);c.box(22,2,204,0xf2c94c,[-11,1,0],{parent:fr,rough:.7});for(let h=0;h<=200;h+=10)c.box(h%50?5:9,.4,.8,0x222222,[h%50?-2.5:-4.5,2.2,100-h],{parent:fr});[20,50,100,120,150].forEach(h=>c.text(String(h),h<100?9:12,8,[-15.5,2.4,100-h],{parent:fr,color:'#111111'}));
  // 6장: 멀티미터
  const me=c.group('meter',[76,78,0]);c.box(48,92,16,0xf0b429,[0,0,0],{parent:me});c.box(40,24,1,0xcfd8c4,[0,28,8.4],{parent:me});c.text('0.00',34,18,[0,28,9.4],{parent:me,face:'front',color:'#14181c'});c.cyl(13,4,0x22262a,[0,-8,9],{parent:me,axis:'z'});c.box(2.4,11,1,0xffffff,[0,-4,11.6],{parent:me});c.text('Ω 2',16,9,[0,11,9],{parent:me,face:'front',color:'#14181c'});
  [['prR',0xc62828],['prB',0x1c1f22]].forEach(([n,col])=>{const g=c.group(n,[0,0,0],{rot:[.95,0,n==='prR'?-.25:.25]});c.cyl(.3,8,0xc9d0d6,[0,4,0],{parent:g,r2:1.2,metal:.8});c.cyl(3,34,col,[0,25,0],{parent:g});});
  // 8장: 뒤쪽 박스테이프와 150° 각도 자
  [-1,1].forEach(s=>[38,162].forEach(y=>{const a=along(s,1,TH),b=along(s,34,TH),a2=along(s,1,TH+.9),b2=along(s,34,TH+.9);c.prism([[s*8,-TH],[s*HW,-TH],a,b,b2,a2,[s*HW,-TH-.9],[s*8,-TH-.9]],44,0xa9743c,[0,y-22,0],{name:'boxT',rough:.5});}));
  [-1,1].forEach(s=>{const p=[[s*HW,0]];for(let a=30;a<=180;a+=5)p.push([s*(HW+52*Math.cos(a*Math.PI/180)),52*Math.sin(a*Math.PI/180)]);c.prism(p,1.4,0x2d6fb3,[0,201,0],{name:'g150',rough:.9});});
  // 9장: 입구 폭과 깊이
  ln('tape',[-HW-L*S,100],[HW+L*S,100],9,203,0xd99a00,{h:1.2});ln('deep',[0,100],[0,0],7,203.4,0xd5261f,{h:1.2});
  // 10장: A4 모서리, 버팀 삼각형(밑변 60 × 높이 150), 책
  c.box(.8,150,62,0xffffff,[22,75,-36.5],{name:'a4',rough:1});c.box(62,.8,62,0xffffff,[-36,75,-36.5],{name:'a4x',opacity:0});
  [[0,-TH,0,-1],...[-1,1].map(s=>[...along(s,L/2,TH),...out(s)])].forEach(([x,z,nx,nz])=>{const g=c.group('brace',[x,0,z],{rot:[0,-Math.atan2(nz,nx),0]});c.prism([[0,0],[60,0],[0,-150]],5,0xe7c98f,[0,0,-2.5],{parent:g,rot:[Math.PI/2,0,0],rough:.9});});
  [-1,1].forEach(s=>{c.box(94,22,60,s<0?0x2f6f9f:0x8a3b4a,[s*55,11,-38],{name:'book'});c.box(90,20,56,s<0?0x3c7f5c:0x5b5f97,[s*55,32,-38],{name:'book'});});
  // 11장: 벽과의 틈, 바닥 테이프, 축 선
  c.arrow([-22,206,-36],[-22,206,-6],0xd5261f,{name:'gap',r:1.8});c.arrow([-22,206,-44],[-22,206,-74],0xd5261f,{name:'gap',r:1.8});
  [-1,1].forEach(s=>{ln('mt',along(s,12,TH+9),along(s,62,TH+9),22,.5,0xe9dca8);ln('mt',along(s,138,TH+9),along(s,192,TH+9),22,.5,0xe9dca8);});ln('axis',[0,110],[0,700],7,.4,0xe9dca8);
},
steps:[
 {title:'왜 V자로 만드나요',do:['그림의 **빨간 점**이 라이다(거리 재는 센서)가 보는 전부예요.','벽과 상자는 **곧은 줄**, 둥근 통은 **짧은 곡선**으로 보여요.','충전대만 **가운데가 평평하고 양옆이 벌어진 V자**로 보여요.'],
  why:'라이다는 한 높이에서 빙 돌며 **거리만** 재요. 색도 글자도 못 봐요. 그래서 방 안에 없는 **모양**을 만들어 줘야 로봇이 "저게 충전대"라고 알아요. 두 날개 사이는 120°인데, 15° 넘게 틀리면 프로그램이 충전대 후보에서 빼요.',
  cam:[130,900,1170,0,0,275],show:['floor','wall','obst','back','cu','wingL','wingR','bot','lidar','dots','fan','ray'],
  anim(t,c){const k=c.loop(t,12),n=c.hits.length,i=Math.min(n-1,Math.floor(k/5*n)),h=c.hits[i],r=c.P('ray');c.P('dots').children.forEach((m,j)=>m.visible=j<=i);r.rotation.y=-Math.atan2(h[1]-560,h[0]);r.scale.x=h[2];c.show('ray',k<5);c.show('fan',k>=5&&k<6.6);const f=1-.9*(c.ease(k,6.4,7.4)-c.ease(k,11,11.8));['wall','obst','back','cu','wingL','wingR'].forEach(q=>c.fade(q,f));},
  labels:[{at:[0,138,0],text:'충전대: V자',tone:'act',off:[0,-84]},{at:[-360,138,150],text:'상자: 줄',off:[10,52]},{at:[330,138,208],text:'통: 곡선',off:[0,50]},{at:[0,152,560],text:'라이다',off:[70,24]}]},
 {title:'도안 인쇄하고, 100mm 막대부터 재기',do:['`project/dock_template` 폴더의 **PDF 3개**를 A4로 인쇄해요. **실제 크기(100%)**를 고르고 **"페이지에 맞춤"은 꺼요.**','종이마다 있는 **"이 막대 = 100mm"**를 자로 재요.','바닥 배치도 2쪽을 **굵은 점선에서 잘라**, 1쪽의 같은 점선에 맞춰 테이프로 붙여요.'],
  why:'인쇄 설정에 따라 그림이 종이에 맞게 줄어들 수 있어요. 눈으로는 몰라요. 막대가 100mm면 나머지 치수도 다 맞아요.',
  check:'막대가 **100mm**예요. 1mm 넘게 다르면 인쇄 설정을 다시 보고 다시 뽑아요.',
  quiz:{q:'막대가 97mm로 나왔어요. 그냥 쓰면 어떻게 될까요?',a:'모든 치수가 3% 작아져요. 뒤 판은 80이 아니라 약 78mm, 입구는 426이 아니라 약 414mm가 돼요. 100%로 다시 뽑아요.'},
  cam:[0,600,170,0,0,22],show:['floor','pg1','pg2','ruler'],
  anim(t,c){const k=c.loop(t,8),a=1-c.ease(k,.6,2.2);c.move('pg2',90*a,30*a,0);const r=1-c.ease(k,2.8,3.8);c.move('ruler',0,70*r,60*r);},
  labels:[{at:[-177,4,-60],text:'100mm가 맞나?',tone:'act',off:[4,-50]},{at:[27,1,-66],text:'굵은 점선에 맞추기',off:[34,-44]},{at:[-100,1,34.6],text:'굵은 선 = 판 안쪽 면',off:[36,88]}]},
 {title:'프린터가 없으면: 숫자 네 개로 그리기',do:['마스킹테이프로 **80mm** 선을 붙이고 가운데를 표시해요.','가운데에서 **직각으로 100mm** 나가 점을 찍어요. 직각은 A4 종이 모서리로 맞춰요.','그 점에서 다시 직각으로, 양옆 **213mm**에 점을 찍어요.','80mm 선의 끝과 이 점을 이어요. 이게 날개 자리예요.'],
  why:'세 변의 길이가 맞으면 각도는 저절로 맞아요. 각도기 없이도 60°를 만들 수 있어요.',
  check:'이은 선이 양쪽 모두 **200mm**예요. 그러면 날개는 축에서 60°예요.',
  cam:[0,540,170,0,0,44],show:['floor','m80','mAx','mX','mW','mEnd','mMid','mPt'],
  anim(t,c){const k=c.loop(t,10),g=(n,a,b)=>c.parts[n].forEach(m=>{const s=c.ease(k,a,b);m.scale.x=Math.max(.001,s);m.visible=s>0;});g('m80',.2,1);g('mAx',1.6,2.4);g('mX',3,4.2);c.show('mMid',k>1.1);c.show('mPt',k>2.4);c.show('mEnd',k>4.1);g('mW',5,6.4);},
  labels:[{at:[0,1,0],text:'80mm',tone:'act',off:[0,-44]},{at:[0,1,55],text:'100mm',off:[-56,8]},{at:[112,1,100],text:'213mm',off:[10,44]},{at:[-112,1,100],text:'213mm',off:[-10,44]},{at:[140,1,57.7],text:'200mm면 합격',tone:'ok',off:[16,-60]}]},
 {title:'A3 폼보드 2장에 그리기',do:['**첫 장:** 날개 2개, 뒤 판, 접점 블록 조각 7개를 그림처럼 연필로 그려요. 왼쪽 위 모서리부터 재요.','**둘째 장:** 버팀 삼각형 3개를 그려요. 150×60 네모를 **대각선으로 자르면 두 개**가 나와요.','그린 뒤 **빨간 선 순서(①②③)**로 길게 자르고, 작은 조각은 맨 나중에 잘라요.'],
  table:[['조각','크기(mm)','개수'],['날개','200 × 200','2'],['**뒤 판**','**80** × 200','1'],['버팀 삼각형','60 × 150 (직각)','3'],['접점 **층**','40 × 35','5'],['접점 **바닥**','40 × 55','1'],['접점 **앞**','40 × 30','1']],
  why:'긴 선을 먼저 자르면 종이가 작아져서 다루기 쉬워요. 작은 조각부터 자르면 큰 판이 흔들려서 80mm가 틀어지기 쉬워요. A2 한 장을 샀다면 A3 두 장을 붙인 크기라 그대로 그리면 돼요.',
  check:'자르기 **전에** 자로 다시 재요. 위에서 200mm 선, 그 아래 **80mm** 선이 맞으면 잘라요.',
  cam:[-24,900,190,-24,0,0],show:['floor','a3','k1','k2','k3'],
  anim(t,c){const k=c.loop(t,9);[['k1',.5,1.7],['k2',2.3,3.5],['k3',4.1,5.3]].forEach(([n,a,b])=>c.parts[n].forEach(m=>{const s=c.ease(k,a,b);m.scale.x=Math.max(.001,s);m.visible=s>0;}));},
  labels:[{at:[-208,6,-113],text:'① 200',tone:'act',off:[-34,0]},{at:[-10,6,-290],text:'②',tone:'act',off:[0,-16]},{at:[-208,6,-33],text:'③ 80',tone:'act',off:[-34,0]}]},
 {title:'긴 선부터, 여러 번 얕게 자르기',table:[['조각','크기(mm)','개수'],['뒤 판','폭 **80** × 높이 200','1'],['날개','200 × 200','2'],['버팀 삼각형','밑변 60 × 높이 150 (직각)','3']],
  do:['바닥에 버릴 상자를 깔고, 쇠 자나 단단한 자를 선에 대요.','칼을 세워 **여러 번 얕게** 그어요. 처음은 겉 종이, 그다음 속, 마지막에 아래 종이예요.','한 번에 자르려고 세게 누르지 않아요. 선이 휘고 칼이 튀어요.','상자로 한다면 골(주름)이 **위아래로 서게** 잘라요. 덜 휘어요.'],
  why:'뒤 판의 **폭 80mm**가 제일 중요해요. 날개가 이 모서리에 붙어서, 폭이 틀리면 입구도 같이 틀어져요. 높이 200mm는 라이다 높이(약 120~150mm, 아직 재기 전)를 덮으려는 값이에요.',
  warn:'자를 누르는 손은 **칼이 지나갈 길 밖**에 둬요. 쉴 때는 칼날을 넣어요. 폼보드와 종이는 탈 수 있으니 **인두기 옆에 두지 않아요.**',
  check:'뒤 판 폭을 다시 재서 **80mm**예요.',
  cam:[0,760,330,0,0,0],show:['floor','sheet','pBack','pW','pTri','knife'],
  anim(t,c){const k=c.loop(t,9),q=c.ease(k,.3,1.2)*.34+c.ease(k,1.3,2.1)*.33+c.ease(k,2.2,3)*.33,o=c.ease(k,3,3.6);c.move('knife',60*o,90*o,-200*q);c.move('pBack',0,34*c.ease(k,3.4,4.2),0);c.parts.pW.forEach((m,i)=>m.position.y=m.userData.home.p.y+34*c.ease(k,4.4+.4*i,5.2+.4*i));c.parts.pTri.forEach((m,i)=>m.position.y=m.userData.home.p.y+34*c.ease(k,5.6+.3*i,6.3+.3*i));},
  labels:[{at:[-225,8,-60],text:'뒤 판 80×200',tone:'act',off:[16,-118]},{at:[155,8,-60],text:'날개 200×200, 2장',off:[-40,-118]},{at:[-20,8,150],text:'버팀 60×150, 3장',off:[110,0]}]},
 {title:'뒤 판에 동테이프 붙이기 (눕혀 놓고)',do:['**1분 시험:** 동테이프 두 조각을 5mm 겹쳐 종이에 붙이고, 먼 끝끼리 멀티미터 **Ω 2**로 재요. 0 근처면 접착면도 전기가 통하는 거예요. 결과만 적어 둬요.','아래에서 **20mm와 100mm** 높이에 연필로 선을 그어요. 접점 도안을 대고 그려도 돼요.','**80mm로 자른 조각 7개**를 세로로 나란히 붙여 폭 35mm 판을 만들어요. 이게 **판 1**이에요.','가운데 **3mm를 비우고** 똑같이 **판 2**를 붙여요.'],
  why:'눕혀 놓아야 곧게 붙이고 구멍을 뚫기 쉬워요. 세워서 뒤에 책과 벽을 대고 나면 전선을 넘길 손이 안 들어가요. 먼저 세웠다면 책과 벽을 대기 전에 해요. 가운데 틈은 로봇 쪽 동테이프(5mm)보다 좁아서, 어디에 닿아도 동테이프에 걸려요.',
  warn:'**120~150mm 높이에는 붙이지 마세요.** 라이다가 보는 높이예요. 반짝이는 금속은 거리값을 흔들 수 있어요(이 라이다로는 미확인).',
  check:'판마다 **7조각**, 높이 **20~100mm**, 가운데 틈 **3mm**예요. 판 1과 판 2는 앞면에서 서로 안 닿아요.',
  cam:[0,330,185,-6,0,20],show:['floor','fl','cs','flNo','flR'],
  anim(t,c){const k=c.loop(t,10);c.parts.cs.forEach((m,i)=>{const a=.3+i*.42,s=c.ease(k,a,a+.55);m.visible=k>a;m.position.y=m.userData.home.p.y+45*(1-s);});},
  labels:[{at:[-19,6,62],text:'판 1',tone:'act',off:[-96,14]},{at:[19,6,62],text:'판 2',tone:'act',off:[96,14]},{at:[0,6,2],text:'틈 3mm',off:[132,10]},{at:[20,6,-35],text:'라이다 높이: 비워 두기',tone:'bad',off:[20,-56]},{at:[-20,4,100],text:'바닥 쪽',off:[-80,26]}]},
 {title:'뒤로 전선을 넘겨 판 1과 판 2 잇기',do:['판 1과 판 2의 가운데 아래, **높이 13mm**에 송곳으로 지름 약 **2mm** 구멍을 뚫어요.','짧은 전선(약 15cm)의 양 끝을 **60mm씩** 벗겨요. 뒤에서 구멍으로 앞으로 빼요.','맨 선을 **7조각 모두 가로지르게** 눕히고(높이 22~30mm) 투명 테이프로 꾹 눌러 붙여요. 판 2도 똑같이 해요.','멀티미터 **Ω 2**로 재요. 검정은 판 2 아무 조각, 빨강은 판 1 조각의 **위쪽 끝**에 **하나씩** 대요. 그다음 바꿔서 판 2 조각도 재요.'],
  why:'조각끼리 전기가 통하는지 아직 몰라요(접착면 미확인). 맨 선이 금속 면을 다 건드리면 접착면과 상관없이 모두 이어져요. 충전대에는 전자부품이 없고 **이 전선이 전부**예요.',
  check:'조각마다 **모두 0 근처**예요.',
  quiz:{q:'한 조각만 "1"(안 통함)이 나왔어요. 어떻게 하나요?',a:'그 조각에 맨 선이 안 닿은 거예요. 투명 테이프 위를 그 자리에서 다시 꾹 누르고 재요. 그대로 두면 로봇이 하필 그 조각에 닿았을 때 "안 닿음"이 돼요.'},
  cam:[46,96,246,20,44,0],show:['floor','back','cu','hole','bus1','busB','bus2','clear','cur','meter','prR','prB'],
  anim(t,c){const k=c.loop(t,13),X=c.parts.cu.map(m=>m.userData.home.p.x);c.fade('back',.6);const b=1-c.ease(k,.2,1.3),f=1-c.ease(k,1.2,2.2);c.move('busB',0,0,-40*b);c.show('busB',k>.2);['bus1','bus2'].forEach(n=>{c.move(n,0,0,26*f);c.show(n,k>1.2);});c.show('clear',k>2.6);c.show('cur',k>3.4);c.P('cur').userData.set(t,.22);
    const q=Math.min(13.99,Math.max(0,(k-3.6)/.64)),i=Math.floor(q),on=k>3.4;c.show('prR',on);c.show('prB',on);c.P('prR').position.set(X[i],96,.6+7*(1-c.ease(q-i,0,.3)));c.P('prB').position.set(i<7?24:-24,60,.6);},
  labels:[{at:[-19,13,1],text:'구멍',off:[-44,40]},{at:[22,26,2],text:'맨 선이 7조각에 다 닿게',tone:'act',off:[64,52]},{at:[76,122,8],text:'모두 0 근처',tone:'ok',off:[0,-28]}]},
 {title:'뒤 판과 날개를 선에 맞춰 세우기',do:['평평한 바닥에 배치도를 놓고 네 귀퉁이를 마스킹테이프로 붙여요. 프린터가 없으면 테이프로 그린 선을 써요.','뒤 판을 세워 **안쪽 면(동테이프 쪽)의 아래 모서리**를 가로 굵은 선에 맞춰요.','날개 안쪽 면을 굵은 사선에 맞추고, **날개 끝이 뒤 판 모서리에 닿게** 해요.'],
  why:'폼보드나 골판지는 두께가 제각각이에요. 로봇이 보고 닿는 건 **안쪽 면**뿐이라, 안쪽 면만 선에 맞추면 두께가 달라도 치수가 맞아요.',
  check:'굵은 선이 세 판의 **안쪽 발끝에 나란히** 보여요.',
  cam:[60,540,530,0,60,14],show:['floor','pg1','pg2','back','cu','bus1','bus2','clear','wingL','wingR'],
  anim(t,c){const k=c.loop(t,8),b=1-c.ease(k,.3,1.6),w=1-c.ease(k,1.9,3.2),v=1-c.ease(k,3.2,4.5);['back','cu','bus1','bus2','clear'].forEach(n=>c.move(n,0,130*b,0));c.move('wingL',-70*w,90*w,-30*w);c.move('wingR',70*v,90*v,-30*v);},
  labels:[{at:[-126.6,1,51],text:'안쪽 면을 굵은 선에',tone:'act',off:[-4,74]},{at:[40,201,0],text:'모서리끼리 닿게',off:[60,-50]}]},
 {title:'뒤에서 테이프 붙이고 150° 확인',do:['판과 날개가 만나는 모서리를 **바깥(뒤)에서** 박스테이프로 붙여요. 위와 아래 **두 곳씩**이에요.','오려 낸 **150° 각도 자**의 뾰족한 곳을 안쪽 모서리에 넣어요.','곧은 두 변이 뒤 판과 날개에 **동시에 딱 붙는지** 봐요. 틈이 있으면 날개를 조금 돌려요.'],
  why:'안쪽은 라이다가 보고 로봇이 닿는 면이라 깨끗하게 비워 둬요. 60°는 축에서 잰 각도고, 뒤 판에서 재면 90°+60° = **150°**예요. 같은 각도를 다르게 부른 거예요.',
  check:'양쪽 모서리 **모두** 각도 자가 틈 없이 맞아요. 각도 자가 없으면 다음 장면의 길이로 확인해요.',
  cam:[-90,470,-350,0,110,8],show:['floor','pg1','pg2','back','busB','wingL','wingR','boxT','g150'],
  anim(t,c){const k=c.loop(t,8);c.parts.boxT.forEach((m,i)=>{const a=.3+i*.55,s=1-c.ease(k,a,a+.6),d=i<2?-1:1;m.visible=k>a;m.position.set(d*30*s,m.userData.home.p.y,-80*s);});c.parts.g150.forEach((m,i)=>{const a=2.9+2.6*i,g=1-c.ease(k,a,a+.9)+c.ease(k,a+2.1,a+2.6);m.visible=k>a&&k<a+2.6;m.position.set(0,201+80*g,40*g);});},
  labels:[{at:[60,184,-2],text:'테이프는 뒤에서',tone:'act',off:[-30,80]},{at:[0,203,18],text:'150° 각도 자',tone:'ok',off:[70,-80]}]},
 {title:'입구 426mm, 깊이 100mm 재기',do:['두 날개 끝의 **안쪽 면 사이**를 줄자로 재요.','줄자에서 뒤 판 안쪽 면까지, **가운데를 따라** 재요.','다르면 날개 끝을 안이나 밖으로 조금 움직여 다시 재요.'],
  why:'입구 폭과 깊이가 둘 다 맞으면 날개 각도와 길이도 맞은 거예요. 로봇 프로그램과 시뮬레이션이 이 치수를 기준으로 만들어졌어요.',
  check:'입구 **426mm 근처**(410~440mm면 괜찮아요. 헷갈리면 넓은 쪽), 깊이 **100mm**예요. 잰 값은 하드웨어 안내서 8장 기록표 19번에 적어요.',
  quiz:{q:'입구가 400mm로 나왔어요. 날개가 너무 벌어진 걸까요, 덜 벌어진 걸까요?',a:'덜 벌어졌어요. 계산하면 60°가 아니라 약 53°예요. 날개 끝을 바깥으로 조금씩 벌려서 426mm에 맞춰요.'},
  cam:[0,600,390,0,90,40],show:['floor','pg1','pg2','back','cu','bus1','bus2','clear','wingL','wingR','tape','deep'],
  anim(t,c){const k=c.loop(t,7),a=c.ease(k,.3,2),b=c.ease(k,2.6,3.6);c.P('tape').scale.x=Math.max(.001,a);c.P('deep').scale.x=Math.max(.001,b);c.show('deep',b>0);},
  labels:[{at:[-120,204,100],text:'입구 426mm',tone:'ok',off:[0,56]},{at:[0,204,50],text:'깊이 100mm',tone:'ok',off:[86,-4]}]},
 {title:'똑바로 세우고, 안 밀리게 받치기',do:['바닥과 판 사이에 **A4 종이 모서리**를 대서 판이 직각으로 섰는지 봐요.','버팀 삼각형 **3개**를 뒤에 테이프로 붙여요. 뒤 판에 1개, 날개마다 가운데에 1개예요.','뒤 판 뒤에 **책 같은 무거운 것**을 대요.'],
  why:'판이 기울면 라이다 높이에서는 모양이 달라져요. 그리고 로봇은 닿을 때 판을 조금 밀어요. 충전대가 뒤로 밀리면 접점이 꾹 눌리지 않아 "닿음"이 안 뜰 수 있어요(예상).',
  check:'손가락으로 뒤 판을 살짝 밀어도 **밀리거나 기울지 않아요.**',
  cam:[-190,430,-560,0,62,10],show:['floor','back','busB','wingL','wingR','boxT','a4','brace','book'],
  anim(t,c){const k=c.loop(t,9);c.move('a4',0,0,-60*(1-c.ease(k,.1,.6)+c.ease(k,1.3,1.8)));c.show('a4',k<1.8);c.parts.brace.forEach((m,i)=>{const a=1.5+i*.4,s=1-c.ease(k,a,a+.7),h=m.userData.home.p,n=[[0,-1],[-.5,-.866],[.5,-.866]][i];m.visible=k>a;m.position.set(h.x+n[0]*90*s,h.y,h.z+n[1]*90*s);});c.move('book',0,120*(1-c.ease(k,2.8,3.8)),0);c.show('book',k>2.8);},
  labels:[{at:[-142,60,20],text:'버팀 삼각형 3개',tone:'act',off:[50,-120]},{at:[60,18,-68],text:'무거운 책',off:[-56,56]}]},
 {title:'벽 앞에 놓고, 이제 안 옮기기',do:['충전대 뒤를 **벽 앞**에 놓아요. 뒤 판과 벽 사이 틈은 **10cm 이하**예요.','양옆과 앞쪽 **1.5m 안**에는 다른 벽이나 가구가 없게 해요.','판의 바깥쪽 아래 모서리를 **마스킹테이프**로 바닥에 붙여요.','V자 안쪽의 도안 종이는 **평평하게 붙이거나 오려 내요.** 바퀴가 걸리면 안 돼요.'],
  why:'로봇의 학습한 두뇌(정책)는 충전대 뒤 1~25cm에 벽이 있는 방에서만 배웠어요. 벽이 멀면 시뮬레이션에서 성공이 크게 줄었어요.',
  check:'틈이 **6~10cm**예요(뒤 버팀 삼각형이 6cm 나와 있어요). 사진을 1장 찍어 둬요.',
  warn:'이 자리를 로봇 지도에 적어 둬요. 나중에 **옮기면 지도와 출발점 표시가 모두 틀려져요.**',
  quiz:{q:'청소하다가 충전대를 5cm 밀었어요. 그대로 실험해도 될까요?',a:'아니요. 바닥에 붙인 테이프 자리로 정확히 되돌려요. 어디였는지 모르겠으면 자리를 새로 정하고 출발점 표시와 지도를 다시 해요.'},
  cam:[0,800,60,0,0,48],show:['floor','wall','back','cu','wingL','wingR','boxT','brace','book','gap','mt','axis'],
  anim(t,c){const k=c.loop(t,8),d=70*(1-c.ease(k,.3,1.8));['back','cu','wingL','wingR','boxT','brace','book'].forEach(n=>c.move(n,0,0,d));['back','wingL','wingR'].forEach(n=>c.fade(n,.5));c.show('gap',k>1.9);c.show('mt',k>2.6);c.show('axis',k>3.4);},
  labels:[{at:[-22,206,-40],text:'틈 10cm 이하',tone:'act',off:[-104,-22]},{at:[190,1,70],text:'바닥에 테이프',off:[4,70]},{at:[0,2,185],text:'앞·옆 1.5m 비우기',off:[-98,0]}]}
]});
