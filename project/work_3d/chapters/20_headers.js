/* 핀헤더 붙이기. 단위 mm. 근거: 주말_하드웨어_안내.md 3장.
   보드 묶음(tb, gy)의 안쪽 좌표: 뒷면 y=0, 부품 면 y=1.6, 검은 플라스틱 y=1.6~4.1. x축으로 반 바퀴 돌리면 뒷면이 위.
   핀 이름·부품 자리는 사용자가 찍은 실물 사진(12/13)대로: TB6612는 뒷면에만, GY-521은 양면에 인쇄. 브레드보드는 흔한 모양(a~j, 실물 미확인).
   두 줄 간격은 사진에서 잰 값으로 6칸(15.24mm). */
{
const P=2.54,ROW=7.62,BB=8.5,UP=BB+4.1,PI=Math.PI,px=i=>(i-3.5)*P;   // BB 브레드보드 윗면, UP 뒤집어 꽂았을 때 묶음 높이
const J4=['j1','j2','j3','j4'],ALLJ=[...J4,'jr'];
const ORDER=[[0,1],[7,1],[0,-1],[7,-1],...[1,2,3,4,5,6].map(i=>[i,1]),...[1,2,3,4,5,6].map(i=>[i,-1])];  // [핀 번호, 앞줄 1/뒷줄 -1], 뒤집힌 상태 기준
const pose=(c,n,x,y,z,rx)=>{const g=c.P(n);g.position.set(x,y,z);g.rotation.set(rx,0,0);};
const grow=(m,g)=>{m.visible=g>.01;m.scale.set(.5+.5*g,Math.max(.02,g),.5+.5*g);};
/* 보드를 왼쪽 끝을 축으로 th만큼 들뜨게(안쪽 좌표) */
const tiltZ=(m,th,x,y)=>{m.rotation.z=th;m.position.set(x-(x*Math.cos(th)-y*Math.sin(th)),y-(x*Math.sin(th)+y*Math.cos(th)),0);};
const tiltX=(m,th,y,z)=>{m.rotation.x=th;m.position.set(0,y-(y*Math.cos(th)-z*Math.sin(th)),z-(y*Math.sin(th)+z*Math.cos(th)));};
/* 멀티미터 선: 프로브 끝에서 본체까지 매번 다시 그림 */
const lead=(c,n,pts)=>{const m=c.P(n);m.geometry.dispose();m.geometry=new c.T.TubeGeometry(new c.T.CatmullRomCurve3(pts.map(p=>new c.T.Vector3(...p)),false,'catmullrom',.5),30,.6,8);};
GUIDE.add({id:'headers',title:'핀헤더 붙이기 (모터 드라이버·기울기 센서)',guide:'하드웨어 안내서 3장',
cam:[12,24,30,0,5,0],
base:['bench','tb','tbB','hF','hB'],
build(c){
  const T=c.T,GOLD=0xd9b24c,good=[[.33,1.4],[.36,1.15],[.44,.8],[.6,.42],[.82,.12],[1,0]];
  /* 곧은 핀헤더: 짧은 쪽이 아래(플라스틱 밑 3mm), 긴 쪽이 위(6mm). y0=플라스틱 아랫면 */
  const header=(par,y0,z,n=8,x0=0)=>{for(let i=0;i<n;i++){const x=x0+(i-(n-1)/2)*P;c.box(2.34,2.5,2.4,0x1d2023,[x,y0+1.25,z],{parent:par});c.box(.64,11.5,.64,GOLD,[x,y0+2.75,z],{parent:par,metal:.6});}c.box(n*P-.4,2.1,1.8,0x1d2023,[x0,y0+1.25,z],{parent:par});};
  const ring=(par,x,y,z)=>c.lathe([[.5,0],[.98,0]],0xd8a93a,[x,y,z],{parent:par,metal:.5});
  const pcb=(par,w,d,color,H)=>{c.prism([[-w,-d],[w,-d],[w,d],[-w,d]],1.6,color,[0,0,0],{parent:par,rough:.8,holes:H.map(h=>[h[0],h[1],.5])});H.forEach(([x,z])=>{ring(par,x,1.64,z);ring(par,x,-.04,z);});};
  /* 보드 인쇄 글자: 핀 줄과 직각으로 눕힘. back=true면 뒷면(뒤집었을 때 위에서 읽힘, z는 뒤집은 뒤의 자리) */
  const name=(par,s,x,z,back,ry,w=3.6)=>{const g=c.group(undefined,[0,0,0],{parent:par,rot:[back?PI:0,0,0]}),q=c.group(undefined,[x,back?.06:1.66,z],{parent:g,rot:[0,ry,0]});c.text(s,w,1.7,[0,0,0],{parent:q});q.traverse(m=>{m.renderOrder=5;});};
  const N1=['PWMA','AIN2','AIN1','STBY','BIN1','BIN2','PWMB','GND'],N2=['VM','VCC','GND','AO1','AO2','BO2','BO1','GND'],NG=['INT','AD0','XCL','XDA','SDA','SCL','GND','VCC'];
  const TBH=[];for(const z of [-ROW,ROW])for(let i=0;i<8;i++)TBH.push([px(i),z]);
  const tbBoard=par=>{pcb(par,10.5,10.5,0xb5392b,TBH);N1.forEach((n,i)=>name(par,n,px(i),ROW-3.2,true,PI/2));N2.forEach((n,i)=>name(par,n,px(i),-ROW+3.2,true,PI/2));name(par,'TB6612FNG',8.4,0,false,PI/2,7.5);
    c.box(7.4,1.1,4.6,0x1b1d20,[1.6,2.2,0],{parent:par});for(let i=0;i<8;i++)c.box(.35,.25,6.2,0xc9ced2,[-1.6+i*.92,1.75,0],{parent:par,metal:.6});
    c.box(2.9,1.9,3.6,0xd9a441,[-6.4,2.55,0],{parent:par});for(const z of [-1.2,1.2])c.box(.9,.7,1.5,0xb08a5a,[-3.6,1.95,z],{parent:par});};
  const jt=(par,x,y,z,up,nm)=>{const g=c.group(nm,[x,y,z],{parent:par,rot:[up?0:PI,0,0]});c.lathe(good,0xdde2e6,[0,0,0],{parent:g,metal:.85,rough:.16});return g;};
  /* 작업대, 브레드보드 */
  c.box(110,3,100,0xd9c3a0,[0,-1.5,0],{name:'bench',rough:.95});
  const bb=c.group('bb');c.box(80,BB,54,0xf4f2ec,[0,BB/2,1.27],{parent:bb,rough:.9});c.box(80,.1,2.6,0xcfcdc6,[0,BB+.02,1.27],{parent:bb,rough:1});
  const hz=[];for(let r=0;r<5;r++)hz.push(1.27+3.81+r*P,1.27-3.81-r*P);hz.push(1.27+19.5,1.27+22,1.27-19.5,1.27-22);
  const im=new T.InstancedMesh(new T.BoxGeometry(1.05,.06,1.05),c.mat(0x33383c),30*hz.length),mx=new T.Matrix4();let q=0;
  for(const z of hz)for(let k=-15;k<15;k++)im.setMatrixAt(q++,mx.makeTranslation((k+.5)*P,BB+.03,z));bb.add(im);
  for(const s of [-1,1]){c.box(78,.06,.5,0xc8372d,[0,BB+.03,1.27+s*24.2],{parent:bb});c.box(78,.06,.5,0x2d5fb3,[0,BB+.03,1.27+s*17.4],{parent:bb});}
  /* 브레드보드 줄 이름과, 두 핀 줄이 들어갈 구멍 16개(d줄·h줄) */
  const bl=c.group('bbL'),bh=c.group('bbH');['e','d','c','b','a'].forEach((n,r)=>{const z=1.27+3.81+r*P;for(const x of [-15.3,15.3])c.text(n,2.5,2.5,[x,BB+.09,z],{parent:bl,bg:n==='d'?'#f07a13':'#f4f2ec',color:n==='d'?'#ffffff':'#5f6b73'});});
  ['f','g','h','i','j'].forEach((n,r)=>{const z=1.27-3.81-r*P;for(const x of [-15.3,15.3])c.text(n,2.5,2.5,[x,BB+.09,z],{parent:bl,bg:n==='h'?'#f07a13':'#f4f2ec',color:n==='h'?'#ffffff':'#5f6b73'});});
  for(const z of [ROW,-ROW])for(let i=0;i<8;i++)c.box(2.1,.05,2.1,0xf07a13,[px(i),BB+.02,z],{parent:bh,rough:1});
  /* 1단계: 핀헤더 자체 */
  const h1=c.group('h1',[0,0,0]);header(h1,3,0);
  const ha=c.group('hang',[3,0,-24]);for(let i=0;i<8;i++){c.box(2.34,2.5,2.4,0x1d2023,[px(i),1.25,0],{parent:ha});c.box(.64,.64,10,GOLD,[px(i),1.25,2.2],{parent:ha,metal:.6});c.box(.64,4.4,.64,GOLD,[px(i),3.1,-2.8],{parent:ha,metal:.6});}
  const jumper=(nm,x,y,z,color,par,len=26)=>{const g=c.group(nm,[x,y,z],{parent:par});c.box(2.4,14,2.4,0x22262a,[0,7,0],{parent:g});c.box(1,2.6,.1,0x6d757c,[0,9.5,1.22],{parent:g,metal:.6});c.wire([[0,14,0],[0,18,-.5],[2,14+len*.6,-3],[7,14+len,-8]],.75,color,{parent:g});return g;};
  jumper('jump1',px(5),5.5,0,0xe0b400);
  /* 본 보드 두 개 */
  const tb=c.group('tb'),tbB=c.group('tbB',[0,0,0],{parent:tb});tbBoard(tbB);
  header(c.group('hF',[0,0,0],{parent:tb}),1.6,ROW);header(c.group('hB',[0,0,0],{parent:tb}),1.6,-ROW);
  ORDER.forEach(([i,s],k)=>jt(tbB,px(i),0,-s*ROW,false,k<4?J4[k]:'jr'));
  const br=c.sphere(1,0xdde2e6,[(px(5)+px(6))/2,-.35,-ROW],{parent:tbB,name:'bridge',metal:.85,rough:.16,scale:[1.2,.5,.7]});br.position.z=-ROW;
  const gy=c.group('gy'),gyB=c.group('gyB',[0,0,0],{parent:gy}),GH=[];for(let i=0;i<8;i++)GH.push([px(i),-6.4]);
  pcb(gyB,10.5,8,0x274f9e,GH);GH.forEach(([x,z],i)=>{name(gyB,NG[i],x,z+2.9,false,-PI/2,3);name(gyB,NG[i],x,-z-2.9,true,-PI/2,3);});c.box(4,.9,4,0x1b1d20,[.5,2.05,1.4],{parent:gyB});c.box(1.8,.8,3,0x1b1d20,[-6,2,1.2],{parent:gyB});c.box(2,.7,1.2,0xb08a5a,[6,1.95,1.2],{parent:gyB});
  header(c.group('gyH',[0,0,0],{parent:gy}),1.6,-6.4);for(let i=0;i<8;i++)if(i===7)jt(gyB,px(i),0,-6.4,false,'gj');
  c.box(12,2.5,4,0xe99a9a,[0,BB+1.25,-6.4],{name:'sup',rough:1});
  /* 2단계: 휴대폰, 종이 */
  const ph=c.group('phone',[15,21,-19],{rot:[.6,0,0]});c.box(33,1.4,17.5,0x23282d,[0,0,0],{parent:ph,rough:.4});const ps=c.group(undefined,[0,-.1,0],{parent:ph,rot:[0,0,0]});ps.scale.set(.74,1,.74);c.box(39,.1,21,0xdfe7ea,[0,.86,0],{parent:ps});
  c.box(12.5,.1,12.5,0xb5392b,[-8.5,.95,0],{parent:ps});c.box(4.4,.1,3,0x1b1d20,[-9.2,1.02,0],{parent:ps});c.box(12.5,.1,9.4,0x274f9e,[8.5,.95,0],{parent:ps});c.box(2.6,.1,2.6,0x1b1d20,[8.6,1.02,.4],{parent:ps});
  for(const [x,z] of [[-8.5,-4.6],[-8.5,4.6],[8.5,-3.2]])for(let i=0;i<8;i++)c.box(.7,.1,.7,GOLD,[x+(i-3.5)*1.45,1.02,z],{parent:ps});
  c.box(39,.1,21,0xffffff,[0,1.15,0],{parent:ps,name:'flash',opacity:0,emissive:0xffffff});
  const pa=c.group('paper',[-19,0,-25]);c.box(30,.2,25,0xfbfaf4,[0,.1,0],{parent:pa,rough:1});[['핀 이름',-8.4,10],['1 ______',-2.4,17],['2 ______',3.2,17],['3 ______',8.8,17]].forEach(([s,z,w])=>c.text(s,w,4.4,[-13+w/2,.26,z],{parent:pa,color:'#2b3238'}));
  const pe=c.group('pencil',[-18,.3,-24.4],{rot:[.2,0,-.7]});c.cyl(.15,2.4,0x2b3238,[0,1.2,0],{parent:pe,r2:1});c.cyl(1,20,0xe0a020,[0,12.4,0],{parent:pe,seg:6});
  /* 3단계: 두 방향 비교 (판 윗면 y=0) */
  c.box(66,2.4,32,0x8d979e,[0,-1.2,0],{name:'plate',rough:.8});
  const A=c.group('cmpA',[-15.5,2.4,0]);tbBoard(A);for(const z of [ROW,-ROW])header(A,1.6,z);TBH.forEach(([x,z])=>jt(A,x,0,z,false));c.box(17,2.4,9,0xf3f1ea,[0,-1.2,0],{parent:A,rough:1});
  [[1,0x8a5a33],[4,0xd9590f]].forEach(([i,k])=>jumper(undefined,px(i),4.1,ROW,k,A,16));jumper('cmpJ',px(2),4.1,ROW,0xe0b400,A,16);
  const B=c.group('cmpB',[15.5,8.5,0]);tbBoard(B);const Bd=c.group(undefined,[0,0,0],{parent:B,rot:[PI,0,0]});for(const z of [ROW,-ROW])header(Bd,0,z);TBH.forEach(([x,z])=>jt(B,x,1.6,z,true));
  /* 인두, 실납, 드라이버: 끝이 원점 */
  const ir=c.group('iron');c.cyl(.28,7,0xc7ccd1,[0,3.5,0],{parent:ir,r2:1.5,metal:.7});c.cyl(1.5,9,0xaeb5bb,[0,11.5,0],{parent:ir,metal:.7});c.cyl(2.6,16,0x2b5b88,[0,24,0],{parent:ir});c.cyl(.36,1.6,0xf4f7f9,[0,.8,0],{parent:ir,r2:.66,metal:.95,rough:.12});
  const so=c.group('wire');c.cyl(.4,18,0xb9c0c6,[0,9,0],{parent:so,metal:.8,rough:.3});
  const dr=c.group('driver');c.box(2.6,3,.6,0xaeb5bb,[0,1.5,0],{parent:dr,metal:.7});c.cyl(1.3,16,0xaeb5bb,[0,10.5,0],{parent:dr,metal:.7});c.cyl(3.4,16,0xc2452f,[0,26,0],{parent:dr,seg:8});
  /* 멀티미터 SMG M300 (모양은 단순화) */
  const me=c.group('meter',[0,0,-40]);c.box(32,7,44,0x343a40,[0,3.5,0],{parent:me});c.box(25,.3,11,0xc3cdb4,[0,7.1,-14],{parent:me});
  const L=[['1','lcdOpen',-9],['0.003','lcdShort',3]];L.forEach(([s,n,x])=>c.text(s,s==='1'?6:17,8.5,[x,7.4,-14],{parent:me,name:n,color:'#14181b'}));
  c.box(27,.3,3.4,0x14181b,[0,7.1,-2],{parent:me});['V~','V=','A=','Ω'].forEach((s,i)=>c.text(s,5,3.4,[-9.6+i*6.4,7.2,-7],{parent:me,color:s==='Ω'?'#ffd166':'#dfe5e9'}));c.box(4,1.6,3,0xffd166,[9.6,7.7,-2],{parent:me,name:'slide'});
  const di=c.group('dial',[0,7,10.5],{parent:me});c.cyl(6.6,2.2,0x1b1f23,[0,1.1,0],{parent:di});c.box(1.2,.5,5.4,0xffd166,[2.2,2.4,-2.2],{parent:di,rot:[0,-PI/4,0]});
  [['2',45],['20',90],['200',135],['500',180],['OFF',-90]].forEach(([s,a])=>{const r=a*PI/180;c.text(s,5,3.6,[Math.sin(r)*10,.2,-Math.cos(r)*9.2],{parent:di,color:s==='2'?'#ffd166':'#dfe5e9'});});
  for(const [n,k] of [['prR',0xc8372d],['prB',0x23272b]]){const g=c.group(n);c.cyl(.12,3,0xd5dade,[0,1.5,0],{parent:g,r2:.5,metal:.8});c.cyl(.5,5,0xd5dade,[0,5.5,0],{parent:g,metal:.8});c.cyl(1.9,22,k,[0,19,0],{parent:g});c.cyl(2.6,1.2,k,[0,9,0],{parent:g});c.wire([[0,0,0],[0,1,0]],.6,k,{name:n+'w'});}
},
steps:[
 {title:'핀헤더: 짧은 쪽이 보드에 들어가요',do:['**곧은 8핀** 3개를 꺼내요. 모터 드라이버(TB6612FNG)에 2개, 기울기 센서(MPU-6050 GY-521)에 1개 써요.','**ㄱ자로 꺾인 8핀**은 버리지 말고 따로 둬요. 나중에 멀티미터로 잴 때 써요.','핀의 **짧은 쪽**과 **긴 쪽**을 눈으로 찾아요.'],
  why:'핀헤더는 검은 플라스틱 띠에 금속 핀이 줄지어 박힌 부품이에요. 지금 보드에는 구멍만 있어서 점퍼선을 꽂을 데가 없어요. 짧은 쪽을 구멍에 넣어 납땜하면, 긴 쪽에 점퍼선을 꽂을 수 있어요.',
  cam:[9,24,32,0,6,-4],show:['bench','h1','hang','jump1'],
  anim(t,c){const k=c.loop(t,5);c.move('jump1',0,11*(1-c.ease(k,.6,1.9)+c.ease(k,3.9,4.8)),0);},
  labels:[{at:[px(0),10.5,0],text:'긴 쪽: 점퍼선 자리',off:[0,-40]},{at:[px(2),1.4,.4],text:'짧은 쪽: 보드 구멍에',tone:'act',off:[-40,50]},{at:[px(7)+1.2,4.2,0],text:'검은 플라스틱',off:[58,16]},{at:[px(7)+3,2.5,-24],text:'ㄱ자는 보관',off:[0,-40]}]},
 {title:'보드 앞뒤를 찍고 핀 이름 적기',do:['보드 두 개의 **앞면과 뒷면**을 휴대폰으로 찍어요. 구멍 옆 글자가 다 보이게 해요.','구멍 옆 글자를 종이에 **순서대로** 옮겨 적어요.','GY-521에서는 **VCC, GND, SCL, SDA** 네 개를 표시해 둬요. 우리가 쓰는 핀이에요.'],
  warn:'빨간 TB6612는 핀 이름이 **뒷면에만** 있어요(12/13 사진으로 확인). 로봇에 붙이면 안 보이니 사진을 꼭 남겨요.',
  why:'핀을 붙이고 나면 검은 플라스틱이 글자를 가릴 수 있어요(미확인). 이름을 모르면 나중에 모터용 6V를 엉뚱한 핀에 넣을 수 있어요.',
  check:'종이에 TB6612 핀 **16개**, GY-521 핀 **8개**의 이름이 다 있어요.',
  cam:[0,56,50,0,6,-6],show:['bench','tb','tbB','gy','gyB','phone','flash','paper','pencil'],
  anim(t,c){const k=c.loop(t,8),a=PI*(c.ease(k,2.6,3.6)-c.ease(k,6.6,7.6)),up=9*Math.sin(a);for(const [n,x] of [['tb',-12.5],['gy',12.5]])pose(c,n,x,up+1.6*(a/PI)+.1,0,a);const f=Math.max(0,1-Math.abs(k-1.8)/.15)+Math.max(0,1-Math.abs(k-5)/.15);c.fade('flash',0);c.P('flash').material.opacity=f;c.move('pencil',3*Math.sin(t*1.6),0,.5*Math.sin(t*9));},
  labels:[{at:[-12.5,1.7,9],text:'모터 드라이버 TB6612',off:[-46,-96]},{at:[12.5,1.7,6.5],text:'기울기 센서 GY-521',off:[40,38]},{at:[15,15,-12.5],text:'앞면, 뒷면 모두 찍기',tone:'act',off:[6,34]}]},
 {title:'방향: 긴 핀을 칩이 있는 면 위로',do:['칩(검은 네모)이 있는 면을 **부품 면**이라고 불러요.','**긴 핀이 부품 면 위로** 올라오게 붙일 거예요.','납땜은 그 반대쪽인 **뒷면**에서 해요.'],
  warn:'인터넷 사진은 대부분 **반대 방향**(긴 핀이 아래)이에요. 사진을 그대로 따라 하지 마세요.',
  why:'우리는 보드를 로봇 판에 양면테이프로 **눕혀** 붙여요. 긴 핀이 아래로 나오면 보드가 판에서 떠요. 점퍼선도 위에서 꽂을 수 없어요. 전기로는 두 방향이 똑같아요.',
  cam:[0,20,73,0,8.6,0],show:['plate','cmpA','cmpB','cmpJ'],
  anim(t,c){const k=c.loop(t,5);c.move('cmpJ',0,10*(1-c.ease(k,.6,1.8)+c.ease(k,3.9,4.8)),0);},
  labels:[{at:[-15.5+px(6),11.8,ROW],text:'우리: 긴 핀이 위',tone:'ok',off:[22,-74]},{at:[15.5,10.6,ROW],text:'흔한 사진: 긴 핀이 아래',off:[0,-70]},{at:[15.5,4,ROW],text:'보드가 떠서 못 붙여요',tone:'bad',off:[0,66]},{at:[-15.5,1.4,ROW],text:'납땜은 뒷면',tone:'act',off:[-6,56]}],
  quiz:{q:'누가 긴 핀을 아래로 해서 납땜했어요. 고장 난 걸까요?',a:'고장은 아니에요. 전기로는 똑같이 움직여요. 브레드보드에 꽂아 쓰기 좋은 방향이에요. 다만 우리 로봇 판에는 평평하게 붙이기 어려워요.'}},
 {title:'짧은 쪽을 부품 면 구멍에 끼우기',do:['칩이 **보이게** 보드를 놓아요.','핀헤더 2개의 **짧은 쪽**을 양쪽 구멍 줄에 하나씩 끼워요.','검은 플라스틱이 보드에 **딱 닿을 때까지** 눌러요.'],
  why:'긴 쪽을 구멍에 넣으면 위에는 짧은 핀만 남아요. 그러면 점퍼선이 제대로 안 물려요.',
  check:'검은 플라스틱과 긴 핀이 **칩과 같은 쪽**에 있어요. 짧은 핀 끝은 뒷면으로 조금 나와요.',
  cam:[12,30,36,0,6,3.6],show:['bench','tb','tbB','hF','hB'],
  anim(t,c){const k=c.loop(t,7),o=c.ease(k,6,6.9),a=c.ease(k,.4,1.8)-o,b=c.ease(k,1.8,3.2)-o;c.move('hB',0,13*(1-a),0);c.move('hF',0,13*(1-b),0);c.P('tb').position.y=1.4*Math.max(c.ease(a,.88,1),c.ease(b,.88,1));},
  labels:[{at:'hF',text:'짧은 쪽이 아래',tone:'act',off:[84,44]},{at:[-1.4,3,0],text:'칩이 보이는 면',off:[-130,-20]}]},
 {title:'뒤집어서 브레드보드에 꽂기',do:['브레드보드는 구멍이 많은 흰 판이에요. 아두이노 키트에 들어 있어요.','핀헤더가 빠지지 않게 보드와 함께 잡고 **통째로 뒤집어요.**','**긴 핀**을 브레드보드 구멍에 끝까지 꽂아요.'],
  why:'브레드보드가 두 줄을 꽉 잡아 줘서 핀이 똑바로 서요. 손으로 잡고 납땜하면 핀이 비뚤어지고 손을 델 수 있어요.',
  warn:'보드가 **흔들리거나 기울면 멈춰요.** 어떤 부품이 검은 플라스틱보다 높은 거예요. 그때는 방향을 바꿔요. 긴 핀을 먼저 브레드보드에 꽂고, 칩이 보이게 보드를 얹어서 그 면에서 납땜해요. 헷갈리면 사진을 보내 주세요.',
  check:'**뒷면이 위**를 보고, 짧은 핀 16개가 구멍으로 조금씩 올라와 있어요.',
  cam:[17,36,42,0,14,0],show:['bench','bb','tb','tbB','hF','hB'],
  anim(t,c){const k=c.loop(t,8),o=c.ease(k,6.6,7.9),a=c.ease(k,.5,1.9)*(1-c.ease(o,.4,1)),d=c.ease(k,1.9,3.1)*(1-c.ease(o,0,.55));pose(c,'tb',0,UP+12*(1-d)-4*(1-a),0,PI*a);},
  labels:[{at:'tbB',text:'뒤집으면 뒷면이 위',tone:'act',off:[-40,-112]},{at:[-13,BB,17],text:'브레드보드',off:[-30,30]}]},
 {title:'브레드보드 어디에? 홈 양쪽 d줄과 h줄',do:['브레드보드 **가운데의 긴 홈**을 찾아요. 보드는 이 홈 위에 **걸터앉아요.**','핀 한 줄(8개)은 홈에서 **두 번째 구멍 줄(d)**, 다른 한 줄은 반대쪽 **세 번째 구멍 줄(h)**에 맞춰요.','왼쪽·오른쪽으로는 어디든 괜찮아요. 넓은 가운데가 편해요.','핀 16개가 모두 구멍 위에 있는지 보고, **양쪽을 번갈아** 천천히 눌러요.'],
  why:'브레드보드는 핀을 똑바로 잡아 주는 **받침대**로만 써요. 전기를 넣지 않고, 납땜이 끝나면 **다시 빼요.** 두 줄 사이는 6칸(약 15mm)이라 홈을 사이에 두고 d와 h가 딱 맞아요.',
  warn:'맨 바깥의 **빨간·파란 줄(+, −)**에는 꽂지 않아요. 힘을 줘도 안 들어가면 멈춰요. 핀 하나가 구멍을 벗어나 있으면 휘어요.',
  check:'위에서 **PWMA, VM 같은 이름이 보이고**, 검은 플라스틱이 브레드보드에 닿아 있어요. 글자(a~j)가 없는 브레드보드면 홈에서 줄을 세요.',
  cam:[2,66,19,0,8,0],show:['bench','bb','bbL','bbH','tb','tbB','hF','hB'],
  anim(t,c){const k=c.loop(t,8),d=c.ease(k,2.4,3.9)-c.ease(k,7,7.9);pose(c,'tb',0,UP+10*(1-d),0,PI);c.fade('tb',.3+.7*d);},
  labels:[{at:[-15.3,BB,ROW],text:'한 줄은 d',tone:'act',off:[-46,34]},{at:[15.3,BB,-ROW],text:'다른 줄은 h',tone:'act',off:[52,-34]},{at:[19,BB,1.27],text:'가운데 홈',off:[20,4]}],
  quiz:{q:'두 핀 줄을 모두 홈의 같은 쪽에 꽂으면 안 될까요?',a:'들어가지 않아요. 홈 한쪽에는 구멍이 5줄뿐인데, 두 핀 줄은 6칸 떨어져 있어요. 그래서 홈을 사이에 두고 걸쳐야 해요.'}},
 {title:'끝 핀 1개만 붙이고, 평평한지 보기',do:['한 줄의 **맨 끝 핀 1개만** 납땜해요.','옆에서 봐요. 보드와 검은 플라스틱 사이에 **틈**이 있으면 기운 거예요.','기울었으면 그 핀을 **다시 녹이면서** 드라이버 끝으로 보드를 살짝 눌러요.','인두를 떼고 **5초** 동안 그대로 눌러요.'],
  warn:'뜨거운 핀과 보드를 **손가락으로 누르지 않아요.**',
  why:'한 곳만 붙어 있으면 다시 녹여서 고칠 수 있어요. 여러 곳을 붙인 뒤에는 한꺼번에 녹일 수 없어서 기운 채로 남아요.',
  check:'옆에서 볼 때 보드가 검은 플라스틱에 **틈 없이** 닿아 있어요.',
  cam:[2,20,41,-1,12.6,3],show:['bench','bb','tb','tbB','hF','hB','j1','iron','wire','driver'],
  anim(t,c){const k=c.loop(t,11),e=c.ease,flat=e(k,5.6,6.6)-e(k,10.2,10.9),th=-.062*(1-flat),b=c.P('tbB');pose(c,'tb',0,UP,0,PI);tiltZ(b,th,-10.1,1.6);
    const on=e(k,.2,.9)-e(k,2.3,3)+e(k,4.2,5)-e(k,7,7.7),w=e(k,.7,1.1)-e(k,1.9,2.5),ir=c.P('iron'),so=c.P('wire'),dr=c.P('driver');
    ir.rotation.set(.1,0,.75);ir.position.set(px(0)-.55-9*(1-on),UP+.15+9*(1-on),ROW+.1);
    so.rotation.set(.75,0,-.55);so.position.set(px(0)+.5+20*(1-w),UP+.5+22*(1-w),ROW+.4+10*(1-w));
    grow(c.P('j1'),e(k,1,2)-e(k,10.2,10.9));const h=e(k,4.8,5.4)-e(k,7.2,9);c.P('j1').children[0].material.color.setRGB(.72+.28*h,.75-.2*h,.79-.5*h);
    const p=e(k,3.9,4.9)-e(k,9.2,10);dr.rotation.set(-.12,0,-.5);dr.position.set(7+10*(1-p),UP+17.1*.062*(1-flat)+.05+14*(1-p),2.5);},
  labels:[{at:[px(0),UP+1,ROW],text:'맨 끝 1개만',tone:'act',off:[-20,84]},{at:[10,UP-1.1,ROW+1.2],text:'틈이 있나 봐요',tone:'bad',off:[30,72]}],
  quiz:{q:'16개를 다 붙인 뒤에 보드가 기운 걸 알았어요. 왜 고치기 어려울까요?',a:'16곳이 **동시에** 녹아야 보드가 움직여요. 그런데 인두로는 한 곳씩만 녹일 수 있어요. 그래서 1개만 붙였을 때 확인해요.'}},
 {title:'네 귀퉁이 먼저, 나머지 12개는 나중',do:['**같은 줄 반대쪽 끝** ②를 붙여요.','**다른 줄의 양 끝** ③, ④를 붙여요.','남은 **12개**를 하나씩 붙여요.','식으면 **양 끝을 번갈아** 살살 들어서 브레드보드에서 빼요.'],
  warn:'한 곳에 **5초 넘게** 대지 않아요. 검은 플라스틱이 녹거나 둥근 금속(패드)이 떨어져요.',
  why:'네 귀퉁이가 잡히면 나머지를 붙이는 동안 보드가 움직이지 않아요. 뺄 때 한쪽만 확 들면 핀이 휘어요.',
  check:'16곳이 모두 **매끈한 화산 모양**이에요. 휴대폰으로 확대해서 봐요.',
  cam:[5,39,30,0,12.5,-1],show:['bench','bb','tb','tbB','hF','hB',...ALLJ,'iron','wire'],
  anim(t,c){const e=c.ease,k=c.loop(t,15),D=.6,js=[...J4.map(n=>c.P(n)),...c.parts.jr],back=e(k,14,14.7),r=e(k,11,13)-back,w=r*(1-r)*4;
    pose(c,'tb',0,UP+7*r,0,PI);c.P('tb').rotation.z=.09*w*Math.sin((k-11)*7);
    js.forEach((m,i)=>grow(m,i===0?1:e(k,(i-.45)*D,(i+.05)*D+.25)*(1-back)));
    const s=Math.min(14.999,Math.max(0,k/D)),i=Math.floor(s),f=e(s-i,.55,1),A=ORDER[i],B=ORDER[Math.min(15,i+1)],off=e(k,9.3,10.2)*(1-e(k,14.2,15)),lift=2.2*Math.sin(PI*f);
    const x=c.lerp(px(A[0]),px(B[0]),f),z=ROW*c.lerp(A[1],B[1],f);const ir=c.P('iron'),so=c.P('wire');
    ir.rotation.set(-.55,0,-.6);ir.position.set(x+.5+14*off,UP+.2+lift+16*off,z-.3-10*off);so.rotation.set(.5,0,.95);so.position.set(x-.6-12*off,UP+.55+lift+12*off,z+.3);c.P('tb').updateMatrixWorld(true);},   // 이름표가 납 자리를 따라가게
  labels:[{at:'j1',text:'①',tone:'ok',off:[-44,26]},{at:'j2',text:'②',tone:'act',off:[46,30]},{at:'j3',text:'③',tone:'act',off:[-46,-26]},{at:'j4',text:'④',tone:'act',off:[46,-6]},{at:[0,UP+1,ROW],text:'나머지 12개는 마지막',off:[0,-64]}]},
 {title:'GY-521은 한 줄이라 반대쪽을 받쳐요',do:['끼우고 뒤집어 꽂는 방법은 TB6612와 같아요.','핀이 **없는 쪽** 아래에 **약 2.5mm 받침**을 넣어요. 접은 종이나 지우개 조각이면 돼요.','받침이 칩이나 작은 부품에 **닿지 않게** 해요.','끝 핀 1개를 붙이고 평평한지 본 뒤, 나머지 7개를 붙여요.'],
  why:'핀이 한쪽에만 있어서 반대쪽이 아래로 처져요. 2.5mm는 검은 플라스틱의 높이예요. 높이가 같아야 보드가 평평해요. 이 센서는 로봇에 **평평하게** 붙어야 해요.',
  check:'옆에서 보면 보드와 브레드보드가 **나란해요.**',
  cam:[36,19,9,0,11.2,.8],show:['bench','bb','gy','gyB','gyH','sup','gj','iron','wire'],
  anim(t,c){const e=c.ease,k=c.loop(t,10),s=e(k,1.2,2.6)-e(k,9,9.8),lv=e(k,1.9,2.6)-e(k,9,9.4);pose(c,'gy',0,UP,1.22,PI);tiltX(c.P('gyB'),-.15*(1-lv),1.6,-5.15);c.move('sup',0,0,-15*(1-s));
    const on=e(k,3.6,4.4)-e(k,6.2,7),w=e(k,4.2,4.7)-e(k,5.6,6.2),ir=c.P('iron'),so=c.P('wire'),z=1.22+6.4;grow(c.P('gj'),e(k,4.7,5.6)-e(k,9,9.6));
    ir.rotation.set(.6,0,-.1);ir.position.set(px(7),UP+.15+14*(1-on),z+.55+12*(1-on));so.rotation.set(-.95,0,-.2);so.position.set(px(7),UP+.5+14*(1-w),z-.6-8*(1-w));},
  labels:[{at:'sup',text:'받침 약 2.5mm',tone:'act',off:[20,74]},{at:[10,UP-.8,-6.4],text:'핀 없는 쪽이 처져요',tone:'bad',off:[10,-74]},{at:[10.2,BB+2.9,1.22+6.4],text:'검은 플라스틱 2.5mm',off:[-40,80]}]},
 {title:'멀티미터로 이웃한 핀 재기',do:['보드에 아무것도 꽂지 않은 채로 재요.','멀티미터 SMG M300의 위쪽 슬라이드를 **Ω**, 가운데 다이얼을 **2**에 맞춰요.','이웃한 두 핀에 프로브(뾰족한 쇠 끝)를 하나씩 대요. **한 칸씩 옮기며** 모두 재요.','적어 둔 핀 이름을 보고 **VM–GND**, **VCC–GND**도 재요.'],
  table:[['재는 곳','정상','고쳐야 할 때'],['이웃한 두 핀','**1**(안 이어짐) 또는 큰 값','0 근처로 계속 있음 = 납이 이어짐'],['TB6612의 VM–GND, VCC–GND','0 근처가 아님','0 근처로 계속 있음'],['GY-521의 VCC–GND','0 근처가 아님','0 근처로 계속 있음']],
  why:'눈으로는 안 보이는 가는 납이 두 핀을 이을 수 있어요. 이어진 채 전원을 넣으면 보드가 망가져요. 이름이 같은 **GND끼리는** 원래 이어져 있어서 0 근처가 정상이에요.',
  check:'이웃한 핀에서 0 근처로 머무는 곳이 **하나도 없어요.** 있으면 「납땜 한 곳 하는 법」의 이어진 납 떼기로 고쳐요.',
  cam:[0,60,46,0,3,-13],show:['bench','tb','tbB','hF','hB',...ALLJ,'bridge','meter','slide','dial','lcdOpen','lcdShort','prR','prB','prRw','prBw'],
  anim(t,c){const e=c.ease,k=c.loop(t,8),m=e(k,3.4,4.3)-e(k,7.2,8),lift=5*Math.sin(PI*m),Y=1.6+8.5;pose(c,'tb',0,Y,0,PI);
    const y=Y+1.1+lift,V=c.T.Vector3;c.show('lcdShort',m>.995);c.show('lcdOpen',m<=.995);
    for(const [n,i,s] of [['prB',1,-1],['prR',2,1]]){const g=c.P(n),x=px(i)+4*P*m+s*.25;g.position.set(x,y,ROW+.1);g.rotation.set(.25,0,-s*.95);g.updateMatrix();const a=new V(0,30,0).applyMatrix4(g.matrix),b=new V(0,40,0).applyMatrix4(g.matrix);lead(c,n+'w',[a.toArray(),b.toArray(),[s*33,12,-6],[s*16,2.5,-12],[s*7,3,-20]]);}},
  labels:[{at:[px(1)+1.27,11.4,ROW],text:'"1"이면 정상',tone:'ok',off:[-70,46]},{at:[px(5)+1.27,11.4,ROW],text:'이어지면 0 근처',tone:'bad',off:[70,46]},{at:[9.6,8,-42],text:'슬라이드 Ω',tone:'act',off:[66,-10]},{at:[4,9,-33.5],text:'다이얼 2',tone:'act',off:[84,6]}],
  quiz:{q:'VCC와 GND를 재니 숫자가 천천히 커져요. 합선일까요?',a:'아니에요. 보드 위 콘덴서(전기를 잠깐 담아 두는 부품)가 채워지는 거예요. 숫자가 0 근처에 **계속** 머물 때만 합선을 의심해요.'}}
]});
}
