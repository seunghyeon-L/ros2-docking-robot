/* 첫 모터 시험(실물 자리). 로봇·점퍼선은 39_layout.js와 39c_jumpers.js, 멀티미터는 39b. 근거: 하드웨어 안내서 5-4(W7~W8), 7-2~7-6, 런북 5장, CHANGES_1212.md.
   Pi 명령은 Claude가 컴퓨터에서 보내고, 사람은 손과 눈만 쓴다. 원리는 90_motortest.js.
   바퀴를 띄운 모습: 로봇은 그대로 두고 책상 면을 y = BY로 낮춤. 앞으로 도는 방향 = 바퀴의 rotation.z가 −. */
{
const PI=Math.PI,H=47,BY=-40,jmp=GUIDE.chapters.find(c=>c.id==='jumpers');
const JW=['tVCC','tGND','tSTBY','tPWMA','tAIN1','tAIN2','tPWMB','tBIN1','tBIN2','gVCC','gGND','gSDA','gSCL','cA','cB','cG','l2','l5','r2','r5','l3','l4','r3','r4','m6l','m1l','m6r','m1r'];
const PW=['f1','f2','jp','s1','s2','xp','dp','jm','dm','lk','xm','bm'];
const BOT=['low','bk','plate','und','wh','tabs','mtie','esp','xl','tb','gy','dfr','usb','lev','sw','rock','jack','fuse','bat','tie1','tie2',...PW,...JW,'gndT'],MT=['meter','slide','dial','prR','prB','prRw','prBw','mV'];
const OP=[-11,H+15.2,-6.3],OM=[-11,H+15.2,-11.7],JP=[-106.5,H+29.6,20],JM=[-106.5,H+29.6,14];       // 재는 점: XL4016 OUT +와 −, 충전 구멍 ⊕와 ⊖
const sw=(c,on)=>{c.P('rock').rotation.y=on?.2:-.2;};
const dim=(c,k=.3)=>[...JW,...PW].forEach(n=>c.fade(n,k));
/* 침 두 개를 a, b에 댐(m: 0 떨어짐 ~ 1 닿음) */
const probes=(c,a,b,m,ra=[.55,0,-.4],rb=[-.3,0,.35])=>{c.move('slide',-12.8,0,0);c.P('dial').rotation.y=-PI/2;const V=c.T.Vector3;
  [['prR',a,ra,-8],['prB',b,rb,8]].forEach(([n,q,r,d])=>{const g=c.P(n);g.position.set(q[0],q[1]+30*(1-m),q[2]);g.rotation.set(...r);g.updateMatrix();const w=c.P(n+'w'),p=new V(0,54,0).applyMatrix4(g.matrix);w.geometry.dispose();
    const M=c.P('meter'),ry=M.rotation.y,o={x:M.position.x+34*Math.sin(ry),z:M.position.z+34*Math.cos(ry)};w.geometry=new c.T.TubeGeometry(new c.T.CatmullRomCurve3([new V(0,44,0).applyMatrix4(g.matrix),p,new V((p.x+o.x)/2+d,100,(p.z+o.z)/2),new V(o.x+d,30,o.z),new V(o.x+d,BY+12,o.z)],false,'catmullrom',.5),50,.8,8);});};
/* 멀티미터를 카메라 쪽을 보게 놓음 */
const meter=(c,x,z,ry)=>{const m=c.P('meter');m.position.set(x,BY,z);m.rotation.y=ry;};
const spin=(c,i,a)=>{c.parts.wh[i].rotation.z=-a*2*PI;};
GUIDE.add({id:'motorreal',title:'첫 모터 시험 (실물 그대로)',guide:'하드웨어 안내서 7장, 런북 5장',
cam:[-84,262,190,-30,40,14],
base:BOT,
build(c){
  jmp.build(c);const T=c.T;
  c.box(900,4,900,0xd9c3a0,[0,BY-2,0],{name:'low',rough:1});
  /* 앞뒤를 책으로 받침(배터리는 안 눌리게) */
  const bk=c.group('bk');
  [[78,BY,28,0x3c6e8f],[78,BY+28,28,0x8a3b4a],[78,BY+56,25,0x4d7a58]].forEach(([x,y,h,k])=>c.box(24,h,78,k,[x,y+h/2,0],{parent:bk,rough:.9}));
  [[-118,BY,24,0x3c6e8f],[-118,BY+24,21,0x8a6a2f]].forEach(([x,y,h,k])=>c.box(46,h,84,k,[x,y+h/2,0],{parent:bk,rough:.9}));
  /* 바퀴에 붙인 표시 테이프 */
  c.parts.wh.forEach((w,i)=>c.box(9,15,1,0xffffff,[0,24.5,(i?1:-1)*14.4],{parent:w,rough:.9}));
  /* 멀티미터는 로봇 오른쪽 책상 위로 */
  const me=c.P('meter');me.scale.setScalar(1.8);
  for(const [n,s] of [['v6','5.97'],['vb','12.5']])c.text(s,20,8.8,[1,7.4,-14],{parent:me,name:n,color:'#14181b'});
  /* 배터리 빨강: 감아 둔 모습 */
  c.wire([[-76.5,62,-42],[-82,78,-48],[-88,84,-58]],1.6,0xd5261f,{name:'bpT'});c.cyl(2.5,10,0xe8c52e,[-89.5,85,-61],{name:'bpT',rot:[PI/2.2,0,0],rough:.6});
  /* 굵은 빨강을 OUT +에 이은 모습 */
  c.wire([[-59.6,60,20],[-59,69,19],[-50,74,15],[-30,73,14.5],[-10,70,12],[0,66,2],[0,59,-5.4],[-6,57,-6.3]],1.1,0xd2413a,{name:'vmOn',seg:80});c.cyl(1.7,8,0x23272b,[-59.6,57,20],{name:'vmOn'});
  const dr=c.group('drv',OP);c.cyl(1.1,24,0xc9d0d6,[0,12,0],{parent:dr,metal:.8});c.cyl(4.6,30,0xf0a020,[0,39,0],{parent:dr,seg:6});c.box(9.6,5,2,0x1b1f23,[0,48,0],{parent:dr});
  /* USB 구멍 표시 */
  const ring=(n,x,y,z,k,r)=>{const m=new T.Mesh(new T.TorusGeometry(r,.9,8,34),c.mat(k));m.position.set(x,y,z);c.group(n).add(m);};
  ring('okU',27,H+16.5,17,0x17864a,8);ring('noU',13,H+6.4,40,0xd5261f,6.4);ring('noU',30,H+6.2,40,0xd5261f,6);for(const [x,y] of [[13,H+6.4],[30,H+6.2]])for(const s of [1,-1])c.box(15,1.5,1.5,0xd5261f,[x,y,41],{name:'noU',rot:[0,0,s*PI/4]});
  /* EN 버튼을 누르는 손가락 */
  const fg=c.group('finger',[19,H+18,7],{rot:[.2,0,.5]});c.cyl(4.6,34,0xe3b48f,[0,21,0],{parent:fg,r2:6});c.sphere(4.6,0xe3b48f,[0,4.6,0],{parent:fg});
  /* 휴대폰(가로로 세움) */
  const ph=c.group('ph',[-62,BY,150],{rot:[-.16,0,0]});c.box(92,46,5,0x1b1f23,[0,25,0],{parent:ph,rough:.4});c.box(86,41,.4,0x8fb3c6,[0,25,2.8],{parent:ph});c.box(30,7,20,0x5b6672,[0,3,0],{parent:ph});c.cyl(3,.8,0x2f3b44,[36,38,-2.8],{parent:ph,axis:'z'});
  /* 글자가 바뀌는 판 */
  const scr=(name,w,h,pos,rot)=>{const cv=document.createElement('canvas');cv.width=640;cv.height=Math.round(640*h/w);const tx=new T.CanvasTexture(cv);tx.encoding=T.sRGBEncoding;tx.anisotropy=4;const g=c.group(name,pos,{rot}),m=new T.Mesh(new T.PlaneGeometry(w,h),new T.MeshBasicMaterial({map:tx,toneMapped:false}));m.position.z=1.2;g.add(m);c.box(w+5,h+5,2,0x39434b,[0,0,0],{parent:g});let last='';
    g.userData.set=rows=>{const s=JSON.stringify(rows);if(s===last)return;last=s;const q=cv.getContext('2d'),R=cv.height/rows.length;q.fillStyle='#10161a';q.fillRect(0,0,cv.width,cv.height);q.textBaseline='middle';q.textAlign='center';rows.forEach(([t,k],i)=>{let f=R*.62;const F=()=>{q.font=`700 ${f}px "Malgun Gothic","Apple SD Gothic Neo",sans-serif`;};F();const tw=q.measureText(t).width;if(tw>600){f*=600/tw;F();}q.fillStyle=k||'#e8eef2';q.fillText(t,320,R*(i+.53));});tx.needsUpdate=true;};g.userData.set([['','']]);return g;};
  scr('sL',150,50,[-10,158,-30],[-.25,PI,0]);scr('sR',150,50,[-10,158,30],[-.25,0,0]);
  /* 앞으로 도는 방향(윗부분이 범퍼 쪽) */
  c.arrow([-30,78,-80],[32,78,-80],0xd5261f,{name:'fL',r:2.2});c.arrow([-30,78,80],[32,78,80],0xd5261f,{name:'fR',r:2.2});
},
steps:[
 {title:'USB는 검은 ESP32 보드의 구멍에',do:['짧은 USB 선은 **검은 ESP32 보드** 끝의 작은 구멍에 꽂아요. 다른 쪽은 Pi예요.','보라색 **쉴드의 USB 구멍 두 개에는 꽂지 않아요.**','굵은 빨강 선과 배터리 빨강은 아직 **감은 채**로 둬요.'],
  why:'쉴드의 구멍은 **전기만** 들어가고 말은 못 해요. 거기에 꽂으면 불은 켜져도 Pi에는 아무것도 안 보여요.',
  check:'Claude가 "ESP32가 보여요"라고 하면 맞게 꽂힌 거예요. 이미 확인했으면 다음으로 넘어가요.',
  cam:[96,150,190,22,52,18],show:['low','bk','plate','und','esp','gy','wh','tabs','mtie','usbE','okU','noU',...JW],
  anim(t,c){const k=c.loop(t,6),u=c.ease(k,.5,1.6);c.move('usbE',0,0,30*(1-u));JW.forEach(n=>c.fade(n,.18));},
  labels:[{at:[27,H+18,20],text:'여기: ESP32 보드',tone:'ok',off:[70,-46]},{at:[14,H+6,40],text:'쉴드 구멍: 안 돼요',tone:'bad',off:[-74,34]}]},
 {title:'손으로 앞으로 10바퀴',do:['책으로 **앞 끝과 뒤 끝을 받쳐** 두 바퀴를 띄워요. 판 밑 배터리는 안 눌리게 해요.','바퀴마다 종이테이프로 표시를 하나 붙여요.','Claude에게 **"왼쪽 돌릴게"**라고 말하고, **앞으로 정확히 10바퀴** 천천히 돌려요. 바퀴 **윗부분이 범퍼 쪽**으로 가는 방향이에요.','**"다 돌렸어"**라고 말해요. 오른쪽도 똑같이 해요.'],
  why:'모터 속 센서가 바퀴가 얼마나 돌았는지 세요. 한 바퀴에 몇 번 세는지, 앞으로 돌 때 숫자가 **늘어나는지 줄어드는지**를 한 번에 알 수 있어요. 배터리가 빠져 있어서 모터가 튈 걱정도 없어요.',
  check:'Claude가 두 바퀴의 숫자를 모두 읽었어요. 숫자가 줄어들어도 고장이 아니에요. 프로그램에서 고쳐요.',
  quiz:{q:'돌려도 숫자가 전혀 안 변한대요. 무엇부터 볼까요?',a:'그 바퀴 케이블의 노랑, 초록, 빨강, 검정이 쉴드에 끝까지 꽂혔는지 봐요. 왼쪽은 16·17번, 오른쪽은 18·19번 줄이에요.'},
  cam:[-120,190,-330,-16,48,-10],show:[...BOT,'vmT','bpT','usbE','fL','sL'],
  anim(t,c){sw(c,0);dim(c);const k=c.loop(t,14),a=10*Math.min(1,Math.max(0,(k-.8)/10.5));spin(c,0,a);c.P('sL').userData.set(a<10?[['돌린 바퀴'],[Math.floor(a+1e-6)+' / 10','#7be0a0']]:[['10바퀴 끝'],['"다 돌렸어"','#7be0a0']]);},
  labels:[{at:[32,78,-80],text:'윗부분이 범퍼 쪽으로',tone:'act',off:[-30,-40]},{at:[78,0,-40],text:'책: 앞 끝',off:[-20,56]},{at:[-118,-20,-42],text:'책: 뒤 끝',off:[-74,-4]}]},
 {title:'스위치 O, 배터리 빨강을 L0에',do:['스위치가 **O(끔)**인지 봐요. 충전기도 빠져 있어야 해요.','굵은 빨강(모터 드라이버) 끝이 **감겨 있는지** 봐요.','배터리 **빨강**의 테이프를 벗겨 **L0의 빈 구멍**에 꽂고 레버를 내려요. 살짝 당겨 봐요.','멀티미터 **V⎓, 20**으로 충전 구멍의 **⊕ 나사(빨간 침)**와 **⊖ 나사(검은 침)**를 재요.'],
  table:[['값','뜻'],['**10.8~12.6V**','정상 (낮에 12.53V)'],['9V 아래','먼저 충전해요'],['0V나 앞에 **−**','빨강을 바로 빼고 알려 주세요']],
  why:'스위치가 꺼져 있으면 L0와 L1까지만 전기가 와요. 그래서 꽂는 동안 모터 쪽은 안전해요.',
  warn:'꽂을 때 작은 불꽃이 튀는 건 있을 수 있어요. **연기가 보이거나 선이 뜨거우면** 바로 빨강을 빼요.',
  check:'10.8~12.6V가 나왔어요.',
  cam:[-196,252,-112,-96,34,10],show:[...BOT,'vmT','bp','bpT',...MT,'vb'],
  anim(t,c){sw(c,0);dim(c,.25);meter(c,-192,38,-2.35);const k=c.loop(t,9),x=c.ease(k,8.3,8.9),b=c.ease(k,.8,1.9)*(1-x),m=c.ease(k,3.4,4.4)-c.ease(k,7,7.8);c.show('bp',b>.02);c.show('bpT',b<=.02);c.move('bp',0,28*(1-b),0);c.show('vb',m>.98);probes(c,JP,JM,m,[.6,0,-.35],[-.1,0,.45]);},
  labels:[{at:[-104,H+24,-52],text:'빨강 → L0',tone:'act',off:[-66,-44]},{at:[-106,H+30,17],text:'⊕ ⊖ 나사',off:[-60,-50]},{at:[-137,H+24,34],text:'스위치 O',tone:'bad',off:[-10,-60]}]},
 {title:'켜서 6V를 재고, 바로 끄기',do:['굵은 빨강 끝이 **감겨 있는지** 한 번 더 봐요.','스위치를 **I(켬)**로 눌러요.','XL4016의 **쉴드 쪽 나사 두 개(OUT)**를 재요. `+` 글자 쪽에 빨간 침, 굵은 검정이 물린 쪽에 검은 침이에요.','읽었으면 바로 **O(끔)**로 눌러요.'],
  table:[['XL4016 OUT','뜻'],['**5.8~6.2V**','정상 (낮에 5.97V)'],['벗어남','**굵은 빨강을 잇지 말고** 알려 주세요'],['0V','스위치, L2, L4를 다시 봐요']],
  why:'모터는 6V용이에요. 파란 나사(Radj)가 조금이라도 돌아갔으면 전압이 달라져요. 모터 드라이버를 잇기 바로 전에 다시 재야 안전해요.',
  warn:'쉴드 반대쪽 나사(IN)에는 배터리 전압(약 12V)이 있어요. 침 하나가 **두 나사에 걸치지 않게** 해요.',
  check:'**5.8~6.2V**가 나왔고, 스위치는 다시 **O**예요.',
  cam:[64,286,200,-44,24,22],show:[...BOT,'vmT','bp',...MT,'v6'],
  anim(t,c){dim(c,.2);meter(c,-66,134,.5);const k=c.loop(t,8),m=c.ease(k,1.9,2.9)-c.ease(k,5.4,6.2);sw(c,k>1&&k<6.6);c.show('v6',m>.98);probes(c,OP,OM,m,[.6,0,-.3],[-.5,0,-.2]);},
  labels:[{at:OP,text:'+ 쪽: 빨간 침',tone:'act',off:[84,-34]},{at:[-137,H+24,34],text:'스위치 I, 재고 O',tone:'act',off:[30,-60]}]},
 {title:'굵은 빨강을 + 나사에 조이기',do:['스위치가 **O**예요. OUT을 다시 재서 **0 근처로 떨어졌는지** 봐요.','굵은 빨강의 테이프를 벗기고 구리 가닥을 꼬아요.','XL4016 OUT의 **`+` 글자 쪽 나사**에 넣고 조여요. 살짝 당겨 봐요.','멀티미터 **Ω, 2**로 OUT 나사 두 개 사이를 재요. **0 근처에 머물지 않으면** 정상이에요.'],
  table:[['선','나사'],['굵은 **빨강**','**`+`** 글자 쪽 (로봇 가운데 쪽)'],['굵은 **검정**','다른 쪽. 이미 이었어요']],
  why:'이 선으로 모터가 쓸 6V가 들어가요. 그래서 다른 확인을 다 끝낸 뒤 **맨 마지막**에 이어요.',
  warn:'빨강과 검정이 바뀌면 모터 드라이버가 망가져요. 삐져나온 **구리 한 가닥**도 옆 나사에 닿지 않게 해요.',
  check:'빨강은 `+`, 검정은 다른 쪽. 둘 다 당겨도 안 빠지고, Ω 값이 0 근처에 머물지 않아요. 스위치는 아직 **O**예요.',
  cam:[54,190,92,-20,50,2],show:[...BOT,'vmT','vmOn','bp','drv'],
  anim(t,c){sw(c,0);dim(c,.12);const k=c.loop(t,7),a=c.ease(k,.8,2),on=a>.5;c.show('vmT',!on);c.show('vmOn',on);c.move('vmOn',8*(1-a),10*(1-a),0);const d=c.ease(k,2.2,3)-c.ease(k,5.8,6.5);c.move('drv',0,46*(1-d),0);c.P('drv').rotation.y=-6*Math.min(1,Math.max(0,(k-3)/2.6));},
  labels:[{at:OP,text:'+ 나사: 굵은 빨강',tone:'act',off:[80,52]},{at:OM,text:'굵은 검정',off:[-76,-40]}]},
 {title:'영상 켜고, 스위치 켜기',do:['휴대폰을 **가로로** 세워 바퀴가 보이게 하고 녹화를 눌러요.','Pi는 지금처럼 **충전기로** 켜 두고, 라이다는 꽂지 않아요. 손은 **스위치 옆**에 둬요.','**"켠다"**라고 말하고 스위치를 **I**로 눌러요. **바퀴가 가만히 있어야 정상**이에요.','ESP32 보드의 **EN 버튼**을 한 번 눌러요. 이때도 바퀴가 꿈틀하지 않아야 해요.'],
  why:'명령이 없으면 모터 앞의 잠금 문(STBY)이 닫혀 있어요. ESP32가 다시 켜지는 순간에도 닫혀 있는지는 **아직 확인 전**이라 눈으로 봐요. Pi를 충전기로 따로 켰으니 이 스위치가 **모터 비상 정지**예요.',
  warn:'바퀴가 혼자 돌거나 꿈틀하면, 또는 **연기가 보이면** 바로 스위치를 **O**로 눌러요. 그다음 알려 주세요.',
  check:'켜도, EN을 눌러도 바퀴가 가만히 있어요. Claude가 "오류 없음"을 확인했어요.',
  cam:[70,236,380,-26,16,40],show:[...BOT,'vmOn','bp','usbE','ph','finger'],
  anim(t,c){dim(c,.3);const k=c.loop(t,8),d=c.ease(k,3.6,4.1)-c.ease(k,4.6,5.1);sw(c,k>1.4&&k<7.6);c.show('finger',k>2.8&&k<6);c.move('finger',-8*(1-d),22*(1-d),0);},
  labels:[{at:[-137,H+24,34],text:'스위치: 손은 여기',tone:'bad',off:[20,-64]},{at:[19,H+16,7],text:'EN 버튼',tone:'act',off:[64,-50]},{at:[-100,0,150],text:'휴대폰은 가로로',off:[-50,40]},{at:[4,32,78],text:'가만히 있어야 정상',tone:'ok',off:[96,30]}]},
 {title:'왼쪽 바퀴만 약하게',do:['**"왼쪽 돌려"**라고 말하면 Claude가 15% 힘으로 잠깐 돌려요.','**어느 바퀴**가, **앞으로인지 뒤로인지** 봐요. 윗부분이 범퍼 쪽으로 가면 앞으로예요.','본 대로 말해요. 예: "왼쪽이 뒤로 돌아".'],
  table:[['보인 것','이렇게 말해요'],['왼쪽이 돎','"왼쪽, 앞으로" 또는 "왼쪽, 뒤로"'],['오른쪽이 돎','"오른쪽이 돌아". 모터 선이 좌우로 바뀐 거예요'],['윙 소리만 남','"안 돌아". Claude가 20, 25, 30%로 올려요'],['혼자 계속 돎','**스위치 O**부터']],
  why:'한쪽씩, 정해진 약한 힘만 주면 방향이 틀려도 폭주하지 않아요. 뒤로 돌아도 고장이 아니에요. 모터가 서로 마주 보게 달려 있어서 한쪽이 반대일 수 있어요.',
  check:'왼쪽 바퀴가 돌았고, 명령이 끝나면 **저절로 멈췄어요.**',
  cam:[-120,190,-330,-16,48,-10],show:[...BOT,'vmOn','bp','usbE','fL','sL'],
  anim(t,c){sw(c,1);dim(c);const k=c.loop(t,8),r=Math.min(Math.max(k-1.2,0),3.6),on=k>1.2&&k<4.9;spin(c,0,r*.5+(k>4.8?.04*(1-Math.exp(-(k-4.8)/.15)):0));c.show('fL',on);c.P('sL').userData.set(on?[['Claude: 왼쪽 15%'],['도는 중','#7be0a0']]:[['Claude: 명령 없음'],['멈춤','#9fb3bf']]);},
  labels:[{at:[0,32,-78],text:'왼쪽만 돌아요',tone:'act',off:[90,40]},{at:[-137,H+24,34],text:'손은 스위치 옆',tone:'bad',off:[30,-50]}]},
 {title:'오른쪽 바퀴만 약하게',do:['**"오른쪽 돌려"**라고 말해요.','이번에는 **오른쪽만** 돌아야 해요. 앞으로인지 뒤로인지 말해 주세요.','두 바퀴 모두 돌았으면 이 영상은 잘 보관해요. **첫 바퀴 회전** 장면이에요.'],
  table:[['보인 것','이렇게 말해요'],['오른쪽이 돎','"오른쪽, 앞으로" 또는 "오른쪽, 뒤로"'],['왼쪽이 돎','"왼쪽이 돌아"'],['윙 소리만 남','"안 돌아"']],
  why:'왼쪽과 오른쪽을 따로 봐야 선이 서로 바뀐 것을 찾을 수 있어요.',
  check:'오른쪽 바퀴가 돌았고, 명령이 끝나면 저절로 멈췄어요.',
  cam:[-120,190,330,-16,48,10],show:[...BOT,'vmOn','bp','usbE','fR','sR'],
  anim(t,c){sw(c,1);dim(c);const k=c.loop(t,8),r=Math.min(Math.max(k-1.2,0),3.6),on=k>1.2&&k<4.9;spin(c,1,r*.5+(k>4.8?.04*(1-Math.exp(-(k-4.8)/.15)):0));c.show('fR',on);c.P('sR').userData.set(on?[['Claude: 오른쪽 15%'],['도는 중','#7be0a0']]:[['Claude: 명령 없음'],['멈춤','#9fb3bf']]);},
  labels:[{at:[0,32,78],text:'오른쪽만 돌아요',tone:'act',off:[96,40]},{at:[-137,H+24,34],text:'손은 스위치 옆',tone:'bad',off:[-10,56]}]},
 {title:'스위치 끄고, 프로그램 고치기',do:['스위치를 **O**로 눌러요. 녹화도 멈춰요.','Claude가 방금 본 방향과 10바퀴 숫자로 **프로그램을 고쳐요.** 선은 다시 안 꽂아요.','새 프로그램을 넣은 뒤 **왼쪽, 오른쪽을 한 번 더** 돌려 봐요.'],
  table:[['확인','통과'],['방향','두 바퀴 모두 **앞으로**'],['센 숫자','두 바퀴 모두 **늘어남**'],['그다음','바퀴를 **든 채** 속도 시험 → 2층 조립 → 바닥']],
  why:'방향이나 센 숫자가 틀린 채 달리기 명령을 보내면, 로봇이 "느리네" 하고 점점 더 세게 밀어요. 그래서 바닥에 내려놓기 **전에** 맞춰요. 그림으로 보는 원리는 맨 뒤의 "(원리) 바퀴 첫 시험"에 있어요.',
  warn:'이 확인이 끝나기 전에는 **바닥에 내려놓고 켜지 않아요.**',
  check:'다시 돌렸을 때 두 바퀴 모두 앞으로 돌고, Claude가 "둘 다 늘어나요"라고 했어요.',
  cam:[-150,230,310,-24,40,12],show:[...BOT,'vmOn','bp','usbE','fL','fR'],
  anim(t,c){dim(c);const k=c.loop(t,8),r=Math.min(Math.max(k-3,0),3.4);sw(c,k>2.6&&k<7);spin(c,0,r*.5);spin(c,1,r*.5);const on=r>0&&r<3.4;c.show('fL',on);c.show('fR',on);},
  labels:[{at:[-137,H+24,34],text:'먼저 스위치 O',tone:'bad',off:[-20,54],when:t=>t%8<2.6},{at:[10,78,80],text:'둘 다 앞으로',tone:'ok',off:[70,-40],when:t=>t%8>3}]}
]});
}
