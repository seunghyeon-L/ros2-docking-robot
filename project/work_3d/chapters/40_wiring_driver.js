/* 배선 그림 공용 부품: 40·50·60장이 같이 씀(40이 먼저 읽힘). 보드 윗면 y=0, 핀 간격 8(실제 2.54mm를 약 3배로).
   쉴드는 쓰는 줄만 그림. 줄 순서는 ESP32 DevKitC V4 핀 순서(안테나 쪽이 -z). 쉴드·TB6612·GY-521 실물의 핀 자리는 미확인이라 글에서 "인쇄 이름대로"라고 알린다. */
GUIDE.hw=(()=>{
  const K={갈:0x8a5230,빨:0xd5281f,주:0xf07a13,노:0xf0c30e,초:0x2f9e44,파:0x2566c8,보:0x8a46c0,회:0x9aa3ab,검:0x22262b,금:0xd9b24c,테이프:0xf4d03a};
  const H={K,
    /* 세운 핀들. list=[[x,z,받침색]...] */
    pins(c,name,list){list.forEach(([x,z,b])=>{c.box(6.6,2.6,6.6,b??0x1c1f22,[x,1.3,z],{name});c.box(1.7,7,1.7,K.금,[x,6,z],{name,metal:.6});});},
    /* F-F 점퍼의 검은 머리(암 단자). 핀 위에 씌운 모습 */
    head(c,g,p){c.box(5.4,9.4,5.4,0x2b2f34,[p[0],7.5,p[1]],{parent:g,rough:.5});},
    /* 이어진 핀의 이름을 선과 같은 색으로 칠함(그 선의 묶음 안에 넣어 같이 나타남). 핀 이름은 p에서 정해짐 */
    mark(c,g,txt,x,z,w,color){const d=new c.T.Color(color),lum=d.r*.3+d.g*.59+d.b*.11;c.text(txt,w,7,[x,.3,z],{parent:g,bg:'#'+d.getHexString(),color:lum>.42?'#14181c':'#ffffff'});},
    
    /* F-F 점퍼 한 가닥: 핀 a[x,z] -> 핀 b[x,z]. via=[[x,y,z]...]로 길을 정함.
       n/nx: a쪽 번호와 그 글자 x, m:[이름,x]: b쪽 핀 이름, cap:[글,x,z,폭]: 아래쪽 색 이름표('L'+이름) */
    jumper(c,name,a,b,color,o={}){const g=c.group(name),h=o.h??30,m=k=>[a[0]+(b[0]-a[0])*k,h,a[1]+(b[1]-a[1])*k];H.head(c,g,a);H.head(c,g,b);
      const w=c.wire([[a[0],12,a[1]],[a[0],17,a[1]],...(o.via||[m(.28),m(.72)]),[b[0],17,b[1]],[b[0],12,b[1]]],1.3,color,{parent:g,seg:70});if(o.n)H.mark(c,g,o.n,o.nx,a[1],10.5,color);if(o.m)H.mark(c,g,o.m[0],o.m[1],b[1],12,color);if(o.cap)H.mark(c,c.group('L'+name),o.cap[0],o.cap[1],o.cap[2],o.cap[3]||43,color);g.userData.curve=w.userData.curve;return g;},
    /* 점퍼를 하나씩 위에서 꽂는 움직임. 다 꽂히면 hold초 쉬고 다시 */
    plug(c,names,t,per=.65,hold=5){const k=c.loop(t,names.length*per+hold);names.forEach((n,i)=>{const e=c.ease(k,i*per+.1,i*per+.75);c.move(n,0,26*(1-e),0);c.fade(n,e);c.fade('L'+n,e);});},
    /* TB6612FNG: 전원 쪽(x=-21)과 명령 쪽(x=21). 핀 순서는 12/13 실물 사진과 같음 */
    TB:{VM:[-21,-28],VCC:[-21,-20],GNDm:[-21,-12],AO1:[-21,-4],AO2:[-21,4],BO2:[-21,12],BO1:[-21,20],GNDp:[-21,28],PWMA:[21,-28],AIN2:[21,-20],AIN1:[21,-12],STBY:[21,-4],BIN1:[21,4],BIN2:[21,12],PWMB:[21,20],GND:[21,28]},
    tb(c){c.box(56,4,76,0x17635a,[0,-2,0],{name:'tb',rough:.8});c.box(7,2.6,15,0x16181b,[0,1.3,0],{name:'tb'});c.text('모터 드라이버 TB6612',30,3.6,[0,.12,34.6],{name:'tb'});
      Object.entries(H.TB).forEach(([n,[x,z]])=>{H.pins(c,'tb',[[x,z]]);c.text(n.replace(/[mp]$/,''),11.5,5.6,[x*.5,.12,z],{name:'tb'});});},
    /* 쉴드 한쪽 줄: S가 xs, dir쪽으로 V, G, 번호, ESP32. 돌려주는 at(번호,'S'|'V'|'G') = 핀 [x,z] */
    shield(c,rows,xs,dir){const X={S:xs,V:xs+8*dir,G:xs+16*dir},col={S:0xe0b21a,V:0xc22a22,G:0x1c1f22},zr=i=>(i-(rows.length-1)/2)*8;
      c.box(65,4,82,0x3a4650,[xs+26.5*dir,-2,0],{name:'sh',rough:.85});
      rows.forEach((r,i)=>{Object.keys(X).forEach(k=>H.pins(c,'sh',[[X[k],zr(i),col[k]]]));c.text(String(r),9,6.4,[xs+25.5*dir,.12,zr(i)],{name:'sh'});});
      Object.keys(X).forEach(k=>{c.text(k,6,6,[X[k],.12,zr(rows.length-1)+9],{name:'sh'});});
      const e=xs+45*dir;c.box(21,3,64,0x14171a,[e,5.5,0],{name:'sh'});c.box(26,4,60,0x22262b,[e,2,0],{name:'sh'});c.box(15,3,18,0xb9c0c6,[e,8.5,-19],{name:'sh',metal:.7});c.box(15,1,7,0x2a2e33,[e,7.4,-31.5],{name:'sh'});c.box(8,4,7,0xb9c0c6,[e,8.6,30],{name:'sh',metal:.8});c.text('ESP32',16,6,[e,7.2,4],{name:'sh'});
      return (r,k)=>[X[k],zr(rows.indexOf(r))];},
    /* 홀 엔코더 TT 모터. 흰 커넥터 가운데가 pos, 몸통은 -x쪽(flip이면 +x). ord: 1번이 -z쪽이면 1, +z쪽이면 -1. ws: 바퀴가 있는 쪽(z) */
    motor(c,name,pos,o={}){const s=o.flip?-1:1,ord=o.ord||1,ws=o.ws||1,g=c.group(name,pos),q={parent:g};
      c.box(7,8,34,0xf3f2ec,[0,0,0],q);for(let i=0;i<6;i++)c.text(String(i+1),4.6,4.8,[0,4.1,(i-2.5)*5.2*ord],{parent:g,color:'#20262b'});
      c.box(2,22,30,0x1d5a3c,[-4.6*s,3,0],q);c.cyl(9,20,0x2b2e33,[-16*s,3,0],{...q,axis:'x',metal:.6});c.box(34,18,18,0x24262a,[-43*s,3,0],q);
      const w=c.group(undefined,[-50*s,3,ws*15],q);c.cyl(20,9,0x24282c,[0,0,0],{parent:w,axis:'z'});c.cyl(13.5,9.6,0xe8b923,[0,0,0],{parent:w,axis:'z'});for(let i=0;i<3;i++)c.box(3.4,26,10.2,0x24282c,[0,0,0],{parent:w,rot:[0,0,i*Math.PI/3]});c.box(5,5,10.8,0xffffff,[0,16.6,0],{parent:w});
      g.userData.wheel=w;return i=>[pos[0]+3.6*s,pos[1],pos[2]+(i-3.5)*5.2*ord];},
    /* 모터 케이블 한 가닥: 커넥터 s[x,y,z] -> 핀 e[x,z]. 가운데 검은 관 = 납땜한 곳(수축튜브) */
    lead(c,name,s,e,color,o={}){const g=c.group(name),d=Math.sign(e[0]-s[0]),y=o.h??26;let p=[s,[s[0]+6*d,s[1]+1,s[2]],...(o.via||[[(s[0]+e[0])/2,y,(s[2]+e[1])/2]]),[e[0],17,e[1]],[e[0],12,e[1]]];
      const w=c.wire(o.back?p.slice().reverse():p,1.25,color,{parent:g,seg:70}),cv=w.userData.curve;H.head(c,g,e);const a=o.sl||[.34,.48];c.wire([0,.5,1].map(k=>{const v=cv.getPointAt(o.back?1-a[0]-(a[1]-a[0])*k:a[0]+(a[1]-a[0])*k);return [v.x,v.y,v.z];}),1.9,0x15181b,{parent:g});g.userData.curve=cv;return g;},
    /* 굵은 선(187 리드와이어) */
    thick(c,name,pts,color){return c.wire(pts,1.9,color,{name,seg:80});},
    /* 절연테이프로 감은 끝 */
    tape(c,name,p,rot=[0,0,0]){c.cyl(3.1,13,K.테이프,p,{name,axis:'x',rot,rough:.5});},
    /* XL4016: 방열판을 위(-z)로 두고 볼 때 왼쪽 IN, 오른쪽 OUT, 위 나사 −, 아래 나사 + (README 3-1) */
    xl(c,name,pos,s=1){const g=c.group(name,pos);g.scale.setScalar(s);const q={parent:g};
      c.box(50,3,38,0x1c4f9c,[0,-1.5,0],q);[-12,9].forEach(x=>{c.box(15,15,5,0xaab2b8,[x,7.5,-13],{...q,metal:.6});for(let i=-2;i<3;i++)c.box(1.4,15,4,0xc4cbd0,[x+i*3.2,7.5,-9],{...q,metal:.6});});
      [[-1,'IN'],[1,'OUT']].forEach(([k,n])=>{c.box(9,9,17,0x2f7d4a,[k*20.5,4.5,3],q);c.text(n,9,5,[k*10.5,.12,14.5],{...q});[['−',-4.2],['+',4.2]].forEach(([sg,z])=>{c.cyl(2.3,.8,0xd4d9dd,[k*20.5,9.2,3+z],{...q,metal:.8});c.text(sg,6.5,6.5,[k*12.5,.12,3+z],q);});});
      c.box(5,5,5,0x2a62c9,[0,2.5,5],q);c.cyl(1.2,1,K.금,[0,5.4,5],{...q,metal:.7});c.text('Radj',8,3.6,[0,.12,11],q);
      const f=(k,sg)=>[pos[0]+k*25*s,pos[1]+3*s,pos[2]+(3+sg*4.2)*s];return {INm:f(-1,-1),INp:f(-1,1),OUTm:f(1,-1),OUTp:f(1,1)};},
    /* 멀티미터 M300: 위 슬라이드 = 무엇을, 다이얼 = 범위. sets: {이름:[슬라이드 칸 0~3, 다이얼 글자]}, reads: {이름:화면 글자} */
    meter(c,pos,sets,reads,s=1){const g=c.group('meter',pos);g.scale.setScalar(s);const q={parent:g};c.box(50,6,82,0xd9a520,[0,-3.2,0],q);c.box(46,6.6,78,0x23282d,[0,-3.1,0],q);c.box(40,.8,21,0xc3cfba,[0,.4,-25],q);
      ['~V','V=','A=','Ω'].forEach((n,i)=>c.text(n,9,6,[(i-1.5)*10.5,.4,-8.5],q));c.box(42,.6,3,0x0e1012,[0,.3,-2.5],q);c.cyl(13,3,0x3b434a,[0,1.5,20],q);c.box(2.6,3,22,0xe9edf0,[0,2.4,20],q);
      Object.entries(sets).forEach(([n,[i,d]])=>{c.box(7,2.6,5,0xf07a13,[(i-1.5)*10.5,1.6,-2.5],{...q,name:n});c.text(d,11,7,[0,.5,3.6],{...q,name:n,color:'#ffd9a8'});});
      Object.entries(reads).forEach(([n,v])=>c.text(v,34,17,[0,1,-25],{...q,name:n,color:'#101418'}));},
    /* 프로브: 끝이 원점. rot으로 기울임 */
    probe(c,name,red,rot){const g=c.group(name,[0,0,0],{rot}),q={parent:g};c.cyl(.35,7,0xd4d9dd,[0,3.5,0],{...q,r2:1,metal:.8});c.cyl(2,5,red?K.빨:K.검,[0,9.5,0],{...q,r2:2.8});c.cyl(2.8,26,red?K.빨:K.검,[0,25,0],q);c.wire([[0,38,0],[0,46,0],[2,54,3]],1.1,red?K.빨:K.검,q);},
    /* 모터 2개와 모터 선 네 가닥(6번=모터+, 1번=모터−). 40장과 60장 8번에서 씀 */
    motors(c){const l=H.motor(c,'motL',[-56,9,-24],{ord:-1,ws:-1}),r=H.motor(c,'motR',[-56,9,40],{ord:1,ws:1});
      const J=(n,s,k,col,o)=>H.mark(c,H.lead(c,n,s,H.TB[k],col,o),k,H.TB[k][0]*.5,H.TB[k][1],12,col);
      J('mAO1',l(6),'AO1',K.주,{via:[[-40,19,-26]],sl:[.2,.4]});J('mAO2',l(1),'AO2',K.갈,{via:[[-40,19,-4]],sl:[.2,.4]});
      J('mBO2',r(1),'BO2',K.갈,{via:[[-40,19,20]],sl:[.2,.4]});J('mBO1',r(6),'BO1',K.주,{via:[[-40,19,46],[-27,20,27]],back:true,sl:[.15,.32]});},
    /* VM, GND 핀에 굵은 선을 땜한 자리 */
    blobs(c){[-28,28].forEach(z=>c.cyl(2.6,6,0xc7ced4,[-21,7,z],{name:'solder',metal:.7}));}
  };
  return H;
})();

