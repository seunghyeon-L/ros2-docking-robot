/* 모터 케이블을 멀티미터로 재기. 단위 mm(선 길이는 화면에 맞게 줄임). 근거: 주말_하드웨어_안내.md 4-6, README 4-3.
   12/13 실물 사진대로: 갈색 점퍼는 카키색, 초록은 청록색에 가까움. 모터 커넥터는 판 아래에서 로봇 가운데 쪽을 봄. */
{
const PI=Math.PI,GRAY=0xe9edf1,TIN=0xdde2e6,TUBE=0x2c3136;
const COL=[0x84692a,0xd2413a,0xf0c800,0x1b98a6,0x23272b,0xee7a1c],NAME=['갈색','빨강','노랑','초록','검정','주황'];
const tubeGeo=(T,pts,r,seg=30)=>new T.TubeGeometry(new T.CatmullRomCurve3(pts.map(p=>Array.isArray(p)?new T.Vector3(...p):p),false,'catmullrom',.5),seg,r,8);
const redraw=(c,m,pts,r,seg)=>{m.geometry.dispose();m.geometry=tubeGeo(c.T,pts,r,seg);};
const ZI=i=>-15+i*7,PX=22.4;                          // 여섯 줄의 자리, 침이 닿는 핀 끝
const METER=[4,0,-50],LCD=[4,9,-75];
/* 프로브 두 개를 i번·j번 줄의 핀에 댐 (소수면 옮기는 중). hop: 옮길 때 들리는 높이 */
const touch=(c,i,j,up=0)=>{const V=c.T.Vector3,h=x=>3.5*Math.sin(PI*(x-Math.floor(x)));
  for(const [n,k,s] of [['prR',i,.3],['prB',j,-.3]]){const g=c.P(n);g.position.set(PX+up*8,1.5+h(k)+up*12,ZI(k));g.rotation.set(s+.35,0,-.72);g.updateMatrix();
    const a=new V(0,30,0).applyMatrix4(g.matrix),b=new V(0,38,0).applyMatrix4(g.matrix),y=n==='prR'?0:1;
    redraw(c,c.P(n+'w'),[a,b,[56-y*4,12,-14-y*5],[44,3,-36-y*4],[20,3,-34-y*3]],.6);}};
/* 정해진 순서로 줄을 옮겨 감: 각 자리에 D초, 그중 앞 M초 동안 이동 */
const seqAt=(c,list,t,D,M)=>{const n=list.length,u=c.loop(t,n*D),q=Math.floor(u/D),p=list[(q+n-1)%n],w=list[q];return {q,still:u-q*D>M,v:c.lerp(p,w,c.ease(u-q*D,0,M))};};
const when=(q,n,D,M)=>t=>{const u=((t%(n*D))+n*D)%(n*D),k=Math.floor(u/D);return k===q&&u-k*D>M;};
const FAN=['bench','fan','mot','meter','slide','dial','prR','prB','prRw','prBw'];
const D5=2.6,D6=3,D7=3.2;
/* 7단계: 모터를 바퀴 쪽이 위로 세움. 기판(수평)의 다리 6개가 위로 보이고 맨 오른쪽이 1번. 12/13 실물 사진(두 모터 모두)과 판매처 핀 그림대로. S=크게 그린 배율 */
const S=2,LX=i=>(2.5-i)*2*S,HX=i=>(2.5-i)*8,LY=13,LZ=4.4*S,M7=[56,0,30],LCD7=[56,9,4];
GUIDE.add({id:'cabletest',title:'모터 케이블 재기',guide:'하드웨어 안내서 4-6',
cam:[-24,122,92,-24,0,-19],
base:['bench'],
build(c){
  const T=c.T;
  c.box(230,3,190,0xd9c3a0,[-10,-1.5,-10],{name:'bench',rough:.95});
  /* 검은 머리(암 단자): 축 x, 길이 14, 열린 끝이 +x, 윗면에 금속이 보이는 작은 창 */
  const socket=(par,x,y,z)=>{c.box(14,2.5,2.5,0x22262a,[x+7,y,z],{parent:par});c.box(.1,1.2,1.2,0x6d757c,[x+14.02,y,z],{parent:par});c.box(3,.1,1.1,0xb9c0c6,[x+4.8,y+1.26,z],{parent:par,metal:.7});};
  const pin=(par,x,y,z,n)=>{const g=c.group(n,[x,y,z],{parent:par});c.box(11.5,.64,.64,0xd9b24c,[2.6,0,0],{parent:g,metal:.6});c.box(2.5,2.5,2.5,0x15181b,[1.3,0,0],{parent:g});return g;};
  const plug=par=>{c.box(13.4,4.4,8,0xf2efe4,[0,0,0],{parent:par,rough:.6});for(let i=0;i<6;i++)c.box(1,.12,2.6,0xb9b6ab,[(i-2.5)*2,2.22,.6],{parent:par});};
  const tubeX=(par,x,y,z,L,r,o={})=>{const g=new T.CylinderGeometry(r,r,L,24,1,true);g.rotateZ(PI/2);const m=new T.Mesh(g,c.mat(o.color??TUBE,{double:true,rough:.5,...o}));m.position.set(x,y,z);par.add(m);return m;};
  /* 모터: 축 z, 뒤쪽(+z) 끝에 엔코더 기판. 흰 커넥터가 -x를 봄 */
  const motor=par=>{c.box(23,19,38,0x1d2023,[0,0,-47],{parent:par,rough:.6});c.cyl(10,28,0x26292d,[0,0,-14],{parent:par,axis:'z',rough:.5});c.box(6,5,9,0xc9ced2,[-7.6,0,-10],{parent:par,metal:.6});c.box(23,19,1.5,0x1b2a24,[0,0,1],{parent:par});c.cyl(7.5,5,0x3a3d41,[0,0,6],{parent:par,axis:'z',metal:.5});
    c.box(1.4,15.4,5.6,0xf2efe4,[-10.4,0,1],{parent:par});for(const s of [-1,1]){c.box(6,1,5.6,0xf2efe4,[-13.6,s*7.3,1],{parent:par});c.box(6,15.4,.6,0xf2efe4,[-13.6,0,1+s*2.6],{parent:par});}for(let i=0;i<6;i++)c.box(5,.5,.5,0xd9b24c,[-13,(i-2.5)*2,1],{parent:par,metal:.6});};

  /* 1단계: 판의 홈으로 올리고 모터에 꽂기 */
  const sh=new T.Shape([[-52,-58],[52,-58],[52,34],[-52,34]].map(p=>new T.Vector2(p[0],-p[1]))),sl=new T.Path();sl.absarc(-30,-14,4.2,PI/2,PI*1.5,false);sl.absarc(-10,-14,4.2,-PI/2,PI/2,false);sh.holes.push(sl);
  const pg=new T.ExtrudeGeometry(sh,{depth:3,bevelEnabled:false});pg.rotateX(-PI/2);const pm=new T.Mesh(pg,c.mat(0x9fc3cf,{opacity:.34,rough:.15}));pm.position.y=-1.5;pm.material.depthWrite=false;pm.renderOrder=4;c.group('plate').add(pm);
  {const pts=[];for(let k=0;k<=40;k++){const a=k/40*PI*2,s=Math.cos(a)>=0?1:-1;pts.push([-20+s*10+4.2*Math.cos(a),1.7,14+4.2*Math.sin(a)]);}c.wire(pts,.35,0xd9590f,{name:'slotRim',seg:160,tension:.1});}
  motor(c.group('mot1',[30,-14,1]));
  const p1=c.group('plg1');plug(p1);
  for(let i=0;i<6;i++){c.wire([[0,0,0],[0,1,0]],.9,GRAY,{name:'w1'});c.wire([[0,0,0],[0,16,0]],.9,COL[i],{name:'c1'});const h=c.group('h1',[0,0,0],{rot:[0,0,PI/2]});socket(h,0,0,0);tubeX(h,-17,0,0,11,1.45);}

  /* 4~6단계: 책상에 펼친 케이블. 모터는 왼쪽 */
  const fan=c.group('fan');{const g=c.group(undefined,[-63,10.5,1],{parent:fan});g.quaternion.setFromRotationMatrix(new T.Matrix4().makeBasis(new T.Vector3(0,1,0),new T.Vector3(0,0,1),new T.Vector3(1,0,0)));plug(g);}
  for(let i=0;i<6;i++){const z=ZI(i),y=10.5+(2.5-i)*2;c.wire([[-59,y,1],[-55,y*.95,1+z*.06],[-43,1.6+y*.05,z*.95],[-33,1.25,z]],.85,GRAY,{parent:fan});tubeX(fan,-31,1.3,z,12,1.4);c.wire([[-26,1.25,z],[-12,1.25,z],[4,1.25,z]],.85,COL[i],{parent:fan});socket(fan,4,1.25,z);pin(fan,18,1.25,z);}
  motor(c.group('mot',[-82,10.5,0],{rot:[0,0,PI]}));
  /* 4단계: 갈색에서 들어가 모터 속 코일을 지나 주황으로 나오는 길 */
  {const co=[];for(let k=0;k<=70;k++){const u=k/70;co.push([-82+6*Math.cos(u*PI*10),10.5+6*Math.sin(u*PI*10),-5-19*u]);}c.wire(co,.75,0xd07a3c,{name:'coil',seg:260,metal:.5});
    c.wire([[18,3.4,ZI(0)],[-33,3.4,ZI(0)],[-43,4.2,ZI(0)+1],[-56,16,-1],[-66,17,1],[-76,17,-2],[-82,18.5,-12],[-82,10.5,-26],[-82,2.5,-12],[-76,4,-2],[-66,4.5,1],[-56,5.5,4],[-43,3.8,ZI(5)-1],[-33,3.4,ZI(5)],[18,3.4,ZI(5)]],.35,0xd9590f,{name:'path',seg:200});c.flow('path',0xff7a1a,{name:'cur',n:9,r:1.5});}

  /* 멀티미터 SMG M300 (모양은 단순화) */
  const me=c.group('meter',METER);me.scale.setScalar(1.25);c.box(32,7,44,0x343a40,[0,3.5,0],{parent:me});c.box(26,.3,11,0xc3cdb4,[0,7.1,-14],{parent:me});
  for(const [n,s,w,x] of [['l1','1',6,-9],['lLow','0.008',18,2],['lTip','0.003',18,2],['lAny','?',6,3]])c.text(s,w,8.8,[x,7.4,-14],{parent:me,name:n,color:'#14181b'});
  c.box(27,.3,3.4,0x14181b,[0,7.1,-2],{parent:me});['V~','V=','A=','Ω'].forEach((s,i)=>c.text(s,5,3.6,[-9.6+i*6.4,7.2,-6.4],{parent:me,color:s==='Ω'?'#ffd166':'#dfe5e9'}));c.box(4,1.6,3,0xffd166,[9.6,7.7,-2],{parent:me,name:'slide'});
  [['2',45],['20',90],['200',135],['500',180],['OFF',-90]].forEach(([s,a])=>{const r=a*PI/180;c.text(s,5,3.6,[Math.sin(r)*10.4,7.2,10.5-Math.cos(r)*9.4],{parent:me,color:s==='2'?'#ffd166':'#dfe5e9'});});
  const di=c.group('dial',[0,7,10.5],{parent:me,rot:[0,-PI/4,0]});c.cyl(6.4,2.2,0x1b1f23,[0,1.1,0],{parent:di});c.box(1.3,.5,5.4,0xffd166,[0,2.4,-3.4],{parent:di});
  for(const [n,k] of [['prR',0xc8372d],['prB',0x23272b]]){const g=c.group(n);c.cyl(.12,3,0xd5dade,[0,1.5,0],{parent:g,r2:.5,metal:.8});c.cyl(.5,5,0xd5dade,[0,5.5,0],{parent:g,metal:.8});c.cyl(1.9,22,k,[0,19,0],{parent:g});c.cyl(2.6,1.2,k,[0,9,0],{parent:g});c.wire([[0,0,0],[0,1,0]],.6,k,{name:n+'w'});}

  /* 3단계: 검은 머리에 침 대는 법(크게). 뒷줄 = 핀헤더 꽂기, 앞줄 = 옆 창 */
  for(const [z,k] of [[-5,0],[6,1]]){const g=c.group('head',[0,1.25,z]);c.cyl(.85,22,COL[k],[-11,0,0],{parent:g,axis:'x'});socket(g,0,0,0);}
  pin(undefined,14.1,1.25,-5,'pin3');
  {const g=c.group('win',[4.8,2.62,6]);for(const [w,d,x,z] of [[4.6,.25,0,-.95],[4.6,.25,0,.95],[.25,2.1,-2.2,0],[.25,2.1,2.2,0]])c.box(w,.12,d,0xd9590f,[x,0,z],{parent:g});}

  /* 7단계: 납땜 다리 */
  {const g=c.group('legmot',[0,LY,0]);c.cyl(10*S,26*S,0x26292d,[0,14.5*S,-8*S],{parent:g,rough:.5});c.box(22*S,16*S,18*S,0x1d2023,[0,35*S,-8*S],{parent:g,rough:.6});c.cyl(10.4*S,1.4,0x1b2730,[0,0,-8*S],{parent:g});c.box(15.4*S,1.4,14*S,0x1b2730,[0,0,S],{parent:g});
    for(const s of [-1,1]){c.sphere(1.5*S,TIN,[s*8.6*S,5*S,1.2*S],{parent:g,metal:.85,rough:.2});c.cyl(.45*S,5*S,TIN,[s*8.6*S,2.5*S,1.2*S],{parent:g,metal:.8});}
    c.box(15.4*S,5.4*S,6*S,0xf2efe4,[0,-3.1*S,8*S],{parent:g,rough:.6});c.box(13.4*S,4.4*S,4*S,0xe9e5d6,[0,-3.1*S,12.8*S],{parent:g,rough:.6});
    for(let i=0;i<6;i++){const l=c.group('lg'+i,[LX(i),.7,LZ],{parent:g});c.cyl(.75*S,1.1*S,TIN,[0,.55*S,0],{parent:l,r2:.3*S,metal:.85,rough:.2});c.cyl(.26*S,2*S,TIN,[0,S,0],{parent:l,metal:.8});
      const q=new T.Color(COL[i]);c.text(String(i+1),1.85*S,2.3*S,[LX(i),-.3*S,9.6*S],{parent:g,bg:'#'+q.getHexString(),color:i===2?'#14181c':'#ffffff'});
      const y=LY-3.1*S,a=LX(i),b=HX(i),z0=14.6*S;c.wire([[a,y,z0],[a*1.05,y*.8,z0+4],[b*.95,1.9,z0+14],[b,1.25,z0+20]],.95,GRAY,{name:'legw'});
      const h=c.group('legw',[b,1.25,z0+20],{rot:[0,-PI/2,0]});tubeX(h,2,0,0,9,1.5);c.cyl(.95,9,COL[i],[10,0,0],{parent:h,axis:'x'});socket(h,14,0,0);pin(h,28,0,0);
      if(i>0&&i<5){c.wire([[a,LY+2.2*S,LZ],[a,LY+1.6,LZ+1],[a,LY+1.9,LZ+5],[a,LY+1.6,11.2*S],[a,y+6,13*S],[a,y+1.6,z0],[a*1.05,y*.8+1.4,z0+4],[b*.95,3.4,z0+14],[b,2.9,z0+20],[b,2.9,z0+46]],.4,0xd9590f,{name:'lp'+i,seg:120});c.flow('lp'+i,0xff7a1a,{name:'lf'+i,n:5,r:1.1});}}}

  /* 8단계: 이상할 때 안쪽 모습(크게) */
  const bk=c.group('broken',[0,1,-7]);c.cyl(.85,17,GRAY,[-11.3,0,0],{parent:bk,axis:'x'});c.cyl(.45,2.4,TIN,[-1.8,0,0],{parent:bk,axis:'x',metal:.8,rough:.25});c.cyl(.85,17,COL[0],[11.3,.15,0],{parent:bk,axis:'x'});c.cyl(.45,2,TIN,[1.9,.15,0],{parent:bk,axis:'x',metal:.8,rough:.25});tubeX(bk,0,.05,0,13,1.35,{opacity:.32,color:0x4a5560}).material.depthWrite=false;
  const br=c.group('bridge',[0,1,6]);for(const [z,k] of [[-1.5,0],[1.5,1]]){c.cyl(.85,17,GRAY,[-10.8,0,z],{parent:br,axis:'x'});c.cyl(.85,17,COL[k],[10.8,0,z],{parent:br,axis:'x'});c.sphere(1,TIN,[0,0,z],{parent:br,metal:.85,rough:.2,scale:[2.5,.75,.8]});}
  c.cyl(.5,3,TIN,[.5,.3,0],{parent:br,axis:'z',name:'whisk',metal:.85,rough:.2});
},
steps:[
 {title:'홈으로 올리고 모터에 꽂기',do:['배터리를 빼 두었는지, 인두 플러그를 뽑았는지 봐요.','케이블의 **검은 머리부터** 판의 길쭉한 홈 **아래에서 위로** 올려요. 한 번에 안 들어가면 두세 개씩 넣어요.','흰 플러그를 모터의 흰 커넥터에 꽂아요. 커넥터는 **로봇 가운데 쪽**을 보고 있어요.','이은 자리 근처에 이름표를 케이블마다 **하나씩** 붙여요.'],
  table:[['케이블','모터','이름표'],['1번 선에 **점 찍은 것**','오른쪽','**오**'],['점 없는 것','왼쪽','**왼**']],
  why:'흰 플러그는 홈보다 커서 나중에는 못 올려요. 모터에 꽂아야 모터 속까지 이어졌는지 잴 수 있어요.',
  warn:'플러그는 **한 방향으로만** 들어가요. 안 들어가면 뒤집어 보고, 억지로 밀지 않아요.',
  check:'검은 머리 6개가 모두 판 위로 올라와 있고, 흰 플러그가 끝까지 들어갔어요. **왼쪽·오른쪽**은 로봇 뒤에서 앞(범퍼 쪽)을 볼 때예요.',
  cam:[-78,66,150,0,-18,4],show:['plate','slotRim','mot1','plg1','w1','c1','h1'],
  anim(t,c){const e=c.ease,T=c.T,k=c.loop(t,10),bk=e(k,9,9.9),u=e(k,.5,3)*(1-bk),sw=e(k,3.2,4.8)*(1-bk),ins=e(k,5,5.9)*(1-bk),yh=c.lerp(-22,38,u),g=c.P('plg1');
    const q0=new T.Quaternion().setFromEuler(new T.Euler(-PI/2,0,0)),q1=new T.Quaternion().setFromRotationMatrix(new T.Matrix4().makeBasis(new T.Vector3(0,1,0),new T.Vector3(0,0,-1),new T.Vector3(-1,0,0)));
    g.quaternion.copy(q0).slerp(q1,sw);g.position.set(c.lerp(-20,c.lerp(3,11,ins),sw),c.lerp(yh-54,-14,sw)-9*Math.sin(PI*sw),c.lerp(14,2,sw));g.updateMatrix();
    for(let i=0;i<6;i++){const x=-20+(i-2.5)*3,o=(i-2.5)*2,a=new T.Vector3(o,0,4).applyMatrix4(g.matrix),b=new T.Vector3(o*1.05,0,10).applyMatrix4(g.matrix);
      redraw(c,c.parts.w1[i],[a,b,[x,yh-42,14],[x,yh-32,14],[x,yh-20,14]],.9,40);c.parts.c1[i].position.set(x,yh-16,14);c.parts.h1[i].position.set(x,yh,14);}},
  labels:[{at:[-20,1.6,18.2],text:'길쭉한 홈',tone:'act',off:[-86,20]},{at:[18,-14,4],text:'모터 커넥터',off:[60,52]},{at:[44,0,-40],text:'아래 판(투명)',off:[34,-40]}]},
 {title:'멀티미터 맞추기',do:['위쪽 슬라이드를 **Ω**로 밀어요.','가운데 다이얼을 **2**로 돌려요. 화면에 **"1"**이 떠요.','빨간 침과 검은 침의 **쇠 끝을 서로 맞대요.** 숫자가 0 근처로 바뀌면 준비 끝이에요.'],
  table:[['화면','뜻'],['**"1"**','두 침 사이가 **안 이어져** 있음'],['**0 근처**','두 침 사이가 **바로 이어져** 있음']],
  why:'멀티미터가 침 하나로 전기를 조금 내보내고, 다른 침으로 돌아오는지 봐요. 그래서 케이블에 다른 전원이 있으면 안 돼요. **배터리도 USB도 빼 둬요.**',
  check:'침을 떼면 "1", 맞대면 **0.003 근처**예요. 지난번에 이 멀티미터로 쟀을 때 0.003이었어요.',
  cam:[14,82,62,14,2,-1],show:['bench','meter','slide','dial','l1','lTip','prR','prB','prRw','prBw'],
  anim(t,c){const e=c.ease,V=c.T.Vector3,k=c.loop(t,9),bk=e(k,8.2,8.9),s=e(k,.4,1.2)*(1-bk),d=e(k,1.5,2.5)*(1-bk),m=e(k,3.8,4.6)-e(k,7,7.7);c.P('meter').position.set(-8,0,0);c.move('slide',-19.2*(1-s),0,0);c.P('dial').rotation.y=-c.lerp(-PI/2,PI/4,d);c.show('lTip',m>.99);c.show('l1',m<=.99&&d>.95);
    for(const [n,z] of [['prR',-1],['prB',1]]){const g=c.P(n);g.position.set(24,2,3+z*(.15+5*(1-m)));g.rotation.set(0,-z*.55,-1.3);g.updateMatrix();const a=new V(0,30,0).applyMatrix4(g.matrix),b=new V(0,37,0).applyMatrix4(g.matrix);redraw(c,c.P(n+'w'),[a,b,[52,3,30+z*3],[24,2,36+z*3],[-6+z*2,3,27]],.6);}},
  labels:[{at:[4,10,-3],text:'① Ω',tone:'act',off:[50,-30]},{at:[3,11,5],text:'② 2',tone:'act',off:[50,-12]},{at:[24,2,3],text:'③ 침 끝 맞대기',tone:'act',off:[34,58]}]},
 {title:'검은 머리에 침 대는 법',do:['쉬운 방법: 키트의 남은 **핀헤더**를 한 칸씩 2개 똑 떼요.','떼어 낸 핀을 재려는 검은 머리 **구멍에 꽂아요.**','삐져나온 **금색 핀**에 침 끝을 대요.','핀이 없으면 검은 머리 옆면의 **작은 창**으로 보이는 쇠에 침 끝을 대도 돼요.'],
  why:'멀티미터 침은 굵어서 검은 머리 구멍에 잘 안 들어가요. 억지로 넣으면 속의 쇠가 벌어져서 나중에 헐거워져요.',
  warn:'검은 **플라스틱**에 대면 항상 "1"이 나와요. 꼭 **쇠**에 대요. 두 침 끝이 서로 닿지 않게 해요.',
  check:'침 끝이 금색 핀이나 창 속의 쇠에 닿아 있어요.',
  cam:[6,34,30,8,1,1.5],show:['bench','head','pin3','win','prR','prB'],
  anim(t,c){const e=c.ease,k=c.loop(t,9),bk=e(k,8,8.8),p=e(k,.4,1.7)*(1-bk),a=e(k,2.2,3.2)-e(k,7,7.8),b=e(k,4,5)-e(k,7,7.8),r=c.P('prR'),q=c.P('prB');c.move('pin3',9*(1-p),0,0);
    r.position.set(19.6+7*(1-a),1.65+10*(1-a),-5);r.rotation.set(-.25,0,-.75);q.position.set(4.8+5*(1-b),2.55+11*(1-b),6+4*(1-b));q.rotation.set(1.0,0,-.15);},
  labels:[{at:[20,1.4,-5],text:'핀헤더를 꽂고 금색 핀에',tone:'ok',off:[-10,-62]},{at:[4.8,2.6,6],text:'또는 옆의 작은 창에',tone:'ok',off:[-60,56]}]},
 {title:'갈색과 주황: 작은 숫자가 나와요',do:['**갈색** 검은 머리에 침 하나, **주황** 검은 머리에 다른 침 하나를 대요. 침 색은 어느 쪽이어도 돼요.','**바퀴는 손으로 돌리지 않아요.**','숫자가 멈추면 읽어서 적어요.'],
  table:[['화면','뜻'],['**작은 숫자** (처음 잰 케이블은 0.008)','정상'],['**"1"**','갈색이나 주황의 이은 자리가 끊김']],
  why:'갈색과 주황은 **모터 속 코일**(감아 놓은 구리선)로 이어져 있어요. 그래서 침에서 나온 전기가 모터를 한 바퀴 돌아서 돌아와요. 바퀴를 돌리면 모터가 스스로 전기를 만들어 숫자가 흔들려요.',
  check:'작은 숫자가 나왔어요. 처음 잰 케이블은 **0.008**이었어요. 다른 쪽도 비슷하면 좋아요.',
  show:[...FAN,'lLow','coil','path','cur'],dim:['mot'],
  anim(t,c){touch(c,0,5);c.P('cur').userData.set(t,.16);},
  labels:[{at:[14,2.5,ZI(0)],text:'갈색',tone:'act',off:[-34,-30]},{at:[14,2.5,ZI(5)],text:'주황',tone:'act',off:[-60,26]},{at:[-82,17,-14],text:'모터 속 코일',off:[14,-56]},{at:LCD,text:'작은 숫자',tone:'ok',off:[0,-44]}],
  quiz:{q:'여기서는 0 근처가 정상인데, 다음 장면에서는 왜 0 근처가 나쁠까요?',a:'갈색과 주황은 **원래 이어져 있는** 짝이에요. 다른 짝은 원래 떨어져 있어야 해요. 그래서 그쪽에서 0 근처가 나오면 선끼리 닿은 거예요.'}},
 {title:'모터 선과 센서 선: 모두 "1"',do:['침 하나를 **갈색**에 대고 그대로 둬요.','다른 침을 **빨강 → 노랑 → 초록 → 검정**으로 옮기며 화면을 봐요.','마지막으로 **주황과 검정**을 재요.'],
  table:[['재는 두 색','정상'],['갈색–빨강','**"1"** (가장 중요)'],['갈색–노랑','**"1"**'],['갈색–초록','**"1"**'],['갈색–검정','**"1"**'],['주황–검정','**"1"**']],
  why:'갈색과 주황에는 모터를 돌리는 **6V**가 흘러요. 빨강·노랑·초록·검정은 ESP32로 가는 **3.3V** 쪽이에요. 둘이 닿아 있으면 6V가 ESP32로 들어가 망가질 수 있어요.',
  warn:'한 곳이라도 **숫자가 뜨면 멈추고** 어느 두 색인지 적어요. 배선하지 않아요.',
  check:'다섯 번 모두 "1"이에요. 침이 쇠에 제대로 닿은 상태에서 본 "1"이어야 해요.',
  show:[...FAN,'l1'],
  anim(t,c){const b=seqAt(c,[1,2,3,4,4],t,D5,.8),a=seqAt(c,[0,0,0,0,5],t,D5,.8);touch(c,a.v,b.v);c.show('l1',true);},
  labels:[...[[0,1],[0,2],[0,3],[0,4],[5,4]].map(([a,b],q)=>({at:LCD,text:`${NAME[a]}–${NAME[b]}: "1"`,tone:'ok',off:[0,-44],when:when(q,5,D5,.8)})),{at:[-82,21,-20],text:'모터',off:[44,-40]}]},
 {title:'이웃한 센서 선: 0 근처만 아니면 돼요',do:['**빨강–노랑**, **노랑–초록**, **초록–검정**을 차례로 재요.','0 근처에 **계속 머무는지**만 봐요.','끝나면 **오른쪽 케이블**도 갈색–주황부터 똑같이 재요.'],
  table:[['화면','뜻'],['**"1"**','정상'],['**0보다 꽤 큰 숫자**','정상 (센서 부품을 거쳐 온 값)'],['**0.003 근처에 머묾**','옆 선과 닿음. 고쳐야 함']],
  why:'이 네 선은 모터 뒤 **센서 기판**에 함께 이어져 있어요. 그래서 "1"이 아니라 숫자가 뜰 수 있어요. 걱정할 것은 납이나 구리가 옆 선에 바로 닿은 경우뿐이에요.',
  check:'두 케이블 모두 세 짝에서 0 근처가 안 나왔어요. **갈색–주황 값 2개**(왼쪽, 오른쪽)를 적어 두었어요.',
  show:[...FAN,'lAny'],
  anim(t,c){const a=seqAt(c,[1,2,3],t,D6,.9),b=seqAt(c,[2,3,4],t,D6,.9);touch(c,a.v,b.v);},
  labels:[[1,2],[2,3],[3,4]].map(([a,b],q)=>({at:LCD,text:`${NAME[a]}–${NAME[b]}`,tone:'act',off:[0,-44],when:when(q,3,D6,.9)}))},
 {title:'납땜 다리와 검은 머리: 이번에는 0 근처',do:['케이블은 꽂아 둔 채로 로봇을 세워서 **바퀴 쪽이 위, 흰 플러그가 아래**로 오게 봐요.','모터 끝 작은 기판에 은색 다리 6개가 한 줄로 있어요. **맨 오른쪽이 1번**이에요.','**2번 다리**에 침 하나, **빨강** 검은 머리에 다른 침을 대요.','3번–노랑, 4번–초록, 5번–검정도 똑같이 재요. 다른 쪽 모터도 재요.'],
  table:[['다리 (오른쪽부터 세기)','검은 머리','정상'],['**2번**','빨강','0 근처 (0.003쯤)'],['**3번**','노랑','0 근처'],['**4번**','초록','0 근처'],['**5번**','검정','0 근처']],
  why:'앞에서 본 "1"은 선이 **끊겨 있어도** 나와요. 그래서 센서 선 네 가닥은 한쪽 끝에서 다른 쪽 끝까지 이어졌는지 따로 재요. 2번(전원)과 5번(접지)이 서로 바뀌었는지도 여기서 알 수 있어요. 바뀐 채 전원을 넣으면 센서가 망가져요.',
  warn:'다리 사이가 **2mm**로 좁아요. 침이 두 다리에 같이 닿지 않게 해요. 몸통 양옆의 **큰 납 방울 2개**는 모터 단자라서 세지 않아요. 그림의 색 번호는 설명용이고 실물에는 없어요.',
  check:'모터마다 네 곳 모두 **0 근처**예요. "1"이면 침을 다시 대 보고, 그래도 "1"이면 **옆 번호 다리**에도 대 봐요. 옆 다리에서 0 근처가 나오면 선이 바뀐 거예요.',
  cam:[16,124,124,18,6,32],show:['bench','legmot','legw','meter','slide','dial','lTip','prR','prB','prRw','prBw',...[0,1,2,3,4,5].map(i=>'lg'+i),...[1,2,3,4].flatMap(i=>['lp'+i,'lf'+i])],
  anim(t,c){const V=c.T.Vector3,a=seqAt(c,[1,2,3,4],t,D7,.9),n=a.q+1,h=3.5*Math.sin(PI*(a.v-Math.floor(a.v))),m=c.P('meter');m.position.set(...M7);c.show('lTip',a.still);
    for(let i=1;i<5;i++){const on=a.still&&i===n;c.show('lp'+i,on);c.show('lf'+i,on);if(on)c.P('lf'+i).userData.set(t,.3);}
    const r=c.P('prR'),b=c.P('prB');r.position.set(c.lerp(LX(1),LX(4),(a.v-1)/3),LY+.7+2*S+.2+h,LZ);r.rotation.set(.25,0,.85);b.position.set(c.lerp(HX(1),HX(4),(a.v-1)/3),1.7+h,14.6*S+53);b.rotation.set(-.1,0,-.95);
    for(const [g,w,p] of [[r,'prRw',[[-46,24,-22],[-34,3,-48],[16,3,-46],[46,3,-24],[56,3,5]]],[b,'prBw',[[52,9,86],[60,3,72],[58,3,56]]]]){g.updateMatrix();redraw(c,c.P(w),[new V(0,30,0).applyMatrix4(g.matrix),new V(0,38,0).applyMatrix4(g.matrix),...p],.6,40);}},
  labels:[{at:[LX(0),LY+4.5,LZ],text:'맨 오른쪽이 1번',tone:'act',off:[18,-64]},{at:[-9*S,LY+15*S,-4*S],text:'이쪽이 바퀴',off:[-46,-16]},...[1,2,3,4].map((i,q)=>({at:LCD7,text:`${i+1}번–${NAME[i]}: 0 근처`,tone:'ok',off:[0,-36],when:when(q,4,D7,.9)}))],
  quiz:{q:'앞 장면에서 빨강–노랑이 "1"이었는데, 왜 또 재나요?',a:'두 선이 **서로 안 닿았다**는 것만 알았어요. 빨강 선이 중간에서 끊겨 있어도 똑같이 "1"이 나와요. 다리에서 검은 머리까지 재야 **이어져 있다**는 것을 알 수 있어요.'}},
 {title:'값이 이상할 때',do:['먼저 **침이 쇠에 닿았는지**, **흰 플러그가 끝까지** 들어갔는지 보고 다시 재요.','그래도 이상하면 아래 표에서 찾아요.','고친 다음에는 그 케이블을 **처음부터 다시** 재요.'],
  table:[['이렇게 나오면','까닭','할 일'],['갈색–주황이 **"1"**','갈색이나 주황 이음이 끊김','두 선을 당겨 보고, 빠지는 쪽을 다시 이어요'],['다리–검은 머리가 **"1"**','그 선의 이음이 끊겼거나 번호가 바뀜','옆 번호 다리에도 대 보고, 끊긴 이음을 다시 이어요'],['다른 짝이 **0 근처**','옆 선과 닿음','그 두 색의 튜브를 벗겨 은색끼리 닿았는지 봐요'],['숫자가 계속 **흔들림**','침이 덜 닿았거나 바퀴가 돎','침을 다시 대고 바퀴를 잡아요']],
  why:'지금은 선만 떼면 고칠 수 있어요. 배선한 뒤에 찾으면 보드가 망가진 다음일 수 있어요.',
  check:'모든 값이 정상이면 케이블은 끝이에요. 다음은 배선이에요.',
  cam:[0,32,30,0,0,-.5],show:['bench','broken','bridge','whisk'],hi:['whisk'],
  anim(t,c){c.P('broken').children[2].position.x=11.3+.5*Math.max(0,Math.sin(t*2));c.P('broken').children[3].position.x=1.9+.5*Math.max(0,Math.sin(t*2));},
  labels:[{at:[0,1.2,-7],text:'튜브 속에서 끊김: "1"',tone:'bad',off:[0,-52]},{at:[.5,1.4,6],text:'옆 선과 닿음: 0 근처',tone:'bad',off:[-40,62]}]}
]});
}
