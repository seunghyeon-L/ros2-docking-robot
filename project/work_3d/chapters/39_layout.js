/* 아래층 배치. 단위 mm. 원점 = 바퀴축 가운데의 바닥, 앞 = +x, 왼쪽 = -z.
   12/13 실물 사진(위에서 2장, 밑에서 1장, 모터 확대)에서 잰 자리로 다시 그림. 기준 길이: 쉴드 78, 바퀴 65, 바퀴 간격 125. 오차 몇 mm(사진 원근).
   T자 아크릴이 판 위로 튀어나오고 안쪽 볼트가 가운데를 보고 있어서, 배터리는 볼트 앞(판 밑), GY-521은 오른쪽 모터의 T자 두 개 사이. */
{
const PI=Math.PI,H=47,TX=-22,MZ=39.7,Q=[-1,1],COL=[0x84692a,0xd2413a,0xf0c800,0x1b98a6,0x23272b,0xee7a1c];
const UND=['und','wh','tabs','mtie'],TOP=['plate',...UND,'cab'],FRONT=['esp','xl','tb','gy','thick'],REAR=['dfr','lev','sw','pw'];
const drop=(c,n,k,a,up=45)=>{const e=c.ease(k,a,a+.9);c.move(n,0,up*(1-e),0);c.show(n,k>a-.05);return e;};
GUIDE.add({id:'layout',title:'아래층 부품 놓기 (실물 그대로)',guide:'하드웨어 안내서 5-4 (W0-1, W1)',
cam:[-22,300,120,-22,40,4],
base:TOP,
build(c){
  const K=GUIDE.kit(c),T=c.T,b=(g,w,h,d,col,x,y,z,o)=>c.box(w,h,d,col,[x,y+h/2,z],{parent:g,...o}),at=(n,x,z,ry=0,y=H)=>c.group(n,[x,y,z],{rot:[0,ry,0]});
  c.box(900,4,900,0xd9c3a0,[0,-2,0],{name:'floor',rough:1});
  for(const [x,y,z,k] of [[-.2,-1,-.5,1.1],[.6,-.5,-.8,.5]]){const l=new T.DirectionalLight(0xffffff,k);l.position.set(x,y,z);c.root.add(l);}   // 밑에서 보는 장면용 빛
  /* 투명 판과 구멍 */
  const pl=c.group('plate'),sh=new T.Shape();[[-131,-38],[-120,-48.5],[50,-48.5],[52,-77],[64,-69],[76,-50],[84,-26],[88,0],[84,26],[76,50],[64,69],[52,77],[50,48.5],[-120,48.5],[-131,38]].forEach(([x,z],i)=>i?sh.lineTo(x,-z):sh.moveTo(x,-z));
  const R=(x,z,w,d)=>{const p=new T.Path();p.moveTo(x-w/2,-z-d/2);p.lineTo(x+w/2,-z-d/2);p.lineTo(x+w/2,-z+d/2);p.lineTo(x-w/2,-z+d/2);p.closePath();sh.holes.push(p);},C=(x,z,r)=>{const p=new T.Path();p.absarc(x,-z,r,0,PI*2,true);sh.holes.push(p);};
  const RIM=[];const rr=(x,z,w,d)=>{R(x,z,w,d);RIM.push([[x-w/2,z-d/2],[x+w/2,z-d/2],[x+w/2,z+d/2],[x-w/2,z+d/2]]);},cc=(x,z,r)=>{C(x,z,r);RIM.push([...Array(20)].map((_,i)=>[x+r*Math.cos(i/10*PI),z+r*Math.sin(i/10*PI)]));};
  rr(-27,0,15.6,10);rr(74.5,0,4.5,70);for(const q of Q){rr(-72,q*17,5,17);[-77,-85.5,-94].forEach(x=>rr(x,q*40,4.5,9));cc(-34,q*13.6,2.6);cc(-66,q*45,1.9);cc(-114,q*44,1.9);cc(36,q*43,1.9);cc(42,q*45,1.9);cc(-100,q*14,1.7);cc(-124,q*14,1.7);cc(62,q*56,1.9);cc(68,q*50,1.9);}
  const geo=new T.ExtrudeGeometry(sh,{depth:3,bevelEnabled:false});geo.rotateX(-PI/2);const pm=new T.Mesh(geo,c.mat(0xa9cbd6,{opacity:.3,rough:.12}));pm.position.y=H-3;pm.material.depthWrite=false;pm.renderOrder=4;pl.add(pm);
  const line=(pts,col,y)=>{const g=new T.BufferGeometry().setFromPoints([...pts,pts[0]].map(p=>new T.Vector3(p[0],y,p[1])));pl.add(new T.Line(g,new T.LineBasicMaterial({color:col})));};
  for(const y of [H+.05,H-3.05]){line(sh.getPoints().map(p=>[p.x,-p.y]),0x2f4a55,y);RIM.forEach(p=>line(p,0x2f4a55,y));}
  /* 판 밑: 모터, T자, 볼트, 회전 바퀴 */
  const u=c.group('und'),tb=c.group('tabs'),mt=c.group('mtie');
  for(const q of Q){
    b(u,41,22,20,0x1c1f22,-7.6,21.5,q*MZ,{rough:.6});c.cyl(2.7,9,0xf2f2ee,[0,32.5,q*51],{parent:u,axis:'z'});c.cyl(10.5,32,0x24272b,[-44,32.5,q*MZ],{parent:u,axis:'x',rough:.5});b(u,9,6,9,0xc9ced2,-48,39,q*(MZ-2),{metal:.5});
    c.cyl(11.5,1.5,0x1b2730,[-61,32.5,q*MZ],{parent:u,axis:'x'});b(u,1.5,15,10,0x1b2730,-61,25,q*27);c.cyl(8,5,0x34383c,[-65,32.5,q*MZ],{parent:u,axis:'x',metal:.4});b(u,6,15,9,0xf2efe4,-62,25,q*21.5);
    const w=c.group('wh',[0,32.5,q*62.5]);K.wheel(w);
    for(const z of [28.3,51]){b(tb,16,30,3,0xdfeef3,TX,21,q*z,{opacity:.6,rough:.15});}
    for(const y of [39,27]){c.cyl(1.5,13,0xc9ced3,[TX-2,y,q*23],{parent:tb,axis:'z',metal:.8});c.cyl(3,2.4,0xb9c0c6,[TX-2,y,q*25.4],{parent:tb,axis:'z',seg:6,metal:.8});}
    c.wire([[-34,48.2,q*13.6],[-34,48.4,q*30],[-34,48.2,q*49],[-34,40,q*52],[-34,24,q*49],[-34,20.5,q*40],[-34,25,q*29],[-34,38,q*17],[-34,46,q*13.6],[-34,48.2,q*13.6]],1.3,0xf2d21a,{parent:mt,seg:90});
    const cb=c.group('cab');for(let i=0;i<6;i++){const d=(i-2.5)*2.4;c.wire([[-62,27+i*2,q*17],[-64,27+i*2,q*11],[-71,34,q*(15)+d*.5],[-72,46,q*17+d],[-72,56,q*17.5+d],[-73,66,q*18+d*1.3]],.85,0xe9edf1,{parent:cb,seg:50});c.wire([[-73,66,q*18+d*1.3],[-74,76,q*19+d*1.5]],.85,COL[i],{parent:cb});c.box(2.6,14,2.6,0x22262a,[-74.6,83,q*19+d*1.6],{parent:cb});}
  }
  b(u,32,2.5,32,0xbfc6cc,-112,22,0,{metal:.7});for(const x of [-100,-124])for(const z of Q){c.cyl(2.3,20,0xcaa640,[x,34.5,z*14],{parent:u,metal:.6,seg:6});c.cyl(2.6,2,0xc9ced3,[x,H+1,z*14],{parent:u,metal:.7});}c.cyl(12.5,11,0xf4f4f1,[-118,12.5,0],{parent:u,axis:'z'});b(u,18,12,3,0xbfc6cc,-115,12,8,{metal:.6});b(u,18,12,3,0xbfc6cc,-115,12,-8,{metal:.6});
  /* 배터리(판 밑 앞). 전선은 뒤로 */
  const bt=c.group('bat',[31,23,0]);for(const z of [-19,0,19])c.cyl(9.6,66,0x15181b,[0,10,z],{parent:bt,axis:'x',rough:.25});b(bt,66,19.4,40,0x15181b,0,.3,0,{rough:.25});b(bt,8,12,26,0x15181b,-36,4,0,{rough:.3});
  c.wire([[-39,10,-3],[-50,11,-4],[-62,12,-5]],1.6,0xd5261f,{parent:bt});c.wire([[-39,10,3],[-50,11,3],[-62,12,2]],1.6,0x23272b,{parent:bt});
  for(const q of Q)for(const y of [39,27])c.cyl(2.5,6,0x2a2e33,[TX-2,y,q*18.5],{name:'btape',axis:'z',rough:.8});
  const loop=(n,p,col)=>c.wire([...p,p[0]],1.2,col,{name:n,seg:120,tension:.12});
  loop('tie1',[[38,48.4,-44],[38,48.4,44],[38,40,44],[38,22,32],[38,21.6,0],[38,22,-32],[38,40,-44]],0x2f80e6);loop('tie2',[[74.5,48.4,9],[-27,48.4,4],[-27,40,4],[-12,22,6],[30,21.6,9],[66,22,9],[74.5,38,9]],0xf08a1c);
  for(const [x,z,n,col] of [[38,-44,'t1',0x2f80e6],[38,44,'t1',0x2f80e6],[74.5,9,'t2',0xf08a1c],[-27,4,'t2',0xf08a1c]])for(const y of [H+.6,H-3.6]){const m=new T.Mesh(new T.TorusGeometry(4.6,.8,8,30),c.mat(col));m.rotation.x=PI/2;m.position.set(x,y,z);c.group(n).add(m);}
  /* XL4016: 방열판이 왼쪽, OUT이 앞 */
  const x=at('xl',-37,-9);b(x,60,1.6,38,0x1a4c94,0,4,0);for(const X of [-13,12]){b(x,22,3,9,0x17191c,X,5.6,-13);for(let i=0;i<5;i++)b(x,1.6,20,15,0x17191c,X-9.6+i*4.8,5.6,-19);b(x,9,9,2,0xb9c0c6,X,7,-7.6,{metal:.6});c.cyl(5.2,11,0xe6e8ea,[X+(X<0?-1:3),11,2],{parent:x});}
  for(let i=0;i<7;i++)c.cyl(4.6,.9,0xc77b3a,[-4+i*1.5,10,9],{parent:x,axis:'x',metal:.5});b(x,10,8,5,0x2a62c9,12,5.6,13.5);for(const X of [-26,26]){b(x,8,9,11,0x2a78d8,X,5.6,0);for(const z of [-2.7,2.7])c.cyl(1.9,.5,0xd4d9dd,[X,14.8,z],{parent:x,metal:.8});}
  c.text('OUT',9,4.4,[25,5.8,-8.5],{parent:x});c.text('IN',6,4.4,[-26,5.8,-8.5],{parent:x});c.text('+',4,4,[26,5.8,8.6],{parent:x});c.text('+',4,4,[-26,5.8,8.6],{parent:x});c.text('HW-674',12,3.2,[-6,5.8,16.8],{parent:x});
  /* 쉴드+ESP32: 23~16번 줄이 앞, USB가 오른쪽 */
  const s=at('esp',27,-2);b(s,52.5,1.6,78,0x5b2d82,0,3,0);for(const q of Q){b(s,q<0?5:2.6,8.5,48,0xe6b800,q*12.8,4.6,-13);for(const [k,col] of [[0,0x23272b],[1,0xc22a22],[2,0xe6c21a]])for(let i=0;i<17;i++){b(s,2.4,2.6,2.4,col,q*(17+k*2.7),4.6,-33+i*2.54);b(s,.6,7,.6,0xd9b24c,q*(17+k*2.7),5,-33+i*2.54,{metal:.6});}}
  b(s,27.9,1.6,51,0x121417,0,13.4,-12);b(s,18,3,20,0xcfd5da,0,15,-24,{metal:.65});b(s,18,1.2,7,0x2a2e33,0,14,-39);b(s,8,3,6,0xcfd5da,0,15,12,{metal:.65});for(const X of [-8,8])b(s,3.5,2,3.5,0xd9dee2,X,15,9);
  b(s,9,8,14,0x1b1d20,16.5,4.6,34);b(s,9,3.2,8,0xcfd5da,-14,4.6,36,{metal:.6});b(s,8,3,6,0xe4e8ea,3,4.6,36,{metal:.5});for(const X of [0,10])c.cyl(3.4,6,0xd5dade,[X,7.6,21],{parent:s});b(s,6,4,2.6,0xf2c200,-13,4.6,25);
  for(const [t,q] of [['23',1],['16',1],['32',-1],['14',-1]])c.text(t,6.4,4.4,[q*25.4,4.8,({23:-33,16:-5.5,32:-20,14:-8})[t]],{parent:s,bg:'#ffffff',color:'#5b2d82'});
  /* TB6612: 굵은 선 줄(VM이 왼쪽)이 뒤 */
  const t=at('tb',-52,30);b(t,21,1.6,21,0xc2302c,0,2,0);b(t,5.2,1.2,8,0x17191c,0,3.6,1.4);b(t,3.8,2,3,0xd9a441,0,3.6,-6);for(const q of Q){b(t,2.3,2.5,20,0x17191c,q*7.6,3.6,0);for(let i=0;i<8;i++)b(t,.64,6,.64,0xd9b24c,q*7.6,6.1,(i-3.5)*2.54,{metal:.6});}
  const tk=c.group('thick');c.cyl(1.7,8,0x23272b,[-59.6,57,20],{parent:tk});c.cyl(1.7,8,0x23272b,[-59.6,57,40],{parent:tk});
  c.wire([[-59.6,60,20],[-59,69,19],[-50,74,15],[-30,73,14.5],[-10,68,14],[-1.5,62,6],[-1.5,60,-2]],1.1,0xd2413a,{parent:tk,seg:80});c.wire([[-59.6,60,40],[-59,70,39],[-46,78,26],[-28,77,17.5],[-8,72,17],[1.2,66,8],[1.2,64,-8]],1.1,0x23272b,{parent:tk,seg:80});
  for(const [X,y,z] of [[-1.5,60,-5],[1.2,64,-11]])c.cyl(2.1,9,0xe8c52e,[X,y,z],{parent:tk,axis:'z',rough:.6});
  /* GY-521: 오른쪽 모터의 T자 두 개 사이 */
  const g=at('gy',-16,39.6);b(g,21,1.6,16,0x274f9e,0,2,0);b(g,4,1,4,0x17191c,0,3.6,1.5);b(g,20,2.5,2.3,0x17191c,0,3.6,-6.4);for(let i=0;i<8;i++)b(g,.64,8,.64,0xd9b24c,(i-3.5)*2.54,3.6,-6.4,{metal:.6});
  /* 뒤: DFR0884(검은 상자), 레버 커넥터, 스위치, 충전 구멍 */
  const d=at('dfr',-101,30);b(d,46,14,27,0x1d2023,0,4.5,0,{rough:.5});b(d,30,.4,16,0xf1f3f4,0,18.5,0);c.text('5V 3A',22,8,[0,19.1,0],{parent:d,color:'#1c232b'});for(const z of [-6,6]){c.wire([[-23,11,z],[-34,11,z],[-46,8,z*1.6],[-56,4,z*2.6]],2,0x15181b,{parent:d});b(d,15,7,11,0x15181b,-64,0,z*2.8);}
  const L=c.group('lev');[[-86,-21,0],[-86,-40,0],[-107,-40,0],[-107,-21,0],[-96,-31,1]].forEach(([X,Z,k],i)=>{const y=H+1+k*12.5;b(L,20,9,18,0x9aa2aa,X,y,Z);for(let m=0;m<4;m++)b(L,9,2.6,3.2,0xf26b1d,X+3,y+9,Z-6.6+m*4.4);const n=c.text('L'+i,9,6.4,[X-6,y+9.5,Z],{parent:L,color:'#1c232b'});});
  const sw=at('sw',-121,-4);b(sw,18,14,15,0x1d2023,0,2,0);b(sw,14,4,11,0xc8302c,0,15,0,{rot:[0,0,.16]});
  /* 전원 선: XL4016 IN, 배터리 선(판 밑 가운데로 지나 왼쪽 뒤 네모 구멍으로) */
  const pw=c.group('pw');c.wire([[-66,57,-6],[-74,60,-8],[-82,66,-16],[-82,60,-21]],1.2,0xd5261f,{parent:pw});c.wire([[-66,57,-12],[-72,66,-14],[-86,76,-26],[-92,72,-31]],1.2,0x23272b,{parent:pw});
  c.wire([[-30,35,-4],[-52,37,-3],[-74,36,-18],[-85.5,38,-40],[-85.5,50,-42],[-84,64,-46],[-78,70,-52]],1.6,0xd5261f,{parent:pw,seg:90});c.cyl(2.6,10,0xe8c52e,[-74,72,-55],{parent:pw,rot:[PI/2.6,0,-.6],rough:.6});
  c.wire([[-30,35,2],[-54,34,2],[-80,35,-16],[-94,38,-40],[-94,50,-42],[-100,62,-41]],1.6,0x23272b,{parent:pw,seg:90});
  /* 폼 양면테이프 */
  const f=c.group('foam'),fm=(X,Z,w,e,n=1)=>{for(let i=0;i<n;i++)b(f,w,1.4,e,i%2?0xe7dfc8:0xfaf6ea,X,H+i*1.5,Z,{rough:1});};for(const [X,Z] of [[8,-34],[46,-34],[8,30],[46,30],[27,-2]])fm(X,Z,10,10,2);for(const [X,Z] of [[-62,-24],[-12,-24],[-62,6],[-12,6]])fm(X,Z,9,8,3);fm(-52,30,13,10);fm(-16,36.5,17,4);fm(-16,45,17,4);fm(-101,30,38,20,2);
  /* 방향 */
  c.arrow([36,H+4,0],[80,H+4,0],0x17864a,{name:'fwd',r:2.6});
},
steps:[
 {title:'우리 로봇의 아래층 (아무것도 없을 때)',do:['**바퀴가 가까운 쪽이 앞**이에요. 그림은 사진처럼 앞이 오른쪽을 보게 그렸어요.','모터마다 **T자 아크릴 끝 두 개**가 판 위로 튀어나와 있어요. 그 위에는 보드를 못 얹어요.','모터 케이블은 뒤쪽 **길쭉한 홈 두 개**로 올라와요. 홈은 막지 않아요.'],
  why:'이 그림은 보내 준 사진에서 자리를 재서 다시 그렸어요. 몇 mm는 다를 수 있으니, 다르면 **실물이 맞아요.**',
  check:'실물에서 T자 네 개, 노란 케이블타이 두 개, 홈 두 개를 찾았어요.',
  show:[...TOP,'fwd'],hi:['tabs'],
  labels:[{at:[TX,H+4,28],text:'튀어나온 T자',tone:'act',off:[70,-44]},{at:[-72,H+30,18],text:'오른쪽 케이블',off:[-40,60]},{at:[-72,H+30,-18],text:'왼쪽 케이블',off:[-40,-56]},{at:[70,H+4,0],text:'앞',tone:'ok',off:[34,-30]}]},
 {title:'밑에서 본 모습: 배터리 자리',do:['로봇을 뒤집어 **밑에서** 본 그림이에요. 앞이 왼쪽이에요.','배터리는 **볼트보다 앞**, 두 모터 앞부분 사이예요. 볼트와 **5mm 넘게** 띄워요.','배터리 **전선이 뒤(회전 바퀴 쪽)**를 보게 돌려요.','**볼트 끝 네 개**는 절연테이프로 덮어요.'],
  why:'배터리를 볼트 사이에 끼우면 로봇이 흔들릴 때 볼트가 배터리를 찌를 수 있어요. 배터리가 찔리면 불이 날 수 있어요. 전선이 뒤를 봐야 뒤쪽 레버 커넥터까지 짧게 가요.',
  check:'배터리 뒤 끝과 볼트 사이에 손가락 끝이 들어갈 틈이 있어요.',
  cam:[-14,-262,-100,-14,40,0],show:['plate',...UND,'bat','btape'],hi:['btape'],
  anim(t,c){const k=c.loop(t,9),bk=c.ease(k,8.1,8.8),e=c.ease(k,.4,2)*(1-bk),r=c.ease(k,2.2,3.6)*(1-bk),f=c.ease(k,4,4.8)*(1-bk),g=c.P('bat');g.position.set(26+5*f,23-46*(1-e)-34*Math.sin(PI*r),0);g.rotation.y=PI*(1-r);c.show('btape',k>5.2&&k<8.2);},
  labels:[{at:[TX-2,30,-18],text:'볼트: 테이프로 덮기',tone:'bad',off:[74,-70]},{at:[40,22,0],text:'배터리',tone:'act',off:[-30,-96]},{at:[-34,34,0],text:'전선은 뒤로',tone:'ok',off:[60,10],when:t=>t%9>3.8&&t%9<8}]},
 {title:'밑에서 본 모습: 케이블타이 끼우기',do:['**파란 것:** 앞쪽 양옆의 작은 구멍끼리, 배터리를 **가로로** 한 바퀴예요.','**주황 것:** 맨 앞의 긴 홈과 가운데 네모 구멍으로, **세로로** 한 바퀴예요.','짧으면 케이블타이 두 개를 이어서 써요.','지금은 **끼워만 두고 조이지 않아요.**'],
  why:'판 위의 보드를 먼저 붙이면 구멍이 가려져서 나중에 못 끼워요. 배터리를 다는 건 선을 다 꽂고 재고 난 다음이에요.',
  warn:'케이블타이가 **배터리 전선을 누르지 않게** 옆으로 비켜 걸어요. 나중에 조일 때도 배터리가 눌려 찌그러지지 않을 만큼만 조여요.',
  check:'케이블타이 두 개가 느슨하게 걸려 있고, 판 위에서는 납작하게 누워 있어요.',
  cam:[-14,-262,-100,-14,40,0],show:['plate',...UND,'bat','btape','tie1','tie2','t1','t2'],
  anim(t,c){const k=c.loop(t,8);c.show('t1',k>.4);c.show('tie1',k>1.4);c.show('t2',k>2.8);c.show('tie2',k>3.8);},
  labels:[{at:[38,H-4,-44],text:'① 가로',tone:'act',off:[-40,-36]},{at:[-27,H-4,4],text:'② 세로',tone:'act',off:[66,40]}]},
 {title:'앞과 가운데 보드 네 개',do:['**XL4016(파란 전원)**: 왼쪽 가운데, 방열판이 왼쪽 바퀴 쪽, **OUT이 앞**이에요.','**보라색 쉴드**: XL4016과 **1cm 넘게** 띄우고, 앞은 범퍼까지 2cm 남겨요. 23~16번 줄이 앞이에요.','**TB6612(빨간 보드)**: 노란 케이블타이 뒤. **굵은 선 줄이 뒤**예요.','**GY-521(작은 파란 보드)**: 오른쪽 바퀴 옆, **T자 두 개 사이**예요.'],
  table:[['굵은 선 끝 (테이프로 감은 채)','나중에 갈 곳'],['빨강 (VM)','XL4016 **OUT +** (아래 나사)'],['검정 (GND)','XL4016 **OUT −** (위 나사)']],
  why:'사진으로 확인한 자리 그대로예요. XL4016과 쉴드 사이의 틈은 굵은 선 두 가닥이 OUT 나사로 들어갈 길이에요.',
  check:'GY-521을 눌러도 안 까딱거리고, 보드끼리 닿은 곳이 없어요.',
  show:[...TOP,...FRONT],
  anim(t,c){const k=c.loop(t,11);drop(c,'xl',k,.3);drop(c,'esp',k,1.6);drop(c,'tb',k,2.9);drop(c,'gy',k,4.2);c.show('thick',k>5.4);},
  labels:[{at:[-11,H+15,-9],text:'OUT',tone:'act',off:[-6,-74],when:t=>t%11>1.2},{at:[52,H+12,-20],text:'23~16번 줄이 앞',tone:'act',off:[26,-50],when:t=>t%11>2.5},{at:[-59.6,H+12,30],text:'굵은 선 줄이 뒤',tone:'act',off:[-54,64],when:t=>t%11>3.8},{at:[-16,H+6,40],text:'T자 사이에 GY-521',tone:'act',off:[66,34],when:t=>t%11>5.1}]},
 {title:'뒤쪽: 검은 DC 컨버터와 레버 커넥터',do:['**검은 DC 컨버터(5V, USB 2개)**는 **뒤 오른쪽**이에요. USB 선은 뒤로 빼요.','**레버 커넥터 L0~L4**는 **뒤 왼쪽**이에요. 다 안 들어가면 하나는 위에 쌓아요.','**로커 스위치**는 맨 뒤 가운데, 손이 닿는 곳이에요. 충전 구멍은 빈자리에 놓아요.','배터리 선 두 가닥은 **판 밑 가운데**로 지나 왼쪽 뒤의 작은 네모 구멍으로 올려요.'],
  why:'회전 바퀴를 조인 나사 머리가 네 개 튀어나와 있어요. 검은 상자 밑에는 양면테이프를 2겹 쌓으면 나사 위로 떠요.',
  warn:'레버 커넥터에서 **선을 하나도 빼지 않아요.** 배터리 **빨간 선만** 빠진 채로, 끝은 노란 그림처럼 테이프로 감아 둬요.',
  check:'뒤쪽 홈 두 개가 안 막혔고, L0 레버와 스위치에 손가락이 닿아요. 뒤쪽은 아직 **실물로 확인 전**이라, 안 맞으면 사진을 보내 주세요.',
  cam:[-120,270,140,-44,40,2],show:[...TOP,...FRONT,...REAR],
  anim(t,c){const k=c.loop(t,11);drop(c,'dfr',k,.3);drop(c,'lev',k,1.7);drop(c,'sw',k,3);c.show('pw',k>4.3);},
  labels:[{at:[-101,H+19,30],text:'검은 DC 컨버터 (5V)',tone:'act',off:[-30,46],when:t=>t%11>1.2},{at:[-96,H+26,-31],text:'L0~L4',tone:'act',off:[-70,-44],when:t=>t%11>2.6},{at:[-74,74,-55],text:'배터리 빨강: 감아 두기',tone:'bad',off:[60,-46],when:t=>t%11>4.5}]},
 {title:'자리가 맞으면 양면테이프로 붙이기',do:['**쉴드**: 귀퉁이 네 곳과 가운데, 2겹.','**XL4016**: 귀퉁이 네 곳, **3겹**. 밑에 T자와 볼트가 있어서 높게 띄워요.','**GY-521**: 앞뒤로 두 줄, **같은 겹수**로 평평하게.','**TB6612**: 가운데 한 조각. **검은 DC 컨버터**: 2겹.'],
  why:'보드 뒷면의 뾰족한 납땜 끝이 판에 받치면 덜렁거리고, 볼트 같은 쇠에 닿으면 합선돼요.',
  check:'옆에서 봤을 때 보드 뒷면과 볼트 사이에 틈이 보여요. 살짝 밀어도 안 움직여요.',
  show:[...TOP,...FRONT,'dfr','foam'],cam:[-60,250,170,-26,48,4],
  anim(t,c){const k=c.loop(t,8),e=c.ease(k,2,3.4)-c.ease(k,7,7.8);['esp','xl','tb','gy','dfr'].forEach(n=>c.move(n,0,34*(1-e)+.6,0));c.show('thick',e>.98);},
  labels:[{at:[-62,H+4,6],text:'XL4016: 3겹',tone:'act',off:[-76,30],when:t=>t%8<2.4},{at:[-16,H+2,45],text:'GY-521: 두 줄, 평평하게',tone:'act',off:[40,36],when:t=>t%8<2.4}]}
]});
}