/* 배선 1. 근거: 주말_하드웨어_안내.md 5-1~5-4 (W1~W4), README 5-1·5-3, main.cpp 핀 상수. */
GUIDE.add({id:'driver',title:'(원리) ESP32와 모터 드라이버',guide:'하드웨어 안내서 5장 (W1~W4)',
cam:[42,182,36,42,0,5],
base:['sh','tb'],
build(c){
  const H=GUIDE.hw,K=H.K,T=H.TB;
  H.tb(c);const at=H.shield(c,[32,33,25,26,27,14,13],54,1);
  // 점퍼 9가닥: 쉴드 -> TB6612. GPIO 번호는 main.cpp의 핀 상수와 같음
  const J=(pin,r,k,color,x,o)=>H.jumper(c,'j'+pin,at(r,k),T[pin],color,{m:[pin,T[pin][0]*.5],cap:[`${k==='S'?r:k} → ${pin}`,x,50],...(k==='S'?{n:String(r),nx:79.5}:{}),...o});
  J('VCC',32,'V',K.빨,-4,{via:[[56,28,-38],[20,30,-46],[-12,28,-40]]});
  J('GND',13,'G',K.검,42,{via:[[64,20,37],[38,22,42]]});
  J('STBY',32,'S',K.갈,88,{h:30});
  J('PWMA',27,'S',K.노,-4,{h:34});
  J('AIN1',26,'S',K.초,42,{h:27});
  J('AIN2',25,'S',K.파,88,{h:21});
  J('PWMB',14,'S',K.주,-4,{h:21});
  J('BIN1',13,'S',K.보,42,{h:27});
  J('BIN2',33,'S',K.회,88,{h:34});
  // 전원 쪽: 모터, XL4016, 굵은 선. c로 시작 = 이어진 모습(1번 설명용), t로 시작 = 끝을 감아 둔 모습(10번)
  H.motors(c);H.blobs(c);const xo=H.xl(c,'xl',[-76,0,-26]);
  H.thick(c,'cVM',[xo.OUTp,[-44,5,-22],[-34,8,-27],[-22.5,8,-28]],K.빨);H.thick(c,'cGND',[[-22.5,8,28],[-32,10,27],[-40,16,0],[-44,14,-22],xo.OUTm],K.검);
  H.thick(c,'tVM',[[-22.5,8,-28],[-32,7,-30],[-40,5,-36]],K.빨);H.tape(c,'tapeVM',[-45,4,-40],[0,-.6,0]);
  H.thick(c,'tGND',[[-22.5,8,28],[-32,7,30],[-42,5,30]],K.검);H.tape(c,'tapeGND',[-47,4,30]);
  // 1번 장면의 흐르는 점: 안쪽(칩 속) 길은 보이지 않는 선
  c.wire([[-21,8,-28],[-6,4,-14],[-6,4,8],[-21,11,20]],.2,0,{name:'in1'});c.wire([[-21,11,12],[-10,4,14],[-10,4,24],[-21,8,28]],.2,0,{name:'in2'});c.wire([[-52.4,9,53],[-58,9,46],[-58,9,34],[-52.4,9,27]],.2,0,{name:'in3'});
  c.flow('jPWMB',0xffd000,{name:'fSig',n:4,r:2});c.flow(['cVM','in1','mBO1','in3','mBO2','in2','cGND'],0xff2a1c,{name:'fP1',n:13,r:2.7});
  // 2번: V 점퍼
  [['3.3V',66],['V',78],['5V',90]].forEach(([s,x])=>{H.pins(c,'vsel',[[x,-56]]);c.text(s,11,6,[x,.12,-46.5],{name:'vsel'});});
  c.box(48,4,28,0x3a4650,[78,-2,-55],{name:'vsel',rough:.85});
  c.box(18,9,7,0x2166d1,[72,8.6,-56],{name:'cap'});
  // 3번: ESP32를 쉴드에 꽂기
  c.box(88,4,112,0x3a4650,[0,-2,0],{name:'s3',rough:.85});[-15,15].forEach(x=>{c.box(6,7,84,0x15181b,[x,3.5,0],{name:'s3'});});
  [['3V3',-34,-40],['GND',34,-40],['5V',-34,40]].forEach(([s,x,z])=>c.text(s,15,8,[x,.12,z],{name:'s3'}));
  const e=c.group('e3',[0,8.5,0]),q={parent:e};c.box(46,3,96,0x101316,[0,1.5,0],q);[-15,15].forEach(x=>{c.box(3,2,84,0x1c1f22,[x,-1,0],q);for(let i=0;i<19;i++)c.box(1.3,7,1.3,K.금,[x,-4,(i-9)*4.5],{...q,metal:.6});});
  c.box(20,3,26,0xb9c0c6,[0,4.5,-22],{...q,metal:.7});c.box(20,1.4,9,0x2a2e33,[0,3.7,-43],q);c.box(11,5,10,0xb9c0c6,[0,5.5,45],{...q,metal:.8});c.text('ESP32',20,8,[0,3.15,4],q);
  [['3V3',-16,-40],['GND',16,-40],['5V',-16,40]].forEach(([s,x,z])=>c.text(s,11.5,7,[x,3.15,z],{...q,color:'#ffd43b'}));
  c.text('방향이 반대예요',62,10.5,[-46,0,70],{name:'no3',color:'#c22a22'});c.text('글자가 같아요',54,10.5,[-46,0,70],{name:'ok3',color:'#17663c'});
  // 멀티미터
  H.meter(c,[20,0,0],{setR:[3,'2'],setV:[1,'20']},{rOpen:'1',r33:'3.30'});
  H.probe(c,'pr',true,[-.25,0,.6]);H.probe(c,'pk',false,[.35,0,.6]);
  [['VM','GNDm'],['VCC','GNDm'],['VM','VCC']].forEach((u,i)=>{const g=c.group('p'+i),v=u.map(n=>n.replace('m',''));c.text(v.join(' – '),42,9,[-14,.2,48],{parent:g,color:'#1c232b'});u.forEach((n,j)=>H.mark(c,g,v[j],T[n][0]*.5,T[n][1],12,j?K.검:K.빨));});
  // 5번: USB 케이블
  const u=c.group('usb',[99,8.6,44]);c.box(10,6,13,0x2b2f34,[0,0,0],{parent:u});c.box(6,3,6,0xc0c6cb,[0,0,-8],{parent:u,metal:.8});c.wire([[0,0,6],[0,0,18],[-14,-4,30],[-40,-6,34]],2,0x2b2f34,{parent:u});
},
steps:[
 {title:'모터 드라이버가 하는 일',do:['이 장은 **원리를 보는 그림**이에요. 실제로 꽂을 때는 "점퍼선 꽂기 (실물 그대로)" 장을 봐요.','그림을 봐요. **작은 노란 점**은 ESP32가 보내는 명령이에요. **큰 빨간 점**은 모터를 돌리는 전기예요.','명령이 오면 **TB6612FNG 모터 드라이버**가 안쪽 스위치를 켜서 모터로 전기를 보내요.','이제 작업해요. **로커 스위치 끔**, **ESP32 USB 뽑음**부터 확인해요.','책상 위 전원 배선을 아직 로봇으로 안 옮겼으면 먼저 옮겨요. 방법은 "아래층 부품 놓기" 장에 있어요.'],
  why:'ESP32는 3.3V로 작은 신호만 낼 수 있어요. 모터는 6V로 훨씬 큰 전기를 써요(바퀴가 막히면 1.2A). ESP32에 모터를 바로 이으면 ESP32가 망가져요.',
  cam:[-13,258,120,-13,0,16],show:['sh','tb','xl','motR','mBO1','mBO2','cVM','cGND','jPWMB','solder','fSig','fP1'],
  anim(t,c){const k=c.loop(t,7),on=k>1&&k<6;c.show('fSig',on);c.show('fP1',on);c.P('fSig').userData.set(t,.45);c.P('fP1').userData.set(t,.12);c.P('motR').userData.wheel.rotation.z=-4*(Math.floor(t/7)*5+Math.min(5,Math.max(0,k-1)));},
  labels:[{at:[38,22,18],text:'3.3V 작은 명령',tone:'act',off:[10,64]},{at:[-40,6,-25],text:'6V 큰 전기',tone:'bad',off:[16,-62]},{at:[-106,12,60],text:'명령이 올 때만 돌아요',tone:'ok',off:[40,50]}]},
 {title:'쉴드 읽기: G, V, S',do:['**ESP32 터미널 쉴드 CMODULE-47**에서 GPIO 번호를 찾아요. 번호마다 핀이 세 개씩 있어요.','USB 구멍 가까이 **JUMP**라고 적힌 곳의 **작은 노란 조각**이 V 점퍼예요. 핀 두 개를 잇는 뚜껑이에요.','우리 것은 이미 **3.3V 쪽**에 꽂혀 있어요(12/13 사진으로 확인). **건드리지 않아요.**'],
  table:[['글자','뜻','고르는 법'],['**G**','접지(GND). 0V 기준','어느 줄이든 같아요'],['**V**','부품에 주는 전원','어느 줄이든 같아요'],['**S**','신호','**번호가 맞아야** 해요']],
  warn:'V 점퍼가 **5V**면 안 돼요. 엔코더 신호가 5V로 들어와 **ESP32가 망가져요.** TB6612도 3.3V 명령을 못 읽어요.',
  why:'그림은 우리가 쓰는 줄만 크게 그린 거예요. 실제 쉴드는 줄이 더 많고 자리가 다를 수 있어요. 보드 색도 다를 수 있어요. 자리를 세지 말고 **보드에 인쇄된 글자**를 읽어요.',
  cam:[78,166,68,78,0,2],show:['sh','vsel','cap'],
  anim(t,c){const k=c.loop(t,7);c.move('cap',12*(1-c.ease(k,1,1.6)),9*(c.ease(k,.5,1)-c.ease(k,1.6,2)),0);},hi:['cap'],
  labels:[{at:[72,13,-56],text:'V 점퍼는 3.3V 쪽에',tone:'ok',off:[-60,-36]},{at:[54,6,24],text:'신호',off:[-50,0]},{at:[62,0,33],text:'전원',off:[-46,20]},{at:[70,0,33],text:'접지',off:[34,16]}]},
 {title:'ESP32 꽂기: 방향 먼저',do:['쉴드는 아래층 앞쪽, TB6612는 XL4016 옆, GY-521은 가운데에 **폼 양면테이프**로 붙여요. GY-521은 평평하게 붙여요.','ESP32 보드 모서리의 글자 **3V3, GND, 5V**와 쉴드 소켓 옆의 같은 글자를 찾아요.','**양 끝 두 곳**에서 글자가 같은 방향으로 맞춰요.','핀이 모두 구멍 위에 있는지 보고 천천히 눌러요.'],
  warn:'핀이 38개라 **180° 돌려도 그냥 들어가요.** 거꾸로 꽂으면 전원이 엉뚱한 핀에 걸려 ESP32가 망가질 수 있어요.',
  check:'**3V3 쪽**과 **5V 쪽** 두 곳 모두 글자가 같아요. 쉴드에 글자가 없으면 꽂지 말고 사진을 보내 주세요(쉴드 인쇄는 미확인).',
  cam:[0,200,94,0,4,16],show:['s3','e3','no3','ok3'],
  anim(t,c){const k=c.loop(t,8),r=c.ease(k,.9,1.8);c.P('e3').rotation.y=Math.PI*(1-r);c.move('e3',0,24*(1-c.ease(k,2.7,3.8)),0);c.show('no3',k<1.2);c.show('ok3',k>1.7);},
  labels:[{at:[-34,0,-40],text:'3V3끼리',tone:'ok',off:[-30,-40]},{at:[-34,0,40],text:'5V끼리',tone:'ok',off:[-56,14]}],
  quiz:{q:'ESP32가 쉴드에 부드럽게 쑥 들어갔어요. 그럼 방향이 맞은 걸까요?',a:'아니에요. 반대로도 똑같이 들어가요. 들어가는 느낌이 아니라 **양 끝의 글자**로 확인해요.'}},
 {title:'전원 없이 합선 검사',do:['스위치 끔, USB 뽑음을 다시 봐요.','멀티미터 SMG M300을 **슬라이드 Ω, 다이얼 2**로 놓아요.','표의 두 핀에 프로브를 하나씩 대요. 한 프로브가 두 핀에 동시에 닿지 않게 해요.'],
  table:[['보드','재는 두 핀'],['TB6612','VM – GND'],['TB6612','VCC – GND'],['TB6612','**VM – VCC** (굵은 선을 땜한 뒤)'],['GY-521','VCC – GND'],['쉴드','V – G']],
  check:'다섯 곳 모두 **"1"(범위 넘음)**이나 큰 값이에요. 값이 천천히 커지는 것은 보드의 콘덴서(전기를 잠깐 담는 부품)가 차는 거라 괜찮아요. **0 근처로 계속 있으면 멈추고** 납이 이어진 곳을 찾아요.',
  why:'납이 이어진 채로 전원을 넣으면 큰 전기가 한꺼번에 흘러 부품이 타요. VM과 VCC가 이어지면 모터용 6V가 ESP32로 들어가요.',
  cam:[16,170,62,16,0,2],show:['tb','tVM','tGND','tapeVM','tapeGND','solder','meter','setR','rOpen','pr','pk','p0','p1','p2'],
  anim(t,c){const p=[[-28,-12],[-20,-12],[-28,-20]],n=c.loop(Math.floor(t/2.6),3);c.P('meter').position.set(62,0,0);['p0','p1','p2'].forEach((q,i)=>c.show(q,i===n));const k=c.loop(t,2.6),u=14*(1-c.ease(k,.1,.6)+c.ease(k,2.3,2.6));c.P('pr').position.set(-21,9.6+u,p[n][0]);c.P('pk').position.set(-21,9.6+u,p[n][1]);c.show('rOpen',k>.6&&k<2.3);},
  labels:[{at:[62,1,-25],text:'"1"이면 안 이어짐',tone:'ok',off:[-14,-62]}]},
 {title:'ESP32만 켜서 3.3V 재기',do:['다른 선은 아직 꽂지 않아요. **ESP32만** 데스크탑 USB에 꽂아요.','멀티미터를 **슬라이드 V⎓(직류 전압), 다이얼 20**으로 바꿔요.','빨강은 **V 핀**, 검정은 **G 핀**에 대요. 두 끝이 서로 닿지 않게 해요.','다 재면 **USB를 뽑아요.**'],
  check:'**3.2~3.4V**가 나와요. 원하면 USB가 꽂힌 김에 펌웨어를 먼저 올려 둬도 돼요(안내서 7-3).',
  warn:'**5V 근처**면 바로 USB를 뽑고 V 점퍼를 3.3V 쪽으로 옮긴 뒤 다시 재요. 슬라이드가 **A(전류)**에 있으면 재는 순간 합선이 돼요. 대기 전에 꼭 봐요.',
  why:'앞으로 꽂는 부품이 모두 이 V 핀에서 전기를 받아요. 여기가 틀리면 전부 망가질 수 있어서, 아무것도 안 꽂았을 때 먼저 재요.',
  cam:[54,182,70,54,0,14],show:['sh','usb','meter','setV','r33','pr','pk'],
  anim(t,c){c.P('meter').position.set(16,0,4);const a=c.ease(t,.1,.8),b=c.ease(t,.9,1.5);c.move('usb',0,0,24*(1-a));c.P('pr').position.set(62,9.6+20*(1-b),-16);c.P('pk').position.set(70,9.6+20*(1-b),0);c.show('r33',b>=1);},
  labels:[{at:[99,10,50],text:'① ESP32만 USB에',tone:'act',off:[-96,6]},{at:[62,10,-16],text:'② 빨강은 V, 검정은 G',tone:'act',off:[40,-84]},{at:[16,1,-21],text:'3.2~3.4면 정상',tone:'ok',off:[-4,-52]}]},
 {title:'점퍼 1~3: VCC, GND, STBY',do:['**USB 뽑음, 스위치 끔**을 다시 확인해요.','F-F 점퍼의 검은 머리를 핀 끝까지 밀어 넣어요.','한 가닥 꽂을 때마다 **양쪽 이름**을 소리 내어 읽어요.'],
  table:[['핀 이름','쉴드','색','하는 일'],['**VCC**','V (3.3V)','빨강','명령을 읽는 부분의 전원'],['**GND**','G','검정','0V 기준 맞추기'],['**STBY**','**32** S','갈색','이게 켜져야 모터가 돌아요']],
  warn:'VCC 점퍼를 바로 옆 **VM**에 꽂지 않아요. 나중에 VM으로 6V가 들어오면 그 6V가 ESP32로 가요.',
  why:'GND가 빠지면 두 보드가 0V를 서로 다르게 알아서 명령을 잘못 읽어요. STBY는 평소에 꺼져 있다가, 움직이라는 명령이 올 때만 펌웨어(ESP32에 넣는 프로그램)가 켜요.',
  check:'세 가닥이 살짝 당겨도 안 빠져요. 핀 자리는 그림이 아니라 **보드에 인쇄된 이름**으로 맞췄어요.',
  show:['sh','tb','jVCC','jGND','jSTBY','LjVCC','LjGND','LjSTBY'],
  anim(t,c){GUIDE.hw.plug(c,['jVCC','jGND','jSTBY'],t);},
  labels:[{at:[-21,9,-28],text:'VM에는 안 꽂아요',tone:'bad',off:[46,-30]}],
  quiz:{q:'V와 G는 32번 줄이 아니라 다른 줄에 꽂아도 되나요?',a:'돼요. V는 모든 줄이 같은 3.3V이고, G도 모두 같은 접지예요. **S(신호)만 번호가 맞아야** 해요.'}},
 {title:'점퍼 4~6: 왼쪽 모터 명령',do:['왼쪽은 **로봇 뒤에서 앞(범퍼 쪽)을 볼 때** 왼쪽이에요.','쉴드의 **S 핀**에서 번호를 찾아 하나씩 꽂아요.'],
  table:[['핀 이름','쉴드','색','하는 일'],['**PWMA**','**27** S','노랑','왼쪽 모터의 세기'],['**AIN1**','**26** S','초록','왼쪽 모터의 방향'],['**AIN2**','**25** S','파랑','왼쪽 모터의 방향']],
  why:'A가 붙은 이름은 모두 왼쪽 모터예요. PWM은 아주 빠르게 켰다 껐다 해서 세기를 조절하는 신호예요. AIN1과 AIN2 중 어느 쪽을 켜느냐로 도는 방향이 정해져요.',
  check:'27–PWMA, 26–AIN1, 25–AIN2. 세 줄 모두 **이름끼리** 다시 읽었어요.',
  show:['sh','tb','jVCC','jGND','jSTBY','jPWMA','jAIN1','jAIN2','LjPWMA','LjAIN1','LjAIN2'],dim:['jVCC','jGND','jSTBY'],
  anim(t,c){GUIDE.hw.plug(c,['jPWMA','jAIN1','jAIN2'],t);}},
 {title:'점퍼 7~9: 오른쪽 모터 명령',do:['B가 붙은 이름 세 개를 꽂아요. 모두 오른쪽 모터예요.','다 꽂으면 **9가닥**을 처음부터 다시 읽어 봐요.'],
  table:[['핀 이름','쉴드','색','하는 일'],['**PWMB**','**14** S','주황','오른쪽 모터의 세기'],['**BIN1**','**13** S','보라','오른쪽 모터의 방향'],['**BIN2**','**33** S','회색','오른쪽 모터의 방향']],
  why:'번호가 순서대로가 아니에요. **BIN2는 33번**이에요. 14, 13 다음이라고 12번에 꽂으면 안 돼요. 12번은 ESP32가 켜질 때 쓰는 핀이라 켜지지 않을 수 있어요.',
  check:'9가닥: VCC, GND, 32, 27, 26, 25, 14, 13, 33. **VM 핀에는 점퍼가 없어요.** 점퍼 색이 그림과 다르면 종이에 적어 둬요.',
  show:['sh','tb','jVCC','jGND','jSTBY','jPWMA','jAIN1','jAIN2','jPWMB','jBIN1','jBIN2','LjPWMB','LjBIN1','LjBIN2'],dim:['jVCC','jGND','jSTBY','jPWMA','jAIN1','jAIN2'],
  anim(t,c){GUIDE.hw.plug(c,['jPWMB','jBIN1','jBIN2'],t);},
  quiz:{q:'왼쪽 모터가 안 돌 때, 먼저 볼 신호선 네 가닥은 무엇일까요?',a:'**STBY(32)**, PWMA(27), AIN1(26), AIN2(25)예요. STBY가 빠지면 양쪽 모터가 다 안 돌아요.'}},
 {title:'모터 선 네 가닥의 자리',do:['**지금은 자리와 이름표만 확인해요.** 꽂는 방법은 "점퍼선 꽂기" 장에 있어요.','모터 케이블에서 이름표 **왼1(모터−), 왼6(모터+)**과 **오1(모터−), 오6(모터+)**을 찾아요.','보드에서 AO1, AO2, BO1, BO2를 찾아요. 제품에 따라 A01, A1처럼 적혀 있을 수 있어요.'],
  table:[['TB6612','모터 선','그림 색'],['**AO1**','왼6 모터+','주황'],['**AO2**','왼1 모터−','갈색'],['**BO1**','오6 모터+','주황'],['**BO2**','오1 모터−','갈색']],
  why:'1번과 6번이 서로 바뀌면 바퀴가 반대로 돌 뿐이에요. 나중에 프로그램에서 뒤집어요. 하지만 **왼쪽과 오른쪽이 바뀌면** 프로그램으로 못 고쳐서 선을 다시 꽂아야 해요.',
  warn:'모터 선을 VCC나 명령 쪽 핀에 꽂지 않아요. 모터 전기가 ESP32로 들어가요. 레버 커넥터 L0~L4에는 모터 선·엔코더 선을 꽂지 않아요. 배터리 전압이 와요.',
  cam:[-46,200,50,-46,0,12],show:['tb','motL','motR','mAO1','mAO2','mBO1','mBO2'],
  labels:[{at:[-99,18,-24],text:'왼쪽 모터',off:[0,0]},{at:[-99,18,40],text:'오른쪽 모터',off:[0,0]},{at:[-40,19,-26],text:'왼6·왼1 → AO1·AO2',tone:'act',off:[20,-56]},{at:[-34,19,37],text:'오6·오1 → BO1·BO2',tone:'act',off:[30,58]}]},
 {title:'굵은 선 두 가닥: 끝을 감아 두기',do:['TB6612의 **VM**과 전원 쪽 **GND**에 땜한 굵은 선(187 리드와이어)을 찾아요. VM은 빨강, GND는 검정이에요.','두 선의 벗겨진 끝을 **따로따로 절연테이프**로 감아요.','XL4016에는 **아직 잇지 않아요.**'],
  table:[['굵은 선','갈 곳','언제'],['GND (검정)','XL4016 **OUT−**','"점퍼선 꽂기" 장 11번'],['**VM** (빨강)','XL4016 **OUT+**','첫 모터 시험 바로 전']],
  why:'VM이 끊겨 있으면 명령이 잘못 나가도 모터가 돌 수 없어요. XL4016이 5.8~6.2V인지 재고, 새 펌웨어를 확인하고, 바퀴를 공중에 띄운 다음에 이어요.',
  warn:'벗겨진 끝을 그냥 두면 스위치를 켰을 때 XL4016 나사나 다른 핀에 닿을 수 있어요. 그러면 확인하기 전에 전기가 들어가요.',
  check:'굵은 선 끝 두 개가 테이프에 싸여 있어요. XL4016 OUT 나사에는 아무것도 안 꽂혀 있어요.',
  cam:[-40,176,60,-40,0,4],show:['tb','xl','tVM','tGND','tapeVM','tapeGND','solder'],hi:['tapeVM','tapeGND'],
  labels:[{at:[-45,4,-40],text:'VM: 아직 안 이음',tone:'bad',off:[30,-46]},{at:[-47,4,30],text:'GND: 끝을 감아 둠',tone:'act',off:[-20,44]},{at:[-55.5,9,-27],text:'OUT은 비워 둠',tone:'ok',off:[-64,110]}]}
]});
