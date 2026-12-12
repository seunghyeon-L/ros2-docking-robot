/* 모터 케이블 잇기. 단위 mm(길이는 화면에 맞게 줄임). 근거: 주말_하드웨어_안내.md 4장, 2-8.
   12/13 실물 사진대로: 모터 몸통 검정, 케이블은 흰 선에 파란 무늬이고 두 케이블의 무늬가 다름(안내서 4-2 무늬표). 점퍼 색은 추천 색.
   2~4단계의 케이블은 잘 보이게 폭을 2배, 길이를 0.6배로 그림(1cm = 6). */
{
const PI=Math.PI,GRAY=0xe3e8ec,TIN=0xdde2e6,COPPER=0xd07a3c;
const COL=[0x8a5a33,0xc8372d,0xe6b800,0x2e9d57,0x23272b,0xee7a1c],FLAG=['왼1 모터−','왼2 VCC','왼3 A','왼4 B','왼5 GND','왼6 모터+'];
const JX=-16;                                        // 7·9단계에서 이을 자리
const lead=(c,n,pts)=>{const m=c.P(n);m.geometry.dispose();m.geometry=new c.T.TubeGeometry(new c.T.CatmullRomCurve3(pts.map(p=>new c.T.Vector3(...p)),false,'catmullrom',.5),30,.6,8);};
const jaws=(c,a)=>{c.P('cutA').rotation.z=-a;c.P('cutB').rotation.z=a;};
/* 구리 가닥: tw=꼬인 각도, sp=퍼진 정도. x0~x0+len, 축은 x */
const strands=(c,n,x0,len,tw,sp,y,z)=>c.parts[n].forEach((m,i)=>{const p=[];for(let s=0;s<=10;s++){const u=s/10,a=i/6*PI*2+tw*u,r=.25+sp*u*u*(1+.5*(i%3));p.push(new c.T.Vector3(x0+len*u,y+r*Math.cos(a),z+r*Math.sin(a)));}m.geometry.dispose();m.geometry=new c.T.TubeGeometry(new c.T.CatmullRomCurve3(p),14,.2,7);});
GUIDE.add({id:'motorcable',title:'모터 케이블 잇기',guide:'하드웨어 안내서 4장',
cam:[0,50,50,0,0,0],
base:['bench'],
build(c){
  const T=c.T;
  c.box(170,3,170,0xd9c3a0,[0,-1.5,0],{name:'bench',rough:.95});
  const tag=(par,s,x,y,z,w=5)=>{const g=c.group(undefined,[x,y,z],{parent:par});c.box(w,.3,5,0xffffff,[0,0,0],{parent:g,rough:1});c.text(s,w,4.6,[0,.2,0],{parent:g,color:'#1c232b'});return g;};
  const tubeX=(par,x,L,r,color,o={})=>{const g=new T.CylinderGeometry(r,r,L,24,1,true);g.rotateZ(PI/2);const m=new T.Mesh(g,c.mat(color,{double:true,rough:.5,...o}));m.position.set(x,0,0);(typeof par==='string'?c.P(par):par).add(m);return m;};
  /* 암 단자: 길이 14, 축은 x, 열린 끝이 +x */
  const socket=(par,x,y,z)=>{c.box(14,2.5,2.5,0x22262a,[x+7,y,z],{parent:par});c.box(.1,1.1,1.1,0x6d757c,[x+14.02,y,z],{parent:par});c.box(2.8,.1,1,0x6d757c,[x+4.5,y+1.26,z],{parent:par,metal:.6});};
  /* 흰 6핀 커넥터(케이블 쪽): 앞이 -z */
  const plug=par=>{c.box(13.4,4.4,8,0xf2efe4,[0,0,0],{parent:par,rough:.6});for(let i=0;i<6;i++)c.box(1,.12,2.6,0xb9b6ab,[(i-2.5)*2,2.22,.6],{parent:par});};
  /* 모터 뒤쪽: 엔코더 기판이 +z를 봄. 모양은 단순화 */
  const motor=par=>{c.box(23,19,36,0x24262a,[0,0,-43],{parent:par,rough:.5});c.cyl(9.6,24,0x2b2e33,[0,0,-13],{parent:par,axis:'z',metal:.6});c.box(24,21,1.6,0x24303a,[0,0,0],{parent:par});c.cyl(3.6,2.4,0x111417,[0,5.9,2],{parent:par,axis:'z'});
    c.box(16,1,5.4,0xf2efe4,[0,-8.4,3.4],{parent:par});c.box(16,1,5.4,0xf2efe4,[0,-2.6,3.4],{parent:par});for(const s of [-1,1])c.box(1,6.8,5.4,0xf2efe4,[s*7.6,-5.5,3.4],{parent:par});for(let i=0;i<6;i++)c.box(.5,.5,4.4,0xd9b24c,[(i-2.5)*2,-5.5,3],{parent:par,metal:.6});};
  /* 1단계: 완성 모습. 선은 앞(커넥터)에서 뒤(암 단자)로 */
  const fin=c.group('fin');const fp=c.group('finPlug',[0,2.3,37],{parent:fin});plug(fp);
  for(let i=0;i<6;i++){const a=(i-2.5)*2,b=(i-2.5)*9;c.wire([[a,2.3,33],[a*1.15,2.2,29],[b,1.3,17],[b,1.3,-1]],.8,GRAY,{parent:fin});const t=new T.Mesh(new T.CylinderGeometry(1.35,1.35,12,20).rotateX(PI/2),c.mat(0x4a5560));t.position.set(b,1.35,-4);fin.add(t);
    c.wire([[b,1.3,-6],[b,1.3,-12],[b,1.3,-20]],.8,COL[i],{parent:fin});const s=c.group(undefined,[b,1.35,-20],{parent:fin,rot:[0,PI/2,0]});socket(s,0,0,0);tag(fin,String(i+1),b,2.5,11);}
  /* 2~4단계: 실물 무늬 케이블. 커넥터 끝 x=X0, 자르는 곳 x=XC(13cm), 1번이 뒤(-z). 모터는 납땜 다리가 위로 오게 책상 끝에 걸침 */
  const X0=-36,XC=42,XF=24,R=1.5,BLUE='#1f9be0';
  c.box(150,3,110,0xd9c3a0,[43,-1.5,0],{name:'deskR',rough:.95});
  const ink=(kind,L)=>{const cv=document.createElement('canvas'),k=14;cv.width=Math.max(8,Math.round(L*k));cv.height=28;const g=cv.getContext('2d');g.fillStyle=g.strokeStyle=BLUE;g.lineWidth=5;
    const bar=(x,w)=>g.fillRect(x*k,1,w*k,26),sym=(x,a)=>{const u=x*k,v=14;g.beginPath();if(a){g.moveTo(u-9,v-9);g.lineTo(u+9,v+9);g.moveTo(u-9,v+9);g.lineTo(u+9,v-9);}else{g.moveTo(u-11,v);g.lineTo(u+11,v);g.moveTo(u,v-11);g.lineTo(u,v+11);}g.stroke();};
    const rep=(per,f)=>{for(let x=0;x<L+per;x+=per)f(x);};
    ({txt:()=>{g.globalAlpha=.5;g.font='700 20px sans-serif';rep(13,x=>g.fillText('AWM 2468',x*k,21));g.globalAlpha=1;g.fillStyle='#15181b';rep(9,x=>g.fillRect((x+2)*k,9,34,11));},long:()=>rep(26,x=>bar(x,21)),xb:()=>rep(12,x=>{sym(x+2,1);bar(x+4.6,5.4);}),pb:()=>rep(12,x=>{sym(x+8,0);bar(x,5.4);}),
      min:()=>rep(5.5,x=>g.fillRect((x+1)*k,9,26,11)),ll:()=>rep(36,x=>{bar(x,24);bar(x+27,6);}),x:()=>rep(7,x=>sym(x+3,1)),blk:()=>rep(8,x=>bar(x+1,4)),dot:()=>rep(9,x=>{g.beginPath();g.arc((x+3)*k,14,7,0,7);g.fill();}),p:()=>rep(7,x=>sym(x+4,0)),none:()=>0})[kind]();
    const t=new T.CanvasTexture(cv);t.encoding=T.sRGBEncoding;t.anisotropy=4;return t;};
  const KA=['txt','long','xb','pb','min','ll'],KB=['none','long','x','blk','dot','p'],ZW=i=>(i-2.5)*4;
  /* 곧은 선 한 토막(par 안에서 x=a~b) + 윗면 인쇄 */
  const seg=(par,a,b,z,kind)=>{c.cyl(R,b-a,0xf1f4f6,[(a+b)/2,R,z],{parent:par,axis:'x',rough:.55});if(kind==='none')return;const m=new T.Mesh(new T.PlaneGeometry(b-a,1.9),new T.MeshBasicMaterial({map:ink(kind,b-a),transparent:true,depthWrite:false,toneMapped:false}));m.rotation.x=-PI/2;m.position.set((a+b)/2,2*R+.04,z);m.renderOrder=3;par.add(m);};
  const bigPlug=(par,x,s)=>{const g=c.group(undefined,[x,3.6,0],{parent:par,rot:[0,s*PI/2,0]});g.scale.set(1.9,1.2,1.5);plug(g);};
  const num=(par,x)=>{for(let i=0;i<6;i++){const q=new T.Color(COL[i]);(c.text(String(i+1),3.7,3.7,[x,2*R+.3,ZW(i)],{parent:par,bg:'#'+q.getHexString(),color:i===2?'#14181c':'#ffffff'})).traverse(m=>{m.renderOrder=6;});}};
  const mot2=(n,z)=>{const g=c.group(n,[-60,-5,z],{rot:[0,PI/2,0]}),h=c.group(undefined,[0,0,0],{parent:g,rot:[0,0,PI]});h.scale.set(1.7,1.5,1.4);motor(h);return g;};
  for(const [n,K,z] of [['cabA',KA,0],['cabB',KB,0]]){const g=c.group(n,[0,0,z]);bigPlug(g,-43,-1);K.forEach((k,i)=>seg(g,X0,XF,ZW(i),k));num(g,X0+5);
    K.forEach((k,i)=>{const f=c.group(n+'f'+i,[XF,0,ZW(i)],{parent:g});seg(f,0,XC-XF,0,k);c.cyl(.7,.3,COPPER,[XC-XF+.05,R,0],{parent:f,axis:'x',metal:.5});});
    const q=c.group(n+'r',[0,0,0],{parent:g});K.forEach((k,i)=>{seg(q,XC+.2,70,ZW(i),k);});bigPlug(q,77,1);}
  mot2('mA',0);mot2('mB',0);
  const ru=c.group('ruler',[0,0,20]);c.box(86,.8,9,0xf7e9b8,[X0+42,.4,0],{parent:ru,rough:.9});for(let k=0;k<=13;k++)c.box(.35,.1,k%5?2.2:3.8,0x2b3238,[X0+k*6,.86,-4.4+(k%5?1.1:1.9)],{parent:ru});[[0,'0'],[5,'5'],[10,'10'],[13,'13cm']].forEach(([k,t])=>c.text(t,k===13?9:4.6,4.2,[X0+k*6-(k===13?1:0),.9,1.9],{parent:ru,color:k===13?'#b4460a':'#1c232b'}));
  c.box(.5,.2,36,0xd9590f,[XC,.15,3],{name:'cutline'});
  /* 리드 커터: 원점이 자르는 자리, 날은 -x, 손잡이는 +x, 평평한 면이 z=0 */
  const ct=c.group('cut'),ci=c.group(undefined,[13,0,0],{parent:ct});
  for(const [n,s] of [['cutA',1],['cutB',-1]]){const h=c.group(n,[0,0,0],{parent:ci}),sh=new T.Shape([[-17,0],[-17,.9],[-11,3.6],[-2,6],[3.5,5],[5,0],[4,-3],[0,-1],[-4,0]].map(p=>new T.Vector2(p[0],p[1]*s)));
    const g=new T.Mesh(new T.ExtrudeGeometry(sh,{depth:s>0?2.4:2.3,bevelEnabled:false}),c.mat(0x9aa5ad,{metal:.7,double:true}));g.position.z=s>0?0:.05;h.add(g);const pt=[[3,-2*s],[14,-7*s],[44,-9*s]];for(let i=0;i<2;i++){const [x0,y0]=pt[i],[x1,y1]=pt[i+1],L=Math.hypot(x1-x0,y1-y0);c.cyl(i?2.5:1.9,L,i?0x2d6fb3:0x8b959c,[(x0+x1)/2,(y0+y1)/2,1.2],{parent:h,rot:[0,0,Math.atan2(y1-y0,x1-x0)-PI/2]});c.sphere(2.5,0x2d6fb3,[x1,y1,1.2],{parent:h});}}
  c.cyl(3,3.2,0x6b757d,[0,0,1.2],{parent:ci,axis:'z',metal:.7});
  /* 4단계: F-F 점퍼 6가닥. 가운데가 살짝 들림 */
  for(let i=0;i<6;i++)for(const s of [-1,1]){const g=c.group('half'+i+(s<0?'L':'R'),[0,0,18-i*7.6]);c.wire([[0,5,0],[s*9,3.8,0],[s*16,1.5,0],[s*22,1.25,0]],.85,COL[i],{parent:g});const k=c.group(undefined,[s*22,1.25,0],{parent:g,rot:[0,s<0?PI:0,0]});socket(k,0,0,0);}
  /* 5단계: 벗기기(크게). 선 축 x, 끝이 x=4 */
  c.cyl(.75,24,COL[3],[-11.5,0,0],{axis:'x',name:'sWire'});for(let i=0;i<6;i++){const a=i/6*PI*2;c.cyl(.17,4.4,COPPER,[1.75,.27*Math.cos(a),.27*Math.sin(a)],{axis:'x',name:'sCore',metal:.45});}c.cyl(.19,4.4,COPPER,[1.75,0,0],{axis:'x',name:'sCore',metal:.45});
  const sl=c.group('slug',[2.25,0,0]);tubeX(sl,0,3.5,.75,COL[3]);tubeX(sl,0,3.5,.46,0x1f7a42);for(const s of [-1,1]){const r=new T.Mesh(new T.RingGeometry(.46,.75,24),c.mat(COL[3],{double:true}));r.rotation.y=PI/2;r.position.x=s*1.75;sl.add(r);}
  const tn=c.group('turn',[-4.6,0,0]);{const t=new T.Mesh(new T.TorusGeometry(2,.16,10,40,PI*1.55),c.mat(0xd9590f));t.rotation.y=PI/2;tn.add(t);const a=PI*1.55,h=new T.Mesh(new T.ConeGeometry(.5,1.3,16),c.mat(0xd9590f));h.position.set(0,2*Math.sin(a),-2*Math.cos(a));h.rotation.x=a-PI;h.rotation.set(0,0,0);h.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),new T.Vector3(0,Math.cos(a),Math.sin(a)));tn.add(h);}
  const dim=(n,x0,x1,y,z,t=.12)=>{c.box(x1-x0,t,t,0xb4460a,[(x0+x1)/2,y,z],{name:n});for(const x of [x0,x1])c.box(t,1,t,0xb4460a,[x,y+.35,z],{name:n});};
  dim('dim5',.5,4,-1.9,.8);dim('dimF',XF,XC,.4,21,.5);
  /* 6단계: 꼬기와 납 먹이기. 뒤(회색)는 끝난 것, 앞(초록)은 하는 중 */
  c.cyl(.75,24,GRAY,[-11.5,0,-5],{axis:'x',name:'tA'});c.cyl(.47,3.8,TIN,[2.2,0,-5],{axis:'x',name:'tA',metal:.85,rough:.2});c.sphere(.47,TIN,[4.1,0,-5],{name:'tA',metal:.85,rough:.2});
  c.cyl(.75,24,COL[3],[-11.5,0,2],{axis:'x',name:'tB'});for(let i=0;i<6;i++)c.wire([[0,0,2],[4,0,2]],.2,COPPER,{name:'tS',metal:.45});
  const co=c.group('coat',[.5,0,2]);c.cyl(.5,3.6,TIN,[1.8,0,0],{parent:co,axis:'x',metal:.85,rough:.2});c.sphere(.5,TIN,[3.6,0,0],{parent:co,metal:.85,rough:.2});
  const ir=c.group('iron');c.cyl(.28,7,0xc7ccd1,[0,3.5,0],{parent:ir,r2:1.5,metal:.7});c.cyl(1.5,9,0xaeb5bb,[0,11.5,0],{parent:ir,metal:.7});c.cyl(2.6,16,0x2b5b88,[0,24,0],{parent:ir});c.cyl(.36,1.6,0xf4f7f9,[0,.8,0],{parent:ir,r2:.66,metal:.95,rough:.12});
  const so=c.group('wire');c.cyl(.4,24,0xb9c0c6,[0,12,0],{parent:so,metal:.8,rough:.3});
  /* 7·9단계: 앞줄(z=8)은 맞는 순서, 뒷줄(z=-12)은 튜브를 잊은 것 */
  const gr=c.group('gw',[0,.9,8]);c.cyl(.9,36,GRAY,[JX-21,0,0],{parent:gr,axis:'x'});c.cyl(.55,4,TIN,[JX-1.4,0,-.2],{parent:gr,axis:'x',metal:.85,rough:.2});
  const cw=c.group('cw',[0,.9,8]);c.cyl(.9,37,COL[3],[JX+21.5,0,0],{parent:cw,axis:'x'});c.cyl(.55,4,TIN,[JX+1.4,0,.2],{parent:cw,axis:'x',metal:.85,rough:.2});socket(cw,JX+40,.4,0);
  c.sphere(1,TIN,[JX,.95,8],{name:'joint9',metal:.85,rough:.18,scale:[2.9,.95,1]});
  const bw=c.group('bad',[0,.9,-12]);c.cyl(.9,36,GRAY,[JX-21,0,0],{parent:bw,axis:'x'});c.cyl(.9,18,COL[3],[JX+12,0,0],{parent:bw,axis:'x'});c.sphere(1,TIN,[JX,.05,0],{parent:bw,metal:.85,rough:.18,scale:[3.2,.95,1]});socket(bw,JX+21,.4,0);
  for(const [n,z] of [['tube',8],['tubeBad',-12]]){const g=c.group(n,[0,n==='tube'?.95:1.95,z]);tubeX(g,0,17,1.9,0x4a5560);for(const s of [-1,1]){const r=new T.Mesh(new T.RingGeometry(1.6,1.9,24),c.mat(0x7d8993,{double:true}));r.rotation.y=PI/2;r.position.x=s*8.5;g.add(r);}}
  const fl=c.group('flag',[15.5,0,8]);c.box(13,.25,10,0xf6efd8,[0,1.9,4.2],{parent:fl,rough:1});c.box(13,1.9,.3,0xf6efd8,[0,.95,-1],{parent:fl,rough:1});c.text(FLAG[3],12,5.5,[0,2.08,4.6],{parent:fl,color:'#1c232b'});
  /* 8단계: 겹쳐 붙이기(크게) */
  const ja=c.group('ja',[0,.75,-.45]);c.cyl(.75,26,GRAY,[-15,0,0],{parent:ja,axis:'x'});c.cyl(.45,3.6,TIN,[-.2,0,0],{parent:ja,axis:'x',metal:.85,rough:.2});c.sphere(.45,TIN,[1.6,0,0],{parent:ja,metal:.85,rough:.2});
  const jb=c.group('jb',[0,.75,.45]);c.cyl(.75,26,COL[3],[15,0,0],{parent:jb,axis:'x'});c.cyl(.45,3.6,TIN,[.2,0,0],{parent:jb,axis:'x',metal:.85,rough:.2});c.sphere(.45,TIN,[-1.6,0,0],{parent:jb,metal:.85,rough:.2});
  c.sphere(1,0xe6ebee,[0,.8,0],{name:'blob',metal:.85,rough:.16,scale:[2.5,.72,1.05]});
  for(const x of [-7.4,7.4]){const s=new T.Shape([[-4.2,0],[-1.5,1.65],[1.5,1.65],[4.2,0]].map(p=>new T.Vector2(...p)));const m=new T.Mesh(new T.ExtrudeGeometry(s,{depth:3.6,bevelEnabled:false}),c.mat(0xe3c67e,{rough:1}));const g=c.group('tape',[x-1.8,.02,0],{rot:[0,PI/2,0]});g.add(m);}
  dim('dim7',JX,JX+21.5,.3,13.5,.35);
  dim('dim8',-1.5,1.5,.3,3,.14);
  c.arrow([-4.5,2.7,-.45],[-9,2.7,-.45],0xb4460a,{name:'pull',r:.22});c.arrow([4.5,2.7,.45],[9,2.7,.45],0xb4460a,{name:'pull',r:.22});
  /* 10단계: 이름표 달린 여섯 끝(앞뒤로 나란히)과 멀티미터 */
  const en=c.group('ends');for(let i=0;i<6;i++){const z=-15+i*7,zi=(i-2.5)*2+3;c.wire([[-78,2.3,zi],[-66,2,zi],[-54,1.3,z],[-44,1.25,z]],.8,GRAY,{parent:en});const t=tubeX(en,-40,12,1.35,0x4a5560);t.position.y=1.35;t.position.z=z;c.wire([[-35,1.25,z],[-20,1.25,z],[2,1.25,z]],.8,COL[i],{parent:en});socket(en,2,1.25,z);
    const f=c.group(undefined,[-16,2.3,z],{parent:en});c.box(22,.25,5.6,0xfbf5e0,[0,0,0],{parent:f,rough:1});c.text(FLAG[i],21,5.2,[0,.18,0],{parent:f,color:'#1c232b'});}
  const me=c.group('meter',[0,0,-46]);c.box(32,7,44,0x343a40,[0,3.5,0],{parent:me});c.box(25,.3,11,0xc3cdb4,[0,7.1,-14],{parent:me});
  c.text('1',6,8.5,[-9,7.4,-14],{parent:me,name:'lcdOpen',color:'#14181b'});c.text('0.0xx',17,8.5,[3,7.4,-14],{parent:me,name:'lcdLow',color:'#14181b'});
  c.box(27,.3,3.4,0x14181b,[0,7.1,-2],{parent:me});['V~','V=','A=','Ω'].forEach((s,i)=>c.text(s,5,3.4,[-9.6+i*6.4,7.2,-7],{parent:me,color:s==='Ω'?'#ffd166':'#dfe5e9'}));c.box(4,1.6,3,0xffd166,[9.6,7.7,-2],{parent:me});
  const di=c.group(undefined,[0,7,10.5],{parent:me});c.cyl(6.6,2.2,0x1b1f23,[0,1.1,0],{parent:di});c.box(1.2,.5,5.4,0xffd166,[2.2,2.4,-2.2],{parent:di,rot:[0,-PI/4,0]});[['2',45],['20',90],['200',135],['500',180],['OFF',-90]].forEach(([s,a])=>{const r=a*PI/180;c.text(s,5,3.6,[Math.sin(r)*10,.2,-Math.cos(r)*9.2],{parent:di,color:s==='2'?'#ffd166':'#dfe5e9'});});
  for(const [n,k] of [['prR',0xc8372d],['prB',0x23272b]]){const g=c.group(n);c.cyl(.12,3,0xd5dade,[0,1.5,0],{parent:g,r2:.5,metal:.8});c.cyl(.5,5,0xd5dade,[0,5.5,0],{parent:g,metal:.8});c.cyl(1.9,22,k,[0,19,0],{parent:g});c.cyl(2.6,1.2,k,[0,9,0],{parent:g});c.wire([[0,0,0],[0,1,0]],.6,k,{name:n+'w'});}
},
steps:[
 {title:'선 6개의 한쪽 끝을 점퍼선으로 바꿔요',do:['모터(홀 엔코더 TT 모터 SFB-049) 케이블은 **양쪽 끝이 모두 흰 6핀 커넥터**(PH2.0)예요.','한쪽 끝을 자르고, 6가닥마다 **점퍼선 반쪽**을 납땜해서 이어요.','모터 2개에 6가닥씩, 모두 **12곳**이에요.'],
  table:[['번호','하는 일','점퍼 색(제안)'],['**1**','모터 −','갈색'],['**2**','엔코더 VCC(전원)','빨강'],['**3**','A 신호','노랑'],['**4**','B 신호','초록'],['**5**','엔코더 GND','검정'],['**6**','모터 +','주황']],
  warn:'모터 쪽 선은 모두 **흰색에 파란 무늬**예요. 색이 아니라 **번호(무늬)**로 구분해요. 무늬는 다음 장면에 있어요.',
  why:'흰 커넥터는 핀 간격이 좁아서 모터 드라이버와 ESP32 쉴드에 안 꽂혀요. 엔코더는 바퀴가 얼마나 돌았는지 세는 센서예요. 그래서 선이 모터용 2개, 엔코더용 4개예요.',
  cam:[0,68,60,0,0,9],show:['bench','fin','finPlug'],
  labels:[{at:[-6.5,3,37],text:'모터에 꽂는 쪽',off:[-64,-8]},{at:[22.5,1.5,-3],text:'이은 곳',tone:'act',off:[46,16]},{at:[0,1.5,-34],text:'보드에 꽂는 쪽 (암 단자)',off:[0,-30]}]},
 {title:'무늬로 번호 읽기 (자르기 전에)',do:['케이블을 모터에 꽂고 **납땜 다리 6개가 위로** 보이게 놓아요. 로봇을 뒤집으면 그렇게 돼요.','모터 몸통이 왼쪽이면 **맨 위쪽 선이 1번**이에요. 그 선에 펜으로 점을 찍어요.','그림의 색 번호표를 보고 선 무늬와 번호를 맞춰 봐요. **두 케이블의 무늬가 달라요.**'],
  table:[['번호','첫 번째 케이블','두 번째 케이블'],['**1** 모터−','작은 글자(점 찍음)','무늬 없음'],['**2** 전원','긴 띠','긴 띠'],['**3** A','× 와 네모','×'],['**4** B','**+ 와 네모**','네모'],['**5** 접지','짧은 막대 −','작은 점 •'],['**6** 모터+','긴 줄과 토막','**작은 +**']],
  warn:'**+ 무늬**가 첫 번째에서는 **4번**, 두 번째에서는 **6번**이에요. 무늬만 외우지 말고 그 케이블의 줄을 봐요.',
  why:'1번을 반대쪽부터 세면 2번(전원)과 5번(접지)이 바뀌어서 엔코더가 망가질 수 있어요.',
  cam:[6,122,92,6,0,13],show:['deskR','cabA',...[0,1,2,3,4,5].map(i=>'cabAf'+i),'cabAr','mA','cabB',...[0,1,2,3,4,5].map(i=>'cabBf'+i),'cabBr','mB'],
  anim(t,c){c.move('cabA',0,0,-19);c.move('mA',0,0,-19);c.move('cabB',0,0,19);c.move('mB',0,0,19);},
  labels:[{at:[10,3,-33],text:'첫 번째 케이블',tone:'act',off:[0,-30]},{at:[10,3,33],text:'두 번째 케이블',tone:'act',off:[0,34]}],
  quiz:{q:'두 번째 케이블에서 + 무늬 선은 몇 번이고, 어떤 색 점퍼와 이을까요?',a:'**6번(모터+)**이고 **주황**이에요. 첫 번째 케이블의 + 무늬는 4번(B 신호)이라 초록이에요. 이 둘을 바꾸면 모터 전기가 ESP32로 들어갈 수 있어요.'}},
 {title:'커넥터에서 13cm 되는 곳을 싹둑',do:['케이블은 **모터에 꽂은 채로** 책상에 평평하게 펴요.','자의 **0**을 흰 커넥터 끝에 맞추고 **13cm**에 펜으로 선을 그어요.','리드 커터로 6가닥을 **직각으로 한 번에** 잘라요. 한 번에 안 되면 2~3가닥씩 나눠 잘라요.','두 번째 케이블도 똑같이 잘라요.'],
  why:'여기에 점퍼 반쪽(약 10cm)이 붙으면 23cm쯤 돼요. ESP32까지 가고도 남아서, 잘못 납땜해도 끝을 잘라 내고 다시 할 수 있어요.',
  warn:'**모터에 꽂힌 쪽이 13cm**로 남아야 해요. 반대쪽을 길게 남기지 않게 자르기 전에 한 번 더 봐요. 잘린 선은 날카로우니 손가락을 날에서 떼요.',
  check:'모터마다 13cm 선이 달려 있어요. 흰 플러그가 달린 **남은 조각 2개**는 예비라서 버리지 않아요.',
  cam:[8,116,86,8,0,14],show:['deskR','cabA',...[0,1,2,3,4,5].map(i=>'cabAf'+i),'cabAr','mA','ruler','cutline','cut','cutA','cutB'],
  anim(t,c){const e=c.ease,k=c.loop(t,7),inn=e(k,.6,1.8)-e(k,3.5,4.6),g=c.P('cut');g.rotation.set(-.35,-PI/2,0);g.scale.set(1.6,1.6,1.6);g.position.set(42,2.5+26*(1-inn),-5+50*(1-inn));jaws(c,.3*(1-e(k,2,2.5)+e(k,2.9,3.4)));c.move('cabAr',11*(e(k,2.6,3.4)-e(k,6.1,6.9)),0,0);},
  labels:[{at:[3,1,24],text:'모터 쪽 13cm',tone:'ok',off:[-30,46]},{at:[42,3,-13],text:'여기를 잘라요',tone:'act',off:[0,-56]},{at:[56,3,-11],text:'예비로 보관',off:[36,-30]}]},
 {title:'끝에서 3cm까지 여섯 가닥 떼어 놓기',do:['자른 끝의 **가운데(3번과 4번 사이)**를 손톱이나 커터 끝으로 살짝 벌려요.','양쪽을 잡고 **3cm쯤까지** 천천히 찢어요. 붙어 있는 선이라 손으로 떨어져요.','셋으로 나뉜 것도 한 가닥씩 떼어요.','떼어 낸 뒤 무늬를 다시 보고 1번부터 6번까지 **순서대로 펴 놓아요.**'],
  why:'한 가닥씩 떨어져 있어야 튜브를 끼우고 인두를 댈 수 있어요. 3cm보다 길게 찢으면 나중에 선이 엉켜요.',
  warn:'커터 끝으로 깊게 누르면 선의 겉껍질이 베여요. **구리가 보이면** 그 앞에서 잘라 내고 다시 해요.',
  check:'모터 쪽은 한 덩어리로 붙어 있고, 끝 3cm만 여섯 가닥으로 벌어져 있어요. 옆면에 구리가 보이는 선이 없어요.',
  cam:[12,82,60,12,0,8],show:['deskR','cabA',...[0,1,2,3,4,5].map(i=>'cabAf'+i),'mA','dimF'],
  anim(t,c){const e=c.ease,k=c.loop(t,7);for(let i=0;i<6;i++){const a=e(k,.5,1.8)-e(k,6,6.8),b=e(k,2,3.4)-e(k,6,6.8);c.P('cabAf'+i).rotation.y=(i<3?.16:-.16)*a-((i%3)-1)*.2*b;}},
  labels:[{at:[33,1,23],text:'3cm',tone:'act',off:[50,16]},{at:[-6,3,-11],text:'여기는 붙은 채로',tone:'ok',off:[-20,-44]}]},
 {title:'점퍼선 6가닥을 반으로 자르기',do:['**F-F 점퍼선**을 꺼내요. 양쪽 끝이 모두 구멍(암 단자)인 선이에요.','갈색, 빨강, 노랑, 초록, 검정, 주황을 **1가닥씩** 골라요.','6가닥 모두 **가운데**를 잘라요.','같은 색 반쪽을 하나는 왼쪽 모터, 하나는 오른쪽 모터에 써요.'],
  warn:'잘린 조각이 튈 수 있어요. 다른 손으로 가리고 잘라요.',
  why:'두 모터에 같은 번호, 같은 색을 쓰면 배선할 때 헷갈리지 않아요.',
  check:'반쪽이 모터마다 **6개씩**, 모두 12개예요. 없는 색은 다른 색으로 바꾸고 종이에 적어요.',
  cam:[7,77,68,0,0,3.5],show:['bench','cut','cutA','cutB',...[0,1,2,3,4,5].flatMap(i=>['half'+i+'L','half'+i+'R'])],
  anim(t,c){const e=c.ease,k=c.loop(t,9),D=.85,S=.9,back=e(k,8,8.8),s=Math.min(5,Math.max(0,(k-S)/D)),i=Math.floor(s),f=e(s-i,.6,1),inn=e(k,.1,S)-e(k,6,7),z=c.lerp(18-i*7.6,18-Math.min(5,i+1)*7.6,k<S?0:f),g=c.P('cut');
    g.rotation.set(-.3,-PI/2,0);g.scale.set(1,1,1);g.position.set(0,5+26*(1-inn),z+50*(1-inn));const u=k<S?0:(k<S+6*D?((k-S)/D)%1:0);jaws(c,.3*(1-e(u,.12,.32)+e(u,.42,.6)));
    for(let j=0;j<6;j++){const o=e(k,S+(j+.3)*D,S+(j+.62)*D)*(1-back);c.move('half'+j+'L',-6*o,0,0);c.move('half'+j+'R',6*o,0,0);}},
  labels:[{at:[-34,2.5,-20],text:'왼쪽 모터용 6개',tone:'ok',off:[14,-38]},{at:[34,2.5,-20],text:'오른쪽 모터용 6개',tone:'ok',off:[-14,-38]}]},
 {title:'끝을 3~4mm만 벗기기',do:['리드 커터 날로 피복(겉 고무)을 **살짝만** 물어요.','그대로 **한 바퀴** 돌려서 자국을 내요.','끝 쪽으로 당겨서 피복을 **3~4mm** 벗겨요.','모터 선 6개와 점퍼 반쪽 6개를 모두 똑같이 해요.'],
  why:'이 선은 가늘어서 굵은 선용 와이어 스트리퍼가 잘 안 맞아요. 커터를 세게 물면 속의 구리 가닥까지 잘려서 선이 약해져요.',
  check:'구리 가닥이 **끊기지 않고** 3~4mm 보여요. 잘라 낸 남은 케이블로 먼저 연습해요.',
  cam:[5,8.5,21,-.5,.6,0],show:['sWire','sCore','slug','turn','dim5','cut','cutA','cutB'],
  anim(t,c){const e=c.ease,k=c.loop(t,8),inn=e(k,.2,1.1)-e(k,5.2,6),pull=e(k,3.5,4.7),g=c.P('cut'),back=e(k,7.2,7.8);g.scale.set(1,1,-1);g.rotation.set(.7,PI/2,0);g.position.set(.5+6.5*pull,12*(1-inn),-16*(1-inn));jaws(c,.3-.262*(e(k,1.1,1.6)-e(k,5,5.4)));
    c.move('slug',6.5*pull,-9*e(k,5,6),0);c.show('slug',true);if(k>6.4)c.move('slug',9*(1-back),0,0);c.show('turn',k>1.5&&k<3.6);c.P('turn').rotation.x=-PI*2*e(k,1.7,3.4);},
  labels:[{at:[2.25,-2,.8],text:'3~4mm',tone:'act',off:[0,34]},{at:[-9,.75,0],text:'피복',off:[-10,66]}]},
 {title:'꼬고, 납을 얇게 먹이기',do:['구리 가닥을 손가락으로 **한 방향으로 꼬아요.**','인두로 가닥을 데우고, 실납을 **가닥에** 대요.','납이 스며들어 **은색**이 되면 실납을 먼저, 인두를 나중에 떼요.','서로 이을 **양쪽 끝 모두** 똑같이 해요.'],
  why:'이것을 예비 납땜이라고 해요. 미리 납을 먹여 두면 두 선을 붙일 때 1~2초 만에 녹아서 합쳐져요. 안 꼬면 가닥이 퍼져서 옆 선에 닿을 수 있어요.',
  check:'가닥이 하나로 뭉쳐서 **은색으로 반짝여요.** 납이 방울처럼 크게 뭉치면 너무 많은 거예요.',
  cam:[5,14,20,0,0,-1.2],show:['tA','tB','tS','coat','iron','wire'],
  anim(t,c){const e=c.ease,k=c.loop(t,9),back=e(k,8.2,8.9),tw=e(k,.3,1.6)*(1-back);strands(c,'tS',.2,4,7*tw,.5*(1-tw),0,2);const on=e(k,1.9,2.7)-e(k,5.6,6.5),w=e(k,2.9,3.5)-e(k,4.9,5.5),g=(e(k,3.5,4.9))*(1-back),ir=c.P('iron'),so=c.P('wire'),co=c.P('coat');
    ir.rotation.set(.35,0,-.75);ir.position.set(2.6+12*(1-on),.35+14*(1-on),2.4+4*(1-on));so.rotation.set(-.2,0,.75);so.position.set(1.4-16*(1-w),.8+17*(1-w),1.9);co.visible=g>.01;co.scale.set(Math.max(.05,g),1,1);},
  labels:[{at:[3.4,0,-5],text:'다 된 끝: 은색',tone:'ok',off:[56,-46]},{at:[-6,.7,2],text:'꼰 다음 납 먹이기',tone:'act',off:[-10,84]}]},
 {title:'잇기 전에 수축튜브부터 끼우기',do:['수축튜브(3파이)를 **15~20mm**로 잘라요. 데우면 줄어들어서 선을 꽉 감싸는 튜브예요.','**납땜하기 전에** 한쪽 선에 끼워요.','이을 자리에서 **2cm 넘게** 떨어뜨려 둬요.'],
  warn:'가장 흔한 실수예요. 12곳 모두 **튜브 먼저, 납땜 나중**이에요.',
  why:'이어 버리면 한쪽은 커넥터, 한쪽은 단자로 막혀서 튜브를 넣을 길이 없어요. 튜브를 가까이 두면 인두 열에 미리 줄어들어서 못 움직여요.',
  check:'인두를 들기 전에, 끼워 둔 튜브를 **손가락으로 한 번 짚어요.**',
  cam:[5,57,67,5,0,1],show:['bench','gw','cw','tube','bad','tubeBad','dim7'],
  anim(t,c){const e=c.ease,k=c.loop(t,8),back=e(k,7,7.9),a=e(k,.3,2.2)*(1-back),b=e(k,2.5,3.4)*(1-back);c.P('tube').position.x=c.lerp(JX-13,JX+30,a);c.move('gw',-24*(1-b),0,0);const h=c.loop(k,2);c.P('tubeBad').position.x=JX+21+14+8.7+9*(1-e(h,.2,.9)+e(h,1.1,1.9));},
  labels:[{at:[JX,.9,8],text:'이을 자리',off:[0,-32]},{at:[JX+30,2.8,8],text:'튜브 먼저',tone:'ok',off:[14,-34]},{at:[JX+10.7,.3,13.5],text:'2cm 넘게',tone:'act',off:[0,30]},{at:[JX+35,2.5,-12],text:'이은 뒤에는 막혀서 못 들어가요',tone:'bad',off:[-40,-46]}],
  quiz:{q:'튜브를 깜빡하고 이미 납땜했어요. 어떻게 할까요?',a:'이은 곳을 다시 녹여서 떼고, 튜브를 끼운 뒤 다시 이어요. 튜브가 모자라면 식은 뒤에 **절연테이프**로 감아요. 은색 납이 보이는 채로 두면 옆 선에 닿아 합선될 수 있어요.'}},
 {title:'3mm 겹쳐 붙이고, 당겨 보기',do:['두 끝을 나란히 **3mm** 겹쳐요. 마스킹테이프로 책상에 붙이면 편해요.','인두를 **1~2초** 대요. 두 끝의 납이 녹아서 하나가 돼요.','인두를 떼고, 식을 때까지 **움직이지 않아요.**','식으면 양쪽을 **살짝 당겨** 봐요.'],
  warn:'붙이기 전에 **번호와 색**을 한 번 더 봐요. 1 갈색, 2 빨강, 3 노랑, 4 초록, 5 검정, 6 주황이에요.',
  why:'당겨서 빠지는 이음은 로봇이 흔들릴 때 끊겨요. 튜브를 덮기 전인 지금이 고치기 가장 쉬워요.',
  check:'당겨도 **안 빠지고**, 두 선이 매끈한 은색 납으로 합쳐져 있어요.',
  cam:[2,15,20,0,.4,.2],show:['bench','ja','jb','blob','tape','dim8','iron','pull'],
  anim(t,c){const e=c.ease,k=c.loop(t,9),back=e(k,8.2,8.9),on=e(k,.6,1.5)-e(k,3.3,4.2),m=e(k,1.7,2.8)*(1-back),ir=c.P('iron'),b=c.P('blob');ir.rotation.set(-.5,0,-.55);ir.position.set(.2+9*(1-on),1.3+13*(1-on),-.2-5*(1-on));b.visible=m>.01;b.scale.set(2.5*(.5+.5*m),.72*Math.max(.05,m),1.05*(.6+.4*m));
    const p=e(k,5.4,5.9)-e(k,7.6,8),s=p*(.5+.5*Math.sin((k-5.4)*6));c.show('pull',p>.05);c.parts.pull.forEach((a,i)=>a.position.x=a.userData.home.p.x+(i?1:-1)*.7*s);const u=e(k,4.5,5.3)-back;c.parts.tape.forEach(a=>{a.position.y=.02+12*u*(1-u);a.position.z=-8.5*u;a.scale.y=1-.85*u;});},
  labels:[{at:[0,.4,3],text:'3mm 겹치기',tone:'act',off:[0,42]},{at:[9.9,1.4,.45],text:'튜브는 이쪽에 멀리',off:[-10,72]},{at:'tape',text:'마스킹테이프',off:[14,-62]}]},
 {title:'튜브를 덮어 데우고, 이름표 달기',do:['튜브를 이은 곳 **한가운데**로 옮겨요. 은색 납이 안 보여야 해요.','**인두 옆면**이나 라이터 불꽃 끝으로 데워요. 튜브가 줄어들어 선을 꽉 물어요.','마스킹테이프를 깃발처럼 접어서 **암 단자 가까이** 붙여요.','표대로 번호와 이름을 적어요. 왼쪽 모터는 **왼**, 오른쪽 모터는 **오**예요.'],
  table:[['왼쪽','오른쪽','같이 적을 이름'],['**왼1**','**오1**','모터−'],['**왼2**','**오2**','VCC'],['**왼3**','**오3**','A'],['**왼4**','**오4**','B'],['**왼5**','**오5**','GND'],['**왼6**','**오6**','모터+']],
  warn:'라이터는 한곳에 오래 대지 말고 **계속 움직여요.** 종이와 폼보드는 멀리 치워요.',
  why:'맨 납이 옆 선에 닿으면 합선돼요. 이름표가 없으면 배선할 때 2번과 5번을 바꿔 꽂기 쉬워요.',
  check:'12곳 모두 튜브가 꽉 물고 이름표가 있어요. **왼쪽**은 로봇 뒤에서 앞(범퍼 쪽)을 볼 때 왼쪽이에요.',
  cam:[5,58,61,5,0,9],show:['bench','gw','cw','tube','joint9','flag','iron'],
  anim(t,c){const e=c.ease,k=c.loop(t,10),back=e(k,9,9.8),s=e(k,.2,1.3)*(1-back),q=e(k,2.1,3.9)*(1-back),on=e(k,1.3,2)-e(k,4,4.8),f=e(k,4.6,5.2)*(1-back),tb=c.P('tube'),ir=c.P('iron'),fl=c.P('flag');tb.position.x=c.lerp(JX+30,JX,s);const r=1-.4*q;tb.scale.set(1-.06*q,r,r);tb.position.y=.95;
    const x=JX+6.5*Math.cos(Math.min(PI*2,Math.max(0,k-2)*PI));   // 인두 옆면을 튜브에 대고 왔다 갔다
    ir.rotation.set(-1.12,0,-.64);ir.position.set(x-3+14*(1-on),.95+1.9*r+1.2-1.7+18*(1-on),11.6-16*(1-on));fl.visible=f>.01;fl.scale.setScalar(Math.max(.05,f));},
  labels:[{at:[JX,1,8],text:'이은 곳을 덮기',tone:'act',off:[-20,50]},{at:[17,1.5,8],text:'여기에 이름표',tone:'ok',off:[10,72]}]},
 {title:'전원을 넣기 전에 여섯 선 재기',do:['케이블은 **모터에 꽂아 두고**, 암 단자 6개는 아무 데도 안 꽂아요. 전원 스위치는 꺼요.','멀티미터 SMG M300의 슬라이드를 **Ω**, 다이얼을 **2**에 맞춰요.','아래 표대로 두 암 단자에 프로브를 하나씩 대요. 안 들어가면 남는 **핀헤더 핀**을 꽂고 거기에 대요.','오른쪽 모터(오1~오6)도 똑같이 재요.'],
  table:[['재는 곳','정상','아니면'],['**1–6**','작은 값 (0.00x~0.0xx 예상, 미확인)','"1"이면 1번이나 6번 이음이 끊김'],['**1–2, 1–3, 1–4, 1–5**','모두 **"1"**(안 이어짐)','0 근처면 다시 납땜'],['**6–5**','**"1"**','0 근처면 다시 납땜'],['**2–3, 3–4, 4–5**','0 근처가 아님','0 근처면 옆 선과 닿음']],
  why:'1번과 6번에는 모터를 돌리는 **6V**가 빠르게 켜졌다 꺼졌다 해요(PWM). 1번과 2번이 이어져 있으면 그 6V가 ESP32의 **3.3V 선**으로 들어가서 ESP32가 망가질 수 있어요.',
  check:'표의 모든 줄이 정상이고, 12곳을 살짝 당겨도 안 빠져요. 1–6 값은 종이에 적어요.',
  cam:[2,76,62,2,0,-9.5],show:['bench','ends','meter','lcdOpen','lcdLow','prR','prB','prRw','prBw'],
  anim(t,c){const e=c.ease,k=c.loop(t,13),V=c.T.Vector3,z=i=>-15+i*7;
    const R=[[0,5],[2.6,1],[4.4,2],[6.2,3],[8,4]];let ri=5;const mv=.7;for(let j=1;j<5;j++)ri=c.lerp(ri,R[j][1],e(k,R[j][0],R[j][0]+mv));ri=c.lerp(ri,5,e(k,12.1,12.9));
    const bi=5*(e(k,9.8,10.7)-e(k,12.1,12.9));const low=k<2.5||k>12.95;c.show('lcdLow',low);c.show('lcdOpen',!low);
    const hop=x=>2.5*Math.sin(PI*(x-Math.floor(x)));for(const [n,i,y] of [['prR',ri,0],['prB',bi,1]]){const g=c.P(n);g.position.set(16.2+hop(i)*.8,1.3+hop(i)+(n==='prB'&&bi>0&&bi<5?5*Math.sin(PI*bi/5):0),z(i));g.rotation.set(n==='prR'?.28:-.28,0,-1.12);g.updateMatrix();const a=new V(0,30,0).applyMatrix4(g.matrix),b=new V(0,37,0).applyMatrix4(g.matrix);lead(c,n+'w',[a.toArray(),b.toArray(),[50-y*3,9,-30-y*5],[32,3,-44-y*4],[16,3,-42-y*5]]);}},
  labels:[{at:[-12,8,-58],text:'1–6: 작은 값',tone:'ok',off:[-64,4]},{at:[12,8,-58],text:'나머지: "1"',tone:'ok',off:[62,4]},{at:[-36,1.5,-15],text:'모터에 꽂은 채',off:[0,-32]}],
  quiz:{q:'1번과 6번 사이에서 "1"이 나왔어요. 무슨 뜻일까요?',a:'1번이나 6번 이음이 **끊긴** 거예요. 두 선은 모터 속 코일(감긴 구리선)로 이어져 있어서 작은 값이 나와야 해요. 커넥터가 모터에 꽂혀 있는지 먼저 보고, 그다음 두 이음을 다시 봐요.'}}
]});
}
