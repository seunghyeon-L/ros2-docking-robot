/* 바퀴 첫 시험. 단위 mm. 근거: 주말_하드웨어_안내.md 7장, CHANGES_1212.md 3~5장, 주말_런북.md 5장.
   로봇 앞이 -z, 왼쪽이 -x(뒤에서 본 모습), 바퀴축이 원점. 옆에서 보는 바퀴 장면(7·8)은 화면 왼쪽이 앞. 크기는 robot_3d 추정값과 실측(지름 65, 간격 125). */
GUIDE.add({id:'motortest',title:'(원리) 바퀴 첫 시험',guide:'하드웨어 안내서 7장',
cam:[0,300,470,0,80,10],
base:['table'],
build(c){
  const T=c.T,LIFT=38.75,CPR=2520,FL=0x55707e,G='#17663c',B='#a3201c',K='#14181c',PI2=Math.PI*2;c.CPR=CPR;c.PI2=PI2;c.LIFT=LIFT;
  const sign=(name,str,w,h,pos,col,o={})=>c.text(str,w,h,pos,{name,bg:'#ffffff',color:col,face:'front',...o});
  // 글자가 바뀌는 화면. set([[글,색],...])
  const scr=(name,w,h,pos,o={})=>{const cv=document.createElement('canvas');cv.width=640;cv.height=Math.round(640*h/w);const tx=new T.CanvasTexture(cv);tx.encoding=T.sRGBEncoding;tx.anisotropy=4;const g=c.group(name,pos,o),m=new T.Mesh(new T.PlaneGeometry(w,h),new T.MeshBasicMaterial({map:tx,toneMapped:false}));m.position.z=1.2;g.add(m);c.box(w+6,h+6,2,0x39434b,[0,0,0],{parent:g});let last='';
    g.userData.set=rows=>{const s=JSON.stringify(rows);if(s===last)return;last=s;const q=cv.getContext('2d'),H=cv.height/rows.length;q.fillStyle='#10161a';q.fillRect(0,0,cv.width,cv.height);q.textBaseline='middle';rows.forEach(([t,col],i)=>{let f=H*.66;q.font=`700 ${f}px "Malgun Gothic","Apple SD Gothic Neo",sans-serif`;const tw=q.measureText(t).width;if(tw>600){f*=600/tw;q.font=`700 ${f}px "Malgun Gothic","Apple SD Gothic Neo",sans-serif`;}q.fillStyle=col||'#e8eef2';q.fillText(t,20,H*(i+.53));});tx.needsUpdate=true;};g.userData.set([['','']]);return g;};
  // 바퀴(축 x). 안의 묶음을 돌림: 앞으로 a만큼 = rotation.x -a (윗부분이 -z로)
  const wheel=(name,pos,o={})=>{const g=c.group(name,pos,o);c.cyl(32.5,26,0x1d2024,[0,0,0],{parent:g,axis:'x',seg:44});c.cyl(20,27,0xd9a400,[0,0,0],{parent:g,axis:'x'});c.cyl(5,29,0x6b5200,[0,0,0],{parent:g,axis:'x'});
    for(let i=0;i<5;i++){const a=i*PI2/5;c.box(27.4,6,6,0x3a2f08,[0,13*Math.cos(a),13*Math.sin(a)],{parent:g});}for(let i=1;i<14;i++){const a=i*PI2/14;c.box(25,1.6,3,0x454b52,[0,32.4*Math.cos(a),32.4*Math.sin(a)],{parent:g,rot:[a,0,0]});}
    c.box(26.8,17,7,0xffffff,[0,25,0],{parent:g});return g;};
  c.box(1300,6,1300,FL,[0,-3.2,0],{name:'table',rough:1});
  // 로봇
  const rb=c.group('rob',[0,LIFT,0]),pz=p=>25-p,bz=[];for(let i=0;i<=12;i++){const t=i/12,u=1-t;bz.push([75*u*u*u+3*75*u*u*t+3*45*u*t*t,pz(76*u*u*u+3*96*u*u*t+3*108*u*t*t+108*t*t*t)]);}
  const half=[[50,pz(-106.5)],[50,pz(52)],[72,pz(60)],...bz],pl=[...half,...half.slice(0,-1).reverse().map(p=>[-p[0],p[1]])];
  [44,107].forEach(y=>c.prism(pl,3,0xb98f4e,[0,y,0],{parent:rb,rough:.7}));[[46,72],[-46,72],[46,-82],[-46,-82]].forEach(([x,p])=>c.cyl(3.2,60,0xc9a227,[x,77,pz(p)],{parent:rb,metal:.5}));
  [-40.5,40.5].forEach(x=>{c.box(19,22.5,54,0x1e1f22,[x,32.5,18],{parent:rb});c.cyl(10,30,0xc4c8ce,[x,32.5,52],{parent:rb,axis:'z',metal:.5});});c.box(60,19,66,0x2a2d31,[0,34,37],{parent:rb});
  c.cyl(12.5,11,0xeeeeea,[0,12.5,122],{parent:rb,axis:'x'});c.box(20,20,14,0xb9bdc3,[0,32,118],{parent:rb});
  c.box(78,2,52,0x24408e,[0,51,-22],{parent:rb});c.box(54,5,28,0x15181b,[0,60,-22],{parent:rb});c.box(38,1.6,60,0x1d4fa8,[-29,51,45],{parent:rb});
  c.box(40,30,40,0xf0e6cc,[0,62,-103],{parent:rb});c.box(40,5,65,0xe2c48d,[0,49.6,-85],{parent:rb});[-8,8].forEach(x=>c.box(5,30,.6,0xc9713a,[x,62,-123.4],{parent:rb,metal:.5}));
  c.cyl(27,40,0x1d2024,[0,131,-3],{parent:rb});c.box(56,2,85,0x1f7a3c,[0,115,70],{parent:rb});
  c.box(21,14,15,0x151618,[-38,117,122],{parent:rb});c.box(17,5,11,0xc62828,[-38,126,122],{parent:rb,rot:[0,0,.18]});
  wheel('wL',[-62.5,32.5,0],{parent:'rob'});wheel('wR',[62.5,32.5,0],{parent:'rob'});
  c.box(84,60,150,0xa47c48,[0,30,14],{name:'stand',rough:.95});
  c.arrow([-62.5,18,0],[-62.5,LIFT-1,0],0xd5261f,{name:'gap',r:1.6});c.arrow([-62.5,20,0],[-62.5,1,0],0xd5261f,{name:'gap',r:1.6});
  scr('st',210,92,[0,262,-90],{rot:[-.35,0,0]});
  // 앞 방향 화살표: 바퀴 윗부분이 범퍼 쪽으로
  c.arrow([-84,LIFT+68,26],[-84,LIFT+68,-34],0xd5261f,{name:'fw',r:2.6});c.arrow([84,LIFT+68,26],[84,LIFT+68,-34],0xd5261f,{name:'fwR',r:2.6});
  // 2장: 새 펌웨어 문
  scr('term',230,132,[0,96,-30]);c.box(96,6,40,0x1d4fa8,[46,3,62],{name:'xl'});c.box(22,18,34,0x2f7ed8,[10,15,62],{name:'xl'});c.cyl(5,1.4,0xc9d0d6,[10,24.6,62],{name:'xl',metal:.8});sign('xl','OUT+',34,14,[10,40,62],K);
  c.wire([[-150,12,90],[-110,10,84],[-70,12,70],[-40,14,64]],4,0xc62828,{name:'vm'});c.cyl(5.2,15,0x22262a,[-34,14.4,63],{name:'vm',axis:'x',rot:[0,.2,.05]});
  sign('old','옛 펌웨어: 여기서 멈춤',190,24,[0,182,-30],B);sign('new','새 펌웨어: 다음 단계로',190,24,[0,182,-30],G);
  // 4장: STBY 문. 6V → 문 → 모터
  c.box(70,40,60,0x1d4fa8,[-125,20,0],{name:'s4'});sign('s4','모터 전원 6V',72,20,[-125,24,30.6],K);c.wire([[-90,16,0],[-60,16,0],[-14,16,0]],4,0xc62828,{name:'p1'});c.wire([[-14,16,0],[20,16,0],[50,18,0],[78,36,0]],4,0xc62828,{name:'p2'});
  [-24,24].forEach(z=>c.box(10,84,8,0x3b4650,[-14,42,z],{name:'s4'}));c.box(10,8,56,0x3b4650,[-14,88,0],{name:'s4'});c.box(5,60,40,0xd5261f,[-14,32,0],{name:'gate'});
  wheel('w4',[112,40,0],{rot:[0,Math.PI/2,0]});c.box(20,26,40,0x1e1f22,[112,40,-36],{name:'s4'});
  c.box(66,8,40,0x15181b,[-14,120,-40],{name:'s4'});sign('s4','ESP32',46,16,[-14,134,-30],K);c.wire([[-14,116,-30],[-14,108,-12],[-14,92,0]],2,0xe0b000,{name:'sg'});
  c.flow(['p1','p2'],0xffd21f,{name:'cur',n:10,r:5.4});scr('s4t',200,62,[20,196,-40]);
  // 5장: EN 버튼
  c.box(60,4,120,0x15181b,[-70,10,40],{name:'esp'});c.box(40,6,40,0xc4c8ce,[-70,15,4],{name:'esp',metal:.6});c.box(16,7,14,0xc9d0d6,[-70,14,94],{name:'esp',metal:.7});[[-90,'EN'],[-50,'BOOT']].forEach(([x,s])=>{c.box(13,5,13,0xd9dde0,[x,14,82],{name:'esp'});c.text(s,s==='EN'?16:24,10,[x,12.4,66],{name:'esp',color:'#ffffff'});});c.cyl(4,3.4,0x24282c,[-90,18,82],{name:'en'});
  const fg=c.group('finger',[-90,20,82],{rot:[.5,0,.25]});c.cyl(7,44,0xe3b48f,[0,28,0],{parent:fg,r2:9});c.sphere(7,0xe3b48f,[0,6,0],{parent:fg});
  wheel('w5',[62,36,20]);c.box(34,30,34,0x1e1f22,[28,36,20],{name:'esp'});scr('s5',216,78,[0,142,-40]);
  // 7장: 네 가지 경우. 옆에서 본 바퀴, 화면 왼쪽이 앞
  [[-72,196],[72,196],[-72,66],[72,66]].forEach(([x,y],i)=>{const f=i<2?1:-1,h=c.group('h7',[x,y,0],{rot:[0,Math.PI/2,0]});wheel('w7',[0,0,0],{parent:h});
    c.arrow([x+26*f,y+44,14],[x-26*f,y+44,14],f>0?0x2d8a55:0xd5261f,{name:'a7',r:2.6});scr('c7',104,26,[x,y-50,14]);});
  // 8장: 폭주. 펌웨어 식(PI)과 모터 모형을 그대로 계산해 둠(시험 c1과 같은 조건: 엔코더 반대, 목표 0.1m/s)
  {const VF=.58,M=PI2*.0325/CPR;let u=0,I=0,v=0,pos=0,slow=0,fr=0,pc=0,f=0;c.run=[];for(let n=0;n<120;n++){const vm=pc*M/.01;pc=0;if(!f){const e=.1-vm,it=Math.min(.5,Math.max(-.5,I+e*.01)),r=.1/VF+1.2*e+12*it;let a=Math.min(1,Math.max(-1,r));a=Math.min(u+.05,Math.max(u-.05,a));if(Math.abs(a-r)<1e-6)I=it;u=a;slow=u>.6&&vm<.02?slow+1:0;if(slow>50){f=1;u=0;}}
    c.run.push([u,vm,pos,f]);for(let i=0;i<10;i++){const m=u>.15?(u-.15)/.85*VF:0;v+=(m-v)*.001/.08;pos+=v*.001;fr-=v*.001/M;const k=Math.trunc(fr);fr-=k;pc+=k;}}}
  const h8=c.group('h8',[92,50,0],{rot:[0,Math.PI/2,0]});wheel('w8',[0,0,0],{parent:h8});c.box(150,6,60,0x3b4650,[92,6,-10],{name:'s8'});c.box(12,44,12,0x3b4650,[92,28,-24],{name:'s8'});
  scr('s8t',158,92,[-70,66,0]);c.box(26,120,4,0xdfe5e8,[182,76,0],{name:'s8'});const br=c.group('bar',[182,17,4]);c.box(20,1,4,0xd5261f,[0,.5,0],{parent:br});c.box(36,1.8,6,0x14181c,[184,17+118*.6,5],{name:'s8'});c.text('60%',34,17,[220,17+118*.6,5],{name:'s8',face:'front',bg:'#ffffff',color:K});c.text('출력',30,15,[182,146,4],{name:'s8',face:'front',bg:'#ffffff',color:K});
  c.wire([[-70,118,0],[-60,146,0],[10,158,0],[80,140,0],[92,100,0]],3,0xc62828,{name:'up'});c.wire([[60,30,10],[34,-4,14],[-20,-10,14],[-60,-2,12],[-70,14,6]],3,0x2f80c2,{name:'dn'});c.flow('up',0xffd21f,{name:'fu',n:6,r:4.6});c.flow('dn',0xffd21f,{name:'fd',n:6,r:4.6});
  sign('say1','"뒤로 가네? 더 세게!"',170,24,[-40,190,0],B);sign('say2','fault: 멈춤',110,24,[-40,190,0],G);
  // 10장: 순서 계단
  [['H-2','방향·부호',0x2f6f9f],['H-3','한 바퀴 수',0x3c7f5c],['H-4','속도 제어',0x8a6a2f],['바닥','달리기',0x8a3b4a]].forEach(([a,b,col],i)=>{const x=-144+96*i,h=22+24*i;c.box(90,h,92,col,[x,h/2,0],{name:'stp'});c.text(a,60,h<30?18:20,[x,h-11,46.6],{name:'stp',face:'front',color:'#ffffff'});sign('stp',b,84,18,[x,-12,60],K);});
  const mn=c.group('mini',[0,0,0]);c.box(44,6,56,0xb98f4e,[0,22,0],{parent:mn});c.cyl(11,14,0x1d2024,[0,32,-4],{parent:mn});[-26,26].forEach(x=>c.cyl(13,9,0x1d2024,[x,13,0],{parent:mn,axis:'x'}));
},
steps:[
 {title:'상자 위에 올리고, 손은 스위치 옆',do:['로봇을 상자 위에 올려 **두 바퀴가 공중에 뜨게** 해요.','Pi는 **12/12에 잘 켜졌던 휴대폰 충전기**로 켜요. **라이다 USB는 뽑아요.**','Pi에서 `power`를 쳐서 **0x0**인지 봐요. 아니면 멈춰요.','`/cmd_vel`(달리기 명령)을 보내는 프로그램은 **모두 꺼요.** 자동 도킹, 키보드 조종 같은 것이에요.'],
  why:'첫 시험에서는 바퀴가 어느 쪽으로 돌지 아무도 몰라요. 그냥 내려놓으면 갑자기 달려가 부딪히거나 책상에서 떨어질 수 있어요. Pi를 충전기로 따로 켜면 로커 스위치를 꺼도 Pi는 안 꺼져요. 그래서 스위치가 **모터 비상 정지**가 돼요.',
  check:'바퀴를 손으로 돌려도 **아무 데도 안 닿고**, 스위치에 바로 손이 가요.',
  cam:[-330,250,390,0,82,20],show:['table','rob','wL','wR','stand','gap'],
  anim(t,c){const k=c.loop(t,7),s=1-c.ease(k,.4,1.8);c.move('rob',0,80*s,0);c.show('gap',k>2);},
  labels:[{at:[-75,20,0],text:'바퀴 밑이 비게',tone:'act',off:[-44,44]},{at:[-38,168,122],text:'스위치: 손은 여기',tone:'bad',off:[40,-56]},{at:[-20,130,-123],text:'앞(범퍼 쪽)',off:[-60,-76]}]},
 {title:'새 펌웨어인지 먼저 확인',do:['모터 전원선(**VM 굵은 선**)은 아직 XL4016에 **잇지 않아요.** 끝은 테이프로 감아 둬요.','ESP32를 Pi의 USB에 꽂고, 창 하나에서 `agent`를 켜요. ESP32와 Pi를 이어 주는 프로그램이에요.','다른 창에서 `ros2 topic list`를 쳐요.'],
  table:[['목록에','뜻과 할 일'],['`/motor_test` **있음**','**새 펌웨어.** 다음 장면으로'],['`/motor_test` 없음','옛 펌웨어. **VM을 잇지 말고** Claude에게 다시 빌드 부탁'],['`/odom`도 없음','`ROS_DOMAIN_ID=0 ros2 topic list`를 쳐 봐요. 여기서 보이면 옛 펌웨어, 안 보이면 ESP32와 연결이 안 된 것']],
  why:'새 펌웨어(ESP32 안의 프로그램)에는 안전장치가 들어 있어요. 명령이 0.2초 끊기면 멈추고, 바퀴가 폭주하면 스스로 꺼요. 옛 펌웨어에는 없어요.',
  warn:'`/motor_test`가 안 보이면 **절대 VM을 잇지 않아요.**',
  check:'목록에 **`/motor_test`**가 보여요.',
  cam:[0,120,420,0,72,0],show:['table','term','xl','vm','old','new'],
  anim(t,c){const k=c.loop(t,10),n=k>=5,a=[['$ ros2 topic list','#9fb3bf']];c.P('term').userData.set(n?[...a,['/esp32_status'],[k>6?'/motor_test   ← 있다!':'/motor_test','#7be0a0'],['/odom']]:[...a,['/parameter_events'],['/rosout'],[k>1.2?'(/motor_test 없음)':'','#ff9d97']]);c.show('old',!n&&k>1.2);c.show('new',n&&k>6);},
  labels:[{at:[-36,14,63],text:'VM: 아직 안 이음',tone:'bad',off:[-76,40]}]},
 {title:'"앞으로"가 어느 쪽인지, 손으로 먼저',do:['VM 선이 **안 이어져 있는지** 다시 봐요.','이 명령으로 ESP32 상태를 계속 봐요. `ros2 topic echo --qos-reliability best_effort /esp32_status`','왼쪽 바퀴를 손으로 **앞으로** 천천히 돌려요. 바퀴 **윗부분이 범퍼 쪽**으로 가는 방향이에요. **[12]**가 늘어나는지 봐요.','오른쪽 바퀴도 앞으로 돌리며 **[13]**을 봐요.'],
  why:'대괄호 번호는 상태 목록의 칸 번호예요(0부터 셈). [12]와 [13]은 **엔코더**(모터 뒤의 회전 세는 부품)가 센 수예요. 모터 전원 없이 손으로 먼저 보면 모터가 튈 걱정이 없어요. 그림의 숫자는 예시예요.',
  check:'늘어나면 **+**, 줄어들면 **−**로 적어요. 줄어들어도 고장이 아니에요. 돌리는 동안 **[1]·[2]는 계속 0**이어야 해요.',
  quiz:{q:'바퀴를 돌려도 [12]가 전혀 안 변해요. 무엇부터 볼까요?',a:'왼쪽 엔코더 선이에요. 전원(VCC·GND)과 A·B 선이 꽂혀 있는지, 이음이 끊기지 않았는지 봐요. 방향이 문제라면 값이 줄어들기라도 해요.'},
  cam:[-560,240,40,0,128,0],show:['table','rob','wL','wR','stand','fw','st'],
  anim(t,c){const k=c.loop(t,8),a=c.ease(k,.8,3.4)*.5+c.ease(k,4,6.6)*.5;c.P('wL').rotation.x=-a*c.PI2;const s=c.P('st');s.position.set(-30,262,0);s.rotation.set(0,-Math.PI/2,0);s.userData.set([['[12] 왼쪽: '+Math.round(a*c.CPR),'#7be0a0'],['[13] 오른쪽: 0']]);},
  labels:[{at:[-84,107,-32],text:'윗부분이 범퍼 쪽으로',tone:'act',off:[-84,-52]},{at:[-40,84,-76],text:'범퍼',off:[-46,56]}]},
 {title:'STBY: 모터 앞의 잠금 문',do:['**STBY**(스탠바이)는 모터 드라이버(TB6612)에 있는 **잠금 문**이에요.','평소에는 **닫혀 있어요(LOW).** 모터 전원이 있어도 모터로 못 가요.','0이 아닌 명령이 올 때만 **열려요(HIGH).**','명령이 **0.2초 끊기면** 힘을 0으로 내린 뒤 다시 닫아요.'],
  why:'프로그램이 멈추거나 케이블이 빠져도 바퀴가 계속 돌면 위험해요. 그래서 "계속 시키는 동안만" 열리는 문을 달았어요. 손을 떼면 닫히는 문과 같아요.',
  check:'"명령이 없으면 문이 닫힌다"를 말로 설명할 수 있어요.',
  cam:[-215,215,400,0,98,0],show:['table','s4','p1','p2','gate','w4','sg','cur','s4t'],
  anim(t,c){const k=c.loop(t,9),on=k>2&&k<6.3,cmd=k>2&&k<6;c.move('gate',0,54*(c.ease(k,2,2.25)-c.ease(k,6.2,6.45)),0);c.show('cur',on);c.P('cur').userData.set(t,.3);const a=k<2?0:k<6.3?(k-2)*3:12.9+.6*(1-Math.exp(-(k-6.3)/.2));c.P('w4').rotation.set(0,Math.PI/2,0);c.P('w4').rotateX(-a);c.P('s4t').userData.set([[cmd?'명령: 0.15 (계속 옴)':'명령: 없음',cmd?'#7be0a0':'#9fb3bf'],[on?'STBY: HIGH (열림)':'STBY: LOW (닫힘)',on?'#7be0a0':'#ff9d97']]);},
  labels:[{at:[-14,90,24],text:'STBY 문',tone:'act',off:[-76,-2]},{at:[112,66,14],text:'모터와 바퀴',off:[0,-64]}]},
 {title:'모터 전원 잇고, EN 눌러 보기',do:['스위치 **끔.** VM 굵은 선을 XL4016 **OUT+** 나사에 조여요. (OUT이 **5.8~6.2V**인 것을 잰 뒤예요.)','스위치 **켬.** 손은 스위치 옆에 둬요.','ESP32의 **EN 버튼**(다시 시작 버튼)을 누르며 **바퀴를 봐요.**','상태에서 **[15]=0**(이상 없음), **[0]=1**(명령 없음), **[1]·[2]=0**(힘 없음)을 보고, [12]와 [13] 값을 적어요.'],
  why:'ESP32가 다시 켜지는 짧은 순간에는 STBY 문을 아무도 안 잡고 있어요. 드라이버 안의 저항이 대신 닫아 줄 것으로 보지만 **미확인**이에요. 그래서 눈으로 봐요.',
  warn:'꿈틀하면 바로 **스위치를 끄고** Claude에게 알려요. 남는 10kΩ 1개를 STBY와 GND 사이에 달아 문을 닫아 둘 거예요.',
  check:'EN을 눌러도 바퀴가 **꿈틀하지 않아요.** 나중에 펌웨어를 다시 올릴 때도 같은 것을 한 번 더 봐요.',
  cam:[-40,245,430,0,66,10],show:['table','esp','en','finger','w5','s5'],
  anim(t,c){const k=c.loop(t,8),d=c.ease(k,1.6,2)-c.ease(k,2.5,2.9);c.move('finger',0,34*(1-d),0);c.move('en',0,-2*c.ease(k,1.9,2)+2*c.ease(k,2.5,2.6),0);const on=k>=1.95&&k<2.55,v=k<1.95?41.3+k:k-2.55;c.P('s5').userData.set([[on?'다시 켜지는 중...':'[14] 켜진 뒤 '+Math.max(0,v).toFixed(1)+'초',on?'#ffd27a':'#e8eef2'],['[15] fault  0   [1] 출력  0','#7be0a0']]);},
  labels:[{at:[-90,19,82],text:'EN 버튼',tone:'act',off:[-36,44]},{at:[76,44,30],text:'꿈틀하지 않아야 정상',tone:'ok',off:[20,56]}]},
 {title:'왼쪽 바퀴만, 약하게 15%',do:['이 명령을 쳐요. `ros2 topic pub -r 10 /motor_test geometry_msgs/msg/Vector3 "{x: 0.15, y: 0.0, z: 0.0}"`','**로봇 뒤에서** 봐요. 왼쪽 바퀴만 도는지, **[12]**만 변하는지 봐요. 도는 방향과 +/−를 적어요.','윙 소리만 나고 안 돌면 **Ctrl+C**로 멈추고 0.2 → 0.25 → 0.3으로 올려요. **돌기 시작한 값**을 적어요.','Ctrl+C로 멈춘 뒤, 오른쪽은 `{x: 0.0, y: 0.15, z: 0.0}`으로 같은 시험을 해요. 이번엔 **[2]와 [13]**이에요.'],
  table:[['이렇게 되면','고치기 (스위치부터 끔)'],['왼쪽이 돌고 [12]가 변함','맞아요. 다음으로'],['**오른쪽** 바퀴가 돎','모터 선(1·6번)과 엔코더 선(3·4번)을 **둘 다** 좌우로 바꿔 꽂기'],['왼쪽이 도는데 **[13]**이 변함','엔코더 선(3·4번)**만** 좌우로 바꿔 꽂기'],['0.3에서도 안 돎','멈추고 배선과 전원 보기']],
  why:'이 명령은 속도를 맞추려 하지 않고 **정해진 힘만** 줘요. 그래서 부호가 틀려도 폭주하지 않아요. 한쪽씩 하면 좌우가 바뀐 것도 바로 보여요.',
  check:'두 바퀴 모두 "어느 바퀴, 어느 방향, 카운트 + 또는 −, 돌기 시작한 값"을 적었어요. 시험이 끝나면 스위치를 꺼요.',
  cam:[0,300,470,0,124,0],show:['table','rob','wL','wR','stand','fw','st'],
  anim(t,c){const k=c.loop(t,9),r=Math.min(Math.max(k-1,0),5),a=r*.5+(k>6?.04*(1-Math.exp(-(k-6)/.15)):0),on=k>1&&k<6.2;c.P('wL').rotation.x=-a*c.PI2;c.show('fw',on);c.P('st').userData.set([['[1] 왼쪽 출력: '+(on?'0.15':'0.00'),on?'#7be0a0':'#e8eef2'],['[12] 왼쪽: '+Math.round(a*c.CPR),on?'#7be0a0':'#e8eef2'],['[13] 오른쪽: 0']]);},
  labels:[{at:[-75,60,20],text:'왼쪽만 돌아요',tone:'act',off:[-56,-76]},{at:[75,60,20],text:'오른쪽은 가만히',off:[60,-76]}]},
 {title:'네 가지 경우: 무엇을 고칠까',do:['적어 둔 결과를 아래 표에서 찾아요. 왼쪽과 오른쪽을 **따로** 찾아요.','**선은 다시 안 꽂아요.** 숫자를 Claude에게 알려 주면 펌웨어를 고쳐 다시 빌드해요.','다시 올리고 앞 장면의 시험을 **한 번 더** 해요.'],
  table:[['','+0.15에서 본 것','dir','enc'],['①','앞으로 돎, 카운트 +','+1','+1'],['②','앞으로 돎, 카운트 −','+1','**−1**'],['③','뒤로 돎, 카운트 +','**−1**','**−1**'],['④','뒤로 돎, 카운트 −','**−1**','+1']],
  why:'**dir**은 모터가 도는 방향만, **enc**는 세는 방향만 뒤집는 숫자예요. 모터 두 개가 서로 마주 보게 달려 있어서 한쪽이 반대인 건 흔할 수 있어요(예상, 미확인).',
  check:'다시 시험했을 때 **두 바퀴 모두 ①번**(앞으로, +)이에요.',
  quiz:{q:'오른쪽 바퀴가 뒤로 돌면서 [13]이 늘어났어요. 무엇을 알려 주면 될까요?',a:'"오른쪽: 뒤로, +"예요. 표의 ③번이라 dir도 −1, enc도 −1이에요. 방향을 뒤집으면 세는 방향도 같이 뒤집히기 때문에 둘 다 바꿔야 해요.'},
  cam:[0,122,480,0,122,0],show:['h7','w7','a7','c7'],
  anim(t,c){const k=c.loop(t,10),w=c.parts.w7,s=c.parts.c7;[[1,1],[1,-1],[-1,1],[-1,-1]].forEach(([f,e],i)=>{const a=k*.42;w[i].rotation.x=-f*a*c.PI2;const n=Math.round(e*a*c.CPR);s[i].userData.set([['①②③④'[i]+'  '+(n>0?'+':n<0?'−':'')+Math.abs(n),e>0?'#7be0a0':'#ff9d97']]);});},
  labels:[{at:[-98,240,14],text:'← 앞',tone:'ok',off:[-14,-26]},{at:[98,110,14],text:'뒤 →',tone:'bad',off:[46,8]}]},
 {title:'엔코더가 거꾸로면 왜 폭주할까',do:['속도 제어는 **목표**와 **잰 속도**를 비교해서 모자라면 더 세게, 넘치면 약하게 해요.','엔코더가 거꾸로 세면, 앞으로 빨라질수록 "뒤로 가고 있네"로 보여요.','그래서 **더 세게** 밀고, 그러면 더 뒤로 가는 것처럼 보여요. 끝까지 올라가요.'],
  why:'새 펌웨어는 힘이 60%를 넘었는데 그 방향으로 안 도는 상태가 **0.5초** 이어지면 스스로 멈춰요. 계산한 모형에서는 멈추기까지 **약 0.65초, 25cm**를 달렸어요(실측 아님). 그래서 `/cmd_vel`을 보내기 **전에** 부호부터 맞춰요. 그림은 실제보다 느려요.',
  table:[['멈춘 뒤 푸는 순서 ([15]가 1일 때)'],['1. 스위치 **끔**'],['2. **EN 버튼** 누르기'],['3. [15]가 **0**인지 보기'],['4. 스위치 켬. 무슨 일이 있었는지 적어서 Claude에게']],
  check:'부호를 맞추기 전에는 **`/cmd_vel`을 보내지 않는다**고 기억했어요.',
  cam:[46,84,540,42,76,0],show:['s8','h8','w8','s8t','bar','up','dn','fu','fd','say1','say2'],
  anim(t,c){const k=c.loop(t,10),i=Math.min(119,Math.max(0,Math.floor((k-.6)*12.5))),[u,v,p,f]=c.run[i];c.P('w8').rotation.x=-p/.0325*2;c.P('bar').scale.y=Math.max(.5,u*118);c.P('s8t').userData.set([['목표   +0.10 m/s'],['잰 값  '+(v<-.004?'−':'+')+Math.abs(v).toFixed(2)+' m/s',v<-.02?'#ff9d97':'#e8eef2'],['출력   '+Math.round(u*100)+'%',u>.6?'#ff9d97':'#e8eef2']]);c.show('say1',!f&&v<-.03);c.show('say2',!!f);const m=!f&&k>.6;c.show('fu',m);c.show('fd',m);c.P('fu').userData.set(t,.5);c.P('fd').userData.set(t,.5);},
  labels:[{at:[-10,-9,14],text:'거꾸로 센 값',tone:'bad',off:[30,32]}]},
 {title:'한 바퀴가 몇 카운트인지: 10바퀴 돌리기',do:['부호를 맞춘 펌웨어로 해요. **명령은 보내지 않아요.**','바퀴에 마스킹테이프로 표시하고 [12] 값을 적어요.','손으로 **앞으로 정확히 10바퀴** 돌리고 다시 읽어요.','**(나중 값 − 처음 값) ÷ 10**이 한 바퀴 카운트(**CPR**)예요. 오른쪽은 [13]으로 해요.'],
  why:'지금 펌웨어의 2520은 **가정한 값**이에요. 한 바퀴보다 열 바퀴로 재면 멈춘 자리가 조금 틀려도 오차가 10분의 1로 줄어요.',
  check:'두 바퀴 모두 **+ 값**이에요. 같은 모터라 서로 비슷할 거예요. 하드웨어 안내서 8장 기록표 34번에 적고 Claude에게 알려요.',
  cam:[-560,230,30,0,128,0],show:['table','rob','wL','wR','stand','fw','st'],
  anim(t,c){const k=c.loop(t,15),a=10*Math.min(1,Math.max(0,(k-.8)/10.5)),s=c.P('st');c.P('wL').rotation.x=-a*c.PI2;s.position.set(-30,262,0);s.rotation.set(0,-Math.PI/2,0);s.userData.set(a<10?[['돌린 바퀴: '+Math.floor(a+1e-6)+' / 10'],['[12] '+Math.round(a*c.CPR),'#7be0a0']]:[['10바퀴 끝'],['25200 ÷ 10 = 2520','#7be0a0']]);},
  labels:[{at:[-76,71.25,-30],text:'표시가 10번 돌게',tone:'act',off:[-70,50]},{at:[-30,262,108],text:'숫자는 예시',off:[40,50]}]},
 {title:'시험 순서 지키기, 바닥은 맨 나중',do:['새 CPR을 넣은 펌웨어를 올린 **뒤에** 속도 제어를 켜요. 아직 **바퀴는 든 채**예요.','창 하나에 `agent`, 다른 창에 `ros2 topic pub -t 30 -r 10 /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.05}}"`를 쳐요.','**3초 돌고 멈추면** 통과예요. 끝나면 스위치를 꺼요.'],
  table:[['단계','하는 일','통과'],['H-2','한쪽씩 15%','둘 다 "앞으로, +"'],['H-3','10바퀴로 CPR','값을 넣고 다시 올림'],['H-4','든 채 속도 제어 0.05','[3]·[4]가 0.05 근처, [15]=0'],['바닥','같은 명령','3초에 **약 15cm** 앞으로']],
  why:'앞 단계가 틀리면 뒤 단계가 위험해져요. 부호가 틀리면 폭주하고, CPR이 틀리면 속도가 그만큼 틀려요. 그런데 **CPR이 틀린 건 폭주 감지가 못 잡아요.**',
  warn:'CPR을 확인하기 전에는 **바닥에서 달리지 않아요.**',
  quiz:{q:'진짜 CPR이 1260인데 2520으로 둔 채 달리면 어떻게 될까요?',a:'두 배로 빨리 달려요. 로봇은 카운트를 절반만 받으니 "아직 느리네" 하고 속도를 두 배로 올려요. 도는 방향은 맞아서 안전장치도 안 걸려요.'},
  cam:[0,190,460,0,58,0],show:['stp','mini'],
  anim(t,c){const k=c.loop(t,11),i=Math.min(3,Math.floor(k/2.6)),q=i<3?c.ease(k-2.6*i,1.5,2.4):0;c.P('mini').position.set(-144+96*(i+q),22+24*i+24*c.ease(q,0,.5)+20*Math.sin(Math.PI*q),0);},
  labels:[]}
]});
