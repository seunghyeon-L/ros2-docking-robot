/* 도킹과 데이터 루프. 단위 mm. 근거: README 8~10장, 주말_런북.md 6~9장, learning/README_learning.md 5~10장, 실험_절차.md, sim_gazebo/README_gazebo.md 4장.
   충전대가 원점이고 입구가 +z. 로봇 길은 손으로 그린 곡선이 아니라 바퀴 두 개짜리 로봇의 움직임을 계산한 것이다:
   퍼지 길 = sw/fuzzy_docking.py의 규칙 15개 그대로(모터 지연·미끄러짐·인식 잡음 없음), 틀어지는 길 = 회전 명령을 조금씩 틀리게 넣은 설명용.
   성공률 숫자는 일부러 적지 않는다(고전 기준선을 다시 재는 중, 숫자는 발표 슬라이드). 모형은 00_overview.js의 GUIDE.kit. */
GUIDE.add({id:'docking',title:'도킹과 데이터 루프',guide:'README 8~10장, 런북 6~9장',
cam:[-330,1230,1660,0,10,440],
base:['floor','wall','dock','bot'],
build(c){
  const K=GUIDE.kit(c),o=c.o={K},H=Math.PI/2,D=Math.PI/180;
  // ---- 퍼지 규칙 15개와 로봇 움직임 (충전대 좌표 m: x = 앞으로 나온 거리, y = 왼쪽)
  const up=(x,a,b)=>x<=a?0:x>=b?1:(x-a)/(b-a),dn=(x,a,b)=>1-up(x,a,b),tri=(x,a,b,e)=>x<=a||x>=e?0:x<=b?(x-a)/(b-a):(e-x)/(e-b);
  const MD=[d=>up(d,.5,.7),d=>tri(d,.2,.4,.6),d=>dn(d,.2,.3)],MA=[a=>up(a,15,25),a=>tri(a,0,10,20),a=>tri(a,-5,0,5),a=>tri(a,-20,-10,0),a=>dn(a,-25,-15)];
  const V=[[.05,.12,.12,.12,.05],[0,.05,.05,.05,0],[-.05,0,.05,0,-.05]],W=[[.6,.25,0,-.25,-.6],[.6,.25,0,-.25,-.6],[.25,.25,0,-.25,-.25]];
  const fuzzy=(d,a)=>{let v=0,w=0,s=0;MD.forEach((f,i)=>MA.forEach((g,j)=>{const k=Math.min(f(d),g(a));v+=k*V[i][j];w+=k*W[i][j];s+=k;}));return s?[v/s,w/s]:[0,0];};
  const FP=[[-130,40,95],[40,80,75],[80,120,20]];                                             // 로봇 바닥 모양(dock_config.py)
  const hit=(x,y,h)=>{const f=[-Math.cos(h),-Math.sin(h)],l=[Math.sin(h),-Math.cos(h)];
    for(const [a,b,w] of FP)for(const u of [a,b])for(const s of [-w,0,w]){const px=x+f[0]*u+l[0]*s,A=Math.abs(y+f[1]*u+l[1]*s);if(A<=40?px<=0:A<213.2&&px<=(A-40)/1.732&&px>(A-40)/1.732-40)return true;}
    return [-1,1].some(q=>{const dx=100-x,dy=q*213.2-y,u=dx*f[0]+dy*f[1],s=dx*l[0]+dy*l[1];return FP.some(([a,b,w])=>u>=a&&u<=b&&Math.abs(s)<=w);});};
  /* 한 번 달리기. ctl(d, 겨누는각(lead), 시각) -> [v, w]. 충전대에 닿으면 끝 */
  o.drive=(x,y,hd,ctl)=>{let h=hd*D,sl=0,sr=0,L=0;const p=[];for(let t=0;t<30;t+=.02){const th=Math.PI+h,C=Math.cos(th),S=Math.sin(th),rx=-x*C-y*S,ry=x*S-y*C,d=Math.hypot(rx-.12,ry);
      const g=q=>q&&d>.15?Math.min(.25,.6*d):0,aim=q=>Math.atan2(-(g(q)-x)*S-y*C,(g(q)-x)*C-y*S)/D;p.push([y*1000,x*1000,H+h,sl,sr,g(true)*1000,L]);if(hit(x*1000,y*1000,h))break;
      const [v,w]=ctl(d,aim,t);x+=v*C*.02;y+=v*S*.02;h+=w*.02;sl+=(v-w*.0625)*20;sr+=(v+w*.0625)*20;L+=Math.abs(v)*20;}return p;};
  o.lead=(d,aim)=>fuzzy(d,aim(true));o.plain=(d,aim)=>fuzzy(d,aim(false));
  o.put=(B,p,u)=>{const i=Math.min(p.length-1,Math.max(0,Math.round(u*(p.length-1)))),q=p[i];B.G.position.set(q[0],0,q[1]);B.G.rotation.y=q[2];B.wheels[0].rotation.z=-q[3]/32.5;B.wheels[1].rotation.z=-q[4]/32.5;return q;};
  o.trail=(name,p,color,r=5,y=4,a=0,b=p.length-1,op)=>{const P=[];let last=-99;for(let i=a;i<=b;i++)if(p[i][6]-last>=14||i===b){P.push([p[i][0],y,p[i][1]]);last=p[i][6];}
    const m=c.wire(P,r,color,{name,seg:160,opacity:op});m.reveal=u=>{const i=Math.max(a,Math.min(b,Math.round(u*(p.length-1))));m.geometry.setDrawRange(0,Math.floor((p[i][6]-p[a][6])/Math.max(1,p[b][6]-p[a][6])*160)*60);};return m;};
  // ---- 공통 무대
  c.box(1300,4,1240,0xf4f5f4,[0,-2,560],{name:'floor',rough:1});c.box(1300,220,12,0xb9c6d0,[0,110,-60],{name:'wall',rough:1});K.dock('dock',{rot:[0,-H,0]});
  o.bot=K.robot('bot');K.shadow(o.bot.G,250,170);
  // 1) 거리 구역
  const zone=(r0,r1,col,op,y)=>{const g=new c.T.RingGeometry(r0,r1,64,1,-128*D,76*D);const m=new c.T.Mesh(g,c.mat(col,{opacity:op,rough:1,double:true}));m.rotation.x=-H;m.position.y=y;c.P('zones').add(m);};c.group('zones');
  zone(500,1010,0x2f6fd0,.22,1);zone(200,600,0xe0a800,.3,1.6);zone(60,300,0xd0451b,.28,2.2);
  o.pA=o.drive(1,.2,-15,o.lead);o.tA=o.trail('tA',o.pA,0x1c232b);
  // 2) 판을 바로 겨눔 / 앞쪽 점을 겨눔
  o.pB=o.drive(1,.3,0,o.plain);o.pB2=o.drive(1,.3,0,o.lead);o.tB=o.trail('tB',o.pB,0xc8321e,6);o.tB2=o.trail('tB',o.pB2,0x17864a,6,5);c.sphere(17,0xe0700f,[0,20,0],{name:'goal'});K.bar('aimline',5,5,0xe0700f,{opacity:.8});
  c.box(4,2,700,0x8c99a5,[0,1.5,350],{name:'axis'});K.mark('bad2',[20,60,130]);K.mark('ok2',[-14,60,130]);
  // 3) 신경망
  const F=c.group('net');c.box(860,4,500,0xf8f9f9,[-8,-2,0],{parent:F,rough:1});
  const L0=K.lidar(c.group(undefined,[-262,0,0],{parent:F}));o.nl=L0;
  const rs=[...Array(60)].map((_,i)=>{const a=i/60*2*Math.PI,q=K.scan(0,700,H,[...K.dockSegs,[-640,-40,640,-40,'w'],[-640,-40,-640,1100,'w'],[640,-40,640,1100,'w'],[-640,1100,640,1100,'w']],60)[i];return q?q.r:600;});
  o.ray=rs.map((r,i)=>{const a=H+(i/60*2*Math.PI-Math.PI),l=Math.max(8,Math.min(104,8+(r-420)*.17)),m=c.box(l,9,4.5,0xd42a2a,[-262+Math.cos(a)*(38+l/2),14,-Math.sin(a)*(38+l/2)],{parent:F,rot:[0,a,0]});return m;});
  const col=(x,n,g,cl)=>[...Array(n)].map((_,i)=>c.sphere(13,cl,[x,16,(i-(n-1)/2)*g],{parent:F}));
  o.h1=col(-12,9,46,0x5b76c9);o.h2=col(116,9,46,0x5b76c9);
  const ln=(A,B)=>{const g=new c.T.BufferGeometry().setFromPoints(A.flatMap(p=>B.flatMap(q=>[p,q])));const m=new c.T.LineSegments(g,new c.T.LineBasicMaterial({color:0x8196b0,transparent:true,opacity:.8}));F.add(m);};
  const pos=a=>a.map(m=>m.position.clone().setY(14)),inp=[...Array(9)].map((_,i)=>new c.T.Vector3(-116,14,(i-4)*26));ln(inp,pos(o.h1));ln(pos(o.h1),pos(o.h2));
  const out=[[236,-95],[236,95]].map(([x,z])=>c.sphere(20,0xe0700f,[x,18,z],{parent:F}));o.out=out;ln(pos(o.h2),pos(out));
  c.arrow([0,18,0],[92,18,0],0xe0700f,{r:7,parent:c.group('vA',[270,0,-95])});
  const pw=[...Array(12)].map((_,i)=>{const a=.2+i/11*3.7;return [314+42*Math.cos(a),18,95-42*Math.sin(a)];});c.wire(pw,6,0xe0700f,{name:'wA'});c.arrow([314+42*Math.cos(3.8),18,95-42*Math.sin(3.8)],[314+42*Math.cos(4.7),18,95-42*Math.sin(4.7)],0xe0700f,{r:6,name:'wA'});
  [0,1,2].forEach(i=>c.sphere(9,0xffa32b,[0,20,0],{name:'np',rough:.3}));o.seg3=[[-116,-12],[-12,116],[116,236]];
  // 4) 틀어지는 정책
  const st=[1,.16,0],dr=(d,aim,t)=>t<1.2?fuzzy(d,aim(true)):t<5.2?[.1,.09]:[.08,.02],TC=6.4;   // 처음만 맞고, 그 뒤로는 왼쪽으로 조금 더 돎
  [[1,.09,0],[1,.16,0],[1,.23,0]].forEach(s=>o.trail('demo',o.drive(...s,o.lead),0x2fa866,9,2,0,undefined,.55));
  o.pS=o.drive(...st,dr);o.tS=o.trail('tS',o.pS,0xe0570b,6,6);K.mark('new4',[-62,8,400]);K.mark('hit4',[-205,120,90]);
  // 5) 데이터 루프
  o.pD=o.drive(...st,(d,aim,t)=>t<TC?dr(d,aim,t):fuzzy(d,aim(true)));o.cut=Math.round(TC/.02);o.t1=o.trail('t5',o.pD,0xe0570b,6,6,0,o.cut);o.t2=o.trail('t5',o.pD,0x1f66d0,8,7,o.cut);o.pN=o.drive(...st,o.lead);o.t3=o.trail('t5',o.pN,0x17864a,6,5);
  c.group('crate',[-440,0,470]);[[0,80,150,8],[0,-80,150,8],[75,0,8,160],[-75,0,8,160]].forEach(([x,z,w,d])=>c.box(w,70,d,0x8a6a44,[x,35,z],{parent:c.P('crate'),rough:.9}));c.box(150,6,160,0x6f5434,[0,3,0],{parent:c.P('crate')});
  o.cubes=[...Array(14)].map((_,i)=>{const q=o.pD[Math.round(c.lerp(o.cut,o.pD.length*.86,i/13))],m=c.box(20,20,20,0x1f66d0,[q[0],22,q[1]],{name:'cube'});m.q=q;m.to=[-490+(i%4)*33,16+Math.floor(i/12)*22,425+(Math.floor(i/4)%3)*40];return m;});
  const B=c.group('brain',[-440,0,170]);c.box(190,6,150,0xdfe6f2,[0,3,0],{parent:B,rough:1});[[-60,3],[0,4],[60,2]].forEach(([x,n])=>{for(let i=0;i<n;i++)c.sphere(14,0x5b76c9,[x,26,(i-(n-1)/2)*34],{parent:B});});
  c.arrow([-440,8,372],[-440,8,262],0x5b6672,{r:7,name:'go'});c.arrow([-330,8,170],[-240,8,300],0x5b6672,{r:7,name:'go'});
  K.mark('s1',[0,0,0]);K.mark('s2',[0,0,0]);K.mark('s3',[-440,60,540]);K.mark('s4',[-440,40,120]);K.mark('s5',[30,8,420]);
  // 6) 정책 세 개
  c.box(1000,4,420,0xf8f9f9,[0,-2,20],{name:'pbase',rough:1});
  const slab=(x,y,cl,n)=>c.box(170,56,120,cl,[x,y+28,0],{name:n,rough:.8});[-270,0,270].forEach(x=>{c.box(210,16,170,0xc3cbd1,[x,8,0],{name:'pbase'});slab(x,18,0x7d93ad,'demoS');});
  slab(0,78,0x2a9d8f,'autoS');const mo=c.group('autoS',[0,136,0]);c.box(96,62,6,0x24272b,[0,48,-8],{parent:mo});c.box(84,50,1,0x8fd3ca,[0,48,-4.4],{parent:mo});c.box(12,20,6,0x3a3f45,[0,9,-8],{parent:mo});c.box(50,3,30,0x3a3f45,[0,1.5,-4],{parent:mo});
  slab(270,78,0xe0700f,'humS');const kb=c.group('humS',[270,136,0]);c.box(120,9,52,0x2b2f34,[0,4.5,10],{parent:kb});for(let r=0;r<3;r++)for(let i=0;i<9;i++)c.box(9.5,4,11,0xf1f3f4,[-50+i*12.5,11,-6+r*15],{parent:kb});
  K.mark('mA',[0,225,0]);K.mark('mH',[270,152,0]);
  // 7) 시험 자리와 연습 자리
  const spot=(n,x,y,h,cl,nm)=>{const X=y*1000,Z=x*1000,th=H+h*D;c.box(60,1.6,9,cl,[X,1.4,Z],{name:nm});c.box(9,1.6,60,cl,[X,1.4,Z],{name:nm});c.arrow([X,4,Z],[X+Math.cos(th)*125,4,Z-Math.sin(th)*125],cl,{r:4.5,name:nm});};
  o.S=[[.8,0,0],[.8,.15,0],[.8,-.15,0],[.6,0,20],[.6,0,-20],[1,.2,-15]];o.S.forEach((s,i)=>spot('S'+(i+1),...s,0x1f66d0,'S'));[[.7,.1,10],[.7,-.1,-10],[.9,0,25],[.9,0,-25],[1.1,-.2,15]].forEach((s,i)=>spot('T'+(i+1),...s,0xe0700f,'T'));
  o.order=[[2,'fuzzy'],[0,'C_real'],[5,'A'],[1,'A'],[4,'fuzzy'],[3,'C_real']];['fuzzy','A','C_real'].forEach(n=>K.mark('who_'+n,[0,0,0]));
  // 8) 닿았지만 실패
  const line=(y0,h)=>{let x=.36,y=y0+Math.tan(h*D)*.24;const p=[];for(let i=0;i<400;i++){p.push([y*1000,x*1000,H+h*D,i,i,0,i]);if(hit(x*1000,y*1000,h*D))break;x-=Math.cos(h*D)*.001;y-=Math.sin(h*D)*.001;}return p;};
  o.g8=line(.009,2);o.b8=line(.0245,14);   // 접점이 판에 닿는 곳: 가운데에서 약 5mm, 각도 2도 / 14도
  c.box(40,1.6,210,0x2fa866,[0,1.2,108],{name:'band',opacity:.5});c.box(4,3,440,0x17863f,[0,158,222],{name:'mid8'});K.bar('head8',4,3,0xc8321e);K.mark('ok8',[40,62,150]);K.mark('no8',[40,62,160]);
  // 9) 배운 방과 처음 보는 방
  [-1,1].forEach(q=>c.box(760,4,1240,0xf4f5f4,[q*400,-2,540],{name:'rooms',rough:1}));c.box(760,220,12,0xb9c6d0,[-400,110,-60],{name:'rooms',rough:1});
  [-1,1].forEach(q=>K.dock('rooms',{pos:[q*400,0,0],rot:[0,-H,0]}));o.b2=K.robot('bot2');K.shadow(o.b2.G,250,170);const sh=(p,x)=>p.map(q=>[q[0]+x,...q.slice(1)]);
  o.p9a=sh(o.drive(1,.2,-15,o.lead),-400);o.p9b=sh(o.drive(1,.2,-15,(d,a,t)=>[.1,t<4?.07:.021]),400);o.t9a=o.trail('t9',o.p9a,0x17864a);o.t9b=o.trail('t9',o.p9b,0xc8321e);K.mark('hit9',[612,120,100]);K.mark('ok9',[-400,120,60]);
},
steps:[
 {title:'퍼지 제어: 사람 말로 쓴 운전 규칙',do:['**퍼지 제어**는 "멀면 빠르게, 왼쪽에 있으면 왼쪽으로" 같은 **사람의 말**을 속도 숫자로 바꾸는 방법이에요.','앞 장의 거리 d는 3가지(멂, 보통, 가까움), 각도 α는 5가지로 나눠요. 그래서 규칙이 **3 × 5 = 15개**예요.','바닥 색이 겹친 곳에서는 두 규칙이 **섞여요.** 그래서 속도가 부드럽게 바뀌어요.'],
  table:[['거리','정면','조금 왼쪽','많이 왼쪽'],['멂','빠르게 직진','빠르게 + 왼쪽','느리게 + 왼쪽 크게'],['보통','느리게 직진','느리게 + 왼쪽','멈추고 왼쪽 크게'],['가까움','느리게 직진','멈추고 왼쪽','**뒤로** 빼며 왼쪽']],
  why:'딱 잘라 나누면 경계를 넘는 순간 속도가 툭 바뀌어 덜컥거려요. 오른쪽은 왼쪽 규칙의 거울이에요. 그림의 길은 이 규칙 15개로 계산했어요(모터 지연과 미끄러짐은 뺌).',
  add:['zones','tA'],
  anim(t,c){const o=c.o,u=c.lerp(0,1,Math.min(1,Math.max(0,(c.loop(t,10)-.6)/7.8)));o.put(o.bot,o.pA,u);o.tA.reveal(u);o.bot.head.rotation.y=t*6;},
  labels:[{at:[-400,2,700],text:'멂: 빠르게',tone:'act',off:[-50,20]},{at:[-210,2,350],text:'보통: 느리게',tone:'act',off:[-84,12]},{at:[-110,2,170],text:'가까움: 조심',tone:'bad',off:[-100,-24]}],
  quiz:{q:'왜 하필 퍼지인가요?',a:'이 프로젝트가 비교하려는 게 "사람이 쓴 규칙"과 "데이터로 배운 규칙"이라서요. 퍼지는 사람의 말을 그대로 규칙으로 적으니까, 로봇이 왜 그렇게 움직였는지 설명할 수 있어요. 학습 정책과 견줄 기준으로 딱 좋아요.'}},
 {title:'판이 아니라 판 앞을 먼저 겨눠요',do:['판을 바로 겨누면(빨간 길) 비스듬히 온 각도가 **끝까지 남아요.**','그래서 멀 때는 충전대 한가운데 선 위의 **앞쪽 점**(주황 공)을 겨눠요. 판에서 최대 25cm 앞이에요.','가까워질수록 공이 판 쪽으로 가고, 15cm 안에서는 판 가운데를 겨눠요(초록 길).'],
  why:'주차할 때 칸 앞에서 먼저 차를 **나란히** 세우고 들어가는 것과 같아요. 규칙 15개는 그대로이고 겨누는 점만 바꿨어요. 실물에서는 충전대 방향을 라이다로 짐작하니 그림보다 흔들릴 수 있어요.',
  cam:[-90,1640,1060,20,0,530],add:['tB','goal','aimline','axis'],
  anim(t,c){const o=c.o,k=c.loop(t,15),first=k<7,p=first?o.pB:o.pB2,u=Math.min(1,Math.max(0,(k-(first?.4:7.4))/5.4)),q=o.put(o.bot,p,u),g=first?0:q[5];o.tB.reveal(first?u:1);o.tB2.reveal(first?0:u);o.tB2.visible=!first;
   c.P('goal').position.set(0,20,g+(first?6:8));o.K.setBar(c.P('aimline'),[q[0],q[1]],[0,g],20);o.bot.head.rotation.y=t*6;const say=(n,v)=>o.K.say(this.cam,n,v);say('bad2',first&&u>=1);say('ok2',!first&&u>=1);},
  labels:[{at:'goal',text:'겨누는 점',tone:'act',off:[-84,10]},{at:'bad2',text:'비스듬히 닿음',tone:'bad',off:[100,20]},{at:'ok2',text:'더 나란히 닿음',tone:'ok',off:[100,50]},{at:[0,2,690],text:'충전대 한가운데 선',off:[-40,40]}]},
 {title:'학습 정책: 거리 180개에서 바로 속도로',do:['라이다 한 바퀴를 **거리 180개**로 줄여요(2도마다 하나).','작은 **신경망**이 그 숫자를 받아 "앞으로 얼마, 돌기 얼마"를 바로 내요. 충전대를 따로 찾지 않아요.','신경망은 곱하고 더하는 계산을 여러 층 쌓은 거예요. 곱하는 수를 사람이 정하지 않고 **데이터로 맞춰요.**'],
  why:'선생이 운전한 장면을 잔뜩 보여 주고 똑같이 따라 하게 했어요. 이것을 **모방학습**이라고 해요. 선생은 시뮬레이션 안에서 충전대의 **정답 위치를 아는** 퍼지 제어기예요. 신경망은 정답 위치 없이 라이다만 보고 같은 명령을 내야 해요.',
  cam:[-12,700,590,-14,0,14],show:['net','vA','wA','np'],
  anim(t,c){const o=c.o,k=c.loop(t,3.2);o.nl.rotation.y=t*6;const lit=(a,v)=>a.forEach((m,i)=>{m.material.emissive.setHex(0xff8a1c);m.material.emissiveIntensity=v*(.35+.65*Math.abs(Math.sin(i*2.3+Math.floor(t/3.2))));});
   const b=(a,e)=>o.K.bump(k,a,e);lit(o.ray,.7*b(0,.9));lit(o.h1,.8*b(1.1,1.8));lit(o.h2,.8*b(1.6,2.3));lit(o.out,.9*b(2.1,3));
   c.parts.np.forEach((m,i)=>{const s=o.seg3[i],u=(k-(.7+i*.5))/.5;m.visible=u>0&&u<1;const z0=[0,-44,44][i],z1=[-44,44,-95][i];m.position.set(c.lerp(s[0],s[1],u),20,c.lerp(z0,z1,u));});
   c.P('vA').scale.x=.55+.45*Math.abs(Math.sin(t*.7));},
  labels:[{at:[-262,44,0],text:'거리 180개',tone:'bad',off:[6,-104]},{at:[52,16,-184],text:'신경망',off:[0,-34]},{at:[316,18,-95],text:'앞으로 속도',tone:'act',off:[-12,-40]},{at:[314,18,137],text:'도는 속도',tone:'act',off:[-8,36]}],
  quiz:{q:'왜 강화학습이 아니라 모방학습인가요?',a:'강화학습은 수없이 실패하면서 점수로 배워요. 저희는 시뮬레이션 안에 정답을 아는 선생이 있어서, 그걸 따라 하는 쪽이 빨라요. 점수를 어떻게 줄지 설계하지 않아도 되고, 실물에서는 틀어진 순간 사람이 바로 정답을 줄 수 있어요.'}},
 {title:'따라 하기만 배우면 왜 틀어질까요',do:['초록 길이 선생이 **보여 준 길**이에요. 정책은 이 근처의 장면만 봤어요.','정책이 아주 조금 틀리면(주황) 로봇이 조금 다른 자리로 가요. 거기서 또 조금 틀려요.','틀림이 쌓여 **한 번도 못 본 자리**에 가면, 거기서 어떻게 돌아와야 하는지 배운 적이 없어요.'],
  why:'선생은 늘 잘하기 때문에 시범에는 **"틀어졌다가 돌아오는 장면"이 거의 없어요.** 시뮬레이션에서 시범만 본 정책의 실패는 대부분 충전대 날개에 부딪히는 것이었어요. 그림의 주황 길은 설명하려고 일부러 틀리게 만든 길이에요.',
  cam:[-130,1640,1190,-30,0,560],add:['demo','tS'],
  anim(t,c){const o=c.o,u=Math.min(1,Math.max(0,(c.loop(t,10)-.6)/6.6));o.put(o.bot,o.pS,u);o.tS.reveal(u);o.bot.head.rotation.y=t*6;const say=(n,v)=>o.K.say(this.cam,n,v);say('new4',u>.72);say('hit4',u>=1);},
  labels:[{at:[84,4,700],text:'보여 준 길',tone:'ok',off:[104,-6]},{at:'new4',text:'못 본 자리',tone:'act',off:[-84,40]},{at:'hit4',text:'날개에 부딪힘',tone:'bad',off:[-34,-66]}],
  quiz:{q:'시범을 훨씬 많이 모으면 해결되지 않나요?',a:'시뮬레이션에서 해 봤어요. 시범만 같은 양으로 늘린 정책은 조금 나아지는 데 그쳤고, 틀어진 자리의 정답을 넣은 정책이 훨씬 나았어요. 데이터의 양보다 어떤 장면이 들어 있는지가 중요했어요.'}},
 {title:'데이터 루프: 틀어진 자리의 정답을 모아요',do:['정책이 스스로 운전해요. 틀어져도 괜찮아요. 지금은 시험이 아니에요.','틀어지는 순간 넘겨받아 **되돌아오는 운전**을 보여 줘요(파랑). 실물에서는 사람이 키보드를 꾹 눌러요.','"틀어진 장면 + 되돌아오는 명령"을 **모아요.**','모은 것을 더해 **다시 학습**해요. 그리고 다시 1번으로 가요.'],
  why:'운전 연수와 같아요. 구경만 한 학생은 차선을 벗어나면 못 돌아와요. 직접 몰다가 교정받은 학생은 돌아와요. 이 방법을 **DAgger(대거)**라고 해요. 시뮬레이션에서는 자동 선생이 넘겨받는 대신, 정책이 지나간 **모든 장면에 정답을 적어 줬어요.**',
  cam:[-190,1570,1360,-130,0,560],add:['t5','crate','cube','brain','go'],
  anim(t,c){const o=c.o,k=c.loop(t,19),n=o.pD.length-1,uc=o.cut/n;let u,p=o.pD;if(k<4.6)u=uc*Math.max(0,k-.6)/4;else u=Math.min(1,uc+(1-uc)*(k-4.9)/4);const again=k>=13;if(again){p=o.pN;u=Math.min(1,(k-13.2)/4.4);}
   const R=o.put(o.bot,p,Math.max(0,u));o.t1.reveal(again?1:Math.min(u,uc));o.t2.visible=!again&&k>4.9;o.t2.reveal(u);o.t1.visible=!again;o.t3.visible=again;o.t3.reveal(Math.max(0,u));o.bot.head.rotation.y=t*6;
   o.cubes.forEach((m,i)=>{const q=m.q,bn=uc+(1-uc)*.86*i/13,f=c.ease(k,9.2+i*.07,10.5+i*.07);m.visible=!again&&u>=bn&&k>4.9||again;m.position.set(c.lerp(q[0],m.to[0],f),c.lerp(22,m.to[1],f)+Math.sin(Math.PI*f)*180,c.lerp(q[1],m.to[2],f));});
   o.K.glow('brain',k>11.6&&k<13.2?.35+.35*Math.sin(k*14):0);const say=(n,v,at)=>o.K.say(this.cam,n,v,at);say('s1',k<4.6,[R[0],150,R[1]]);say('s2',k>=4.6&&k<9.1,[R[0],150,R[1]]);say('s3',k>=9.1&&k<11.6);say('s4',k>=11.6&&k<13.2);say('s5',k>=15.4);},
  labels:[{at:'s1',text:'① 스스로 운전',tone:'act',off:[98,10]},{at:'s2',text:'② 바로잡기',tone:'act',off:[94,46]},{at:'s3',text:'③ 장면 모으기',tone:'act',off:[34,30]},{at:'s4',text:'④ 다시 학습',tone:'act',off:[16,-44]},{at:'s5',text:'이번엔 도킹',tone:'ok',off:[84,0]}]},
 {title:'정책 세 개의 이름을 섞지 않아요',do:['아래 층은 세 정책이 모두 본 **시뮬레이션 시범**이에요. 위에 얹은 것이 달라요.'],
  table:[['정확한 이름','시범에 더한 것'],['policy_A','없음(시범만)'],['policy_C (C_sim)','시뮬레이션 **자동 선생**의 정답'],['policy_C_real','실제 로봇에서 **사람**의 정답']],
  why:'C와 C_real을 섞어 말하면 "사람이 고쳐 줘서 좋아졌다"는 **근거 없는 말**이 돼요. C_real을 만들 때 자동 선생이 고친 데이터는 일부러 빼요. 넣으면 사람 덕분인지 자동 선생 덕분인지 알 수 없어요.',
  warn:'`policy_C_real`은 **아직 없어요.** 내일 실제 로봇으로 만들어요. 그 전에는 결과 칸을 비워 두고 "진행 중"이라고 말해요.',
  cam:[0,420,840,0,96,10],show:['pbase','demoS','autoS','humS'],
  anim(t,c){const k=c.loop(t,8),a=1-c.ease(k,.8,1.8)+c.ease(k,7.4,8),h=1-c.ease(k,2.2,3.2)+c.ease(k,7.4,8);c.move('autoS',0,150*a,0);c.fade('autoS',1-a);c.move('humS',0,150*h,0);c.fade('humS',1-h);const K=c.o.K;K.say(this.cam,'mA',a<.6,[0,225+150*a,0]);K.say(this.cam,'mH',h<.6,[270,152+150*h,0]);},
  labels:[{at:[-270,10,88],text:'policy_A',off:[0,40]},{at:[0,10,88],text:'policy_C',tone:'ok',off:[0,40]},{at:[270,10,88],text:'policy_C_real',tone:'act',off:[-4,40]},{at:[-270,74,0],text:'시범만',off:[0,-40]},{at:'mA',text:'+ 자동 선생',tone:'ok',off:[0,-34]},{at:'mH',text:'+ 사람',tone:'act',off:[0,-50]}],
  quiz:{q:'policy_C가 좋아진 건 사람이 고쳐 준 덕분인가요?',a:'아니요. policy_C를 고쳐 준 건 시뮬레이션 안에서 정답을 아는 자동 선생이에요. 사람이 고친 건 policy_C_real이고, 그 효과는 실제 로봇으로 따로 재야 말할 수 있어요.'}},
 {title:'공정하게 비교하기',do:['시험 자리 **S1~S6**(파랑)과 연습 자리 **T1~T5**(주황)를 따로 둬요. 연습 자리는 사람이 바로잡는 데이터를 모을 때만 써요.','퍼지, policy_A, policy_C_real을 **섞인 순서**로 시험해요. 한 라운드 = 3방식 × 6자리 = 18번이에요.','시험 중에는 손대지 않아요. 결과가 마음에 안 든다고 다시 하지 않아요.'],
  why:'연습한 자리에서 시험을 보면 실력인지 외운 건지 알 수 없어요. 한 방식을 몰아서 재면 배터리가 줄어든 뒤에 잰 방식만 손해를 봐요. 섞으면 그 손해가 고르게 나뉘어요.',
  cam:[-200,1560,1790,0,0,600],add:['S','T'],
  anim(t,c){const o=c.o,n=Math.floor(Math.max(0,t)/2.4)%6,k=c.loop(Math.max(0,t),2.4),[s,w]=o.order[n],[x,y,h]=o.S[s],up=240*(1-c.ease(k,.1,.7)+c.ease(k,2,2.4)),B=o.bot.G;B.position.set(y*1000,up,x*1000);B.rotation.y=Math.PI/2+h*Math.PI/180;o.bot.head.rotation.y=t*6;
   ['fuzzy','A','C_real'].forEach(q=>o.K.say(this.cam,'who_'+q,q===w&&up<200,[y*1000,160,x*1000]));},
  labels:[{at:'who_fuzzy',text:'퍼지 차례',tone:'ok',off:[84,-34]},{at:'who_A',text:'policy_A 차례',off:[92,-4]},{at:'who_C_real',text:'policy_C_real 차례',tone:'act',off:[104,-64]},{at:[-150,2,800],text:'S: 시험',off:[-70,8]},{at:[-200,2,1100],text:'T: 연습',tone:'act',off:[-62,-10]}],
  check:'조건마다 방식별 **30번**(5라운드)이 목표예요. 못 채우면 넓어진 오차 범위를 그대로 보여 줘요.',
  quiz:{q:'횟수가 적은데 결과를 믿을 수 있나요?',a:'적을수록 오차 범위가 넓어요. 그래서 성공률만 말하지 않고 신뢰구간을 같이 보여 드려요. 신뢰구간은 진짜 성공률이 있을 만한 범위예요. 범위가 많이 겹치면 어느 쪽이 낫다고 단정하지 않아요.'}},
 {title:'닿았다고 성공은 아니에요',do:['접점이 닿으면 로봇은 저절로 멈춰요. 하지만 기록에는 **"닿음"**으로만 남아요.','로봇을 그대로 두고 **자**로 옆 어긋남을, **각도기**로 각도를 재요.'],
  table:[['성공하려면 (셋 다)','기준'],['옆 어긋남','2cm 이하'],['각도','10도 이하'],['날개','먼저 닿지 않음']],
  why:'가상 시험(Gazebo)에서 날개를 스치고 **14도나 비뚤게** 들어갔는데도 접점이 켜진 적이 있어요. 닿은 것만 세면 성공이 부풀려져요.',
  cam:[-60,800,330,0,20,118],show:['floor','wall','dock','bot','band','mid8','head8'],
  anim(t,c){const o=c.o,k=c.loop(t,9),g=k<4.5,u=c.ease(g?k:k-4.5,.4,2.2);const q=o.put(o.bot,g?o.g8:o.b8,u),C=Math.cos(q[2]),S=Math.sin(q[2]);o.K.setBar(c.P('head8'),[q[0]+118*C,q[1]-118*S],[q[0]-250*C,q[1]+250*S],158);o.bot.head.rotation.y=t*6;o.K.say(this.cam,'ok8',g&&u>=1);o.K.say(this.cam,'no8',!g&&u>=1);},
  labels:[{at:'ok8',text:'나란함: 성공',tone:'ok',off:[110,-96]},{at:'no8',text:'비뚤게 닿음: 실패',tone:'bad',off:[110,-66]},{at:[-12,2,205],text:'옆 2cm 안',tone:'ok',off:[-120,50]}],
  quiz:{q:'성공 기준이 왜 2cm인가요? 결과를 보고 맞춘 건 아닌가요?',a:'실험 전에 정했어요. 접점판이 8cm, 로봇 접점 블록이 4cm라서, 옆으로 2cm까지는 블록이 판 안에 다 들어와요. 이 기준을 모든 방식에 똑같이 써요.'}},
 {title:'시뮬레이션 결과로 말할 수 있는 것, 없는 것',do:['**숫자는 발표 슬라이드에 있어요.** 고전 방식의 성적을 실제 로봇용 인식 프로그램으로 다시 재는 중이라 여기에는 적지 않아요.','그림의 오른쪽 길은 설명용이에요. 가상 시험(Gazebo)에서도 이 자리에서 출발한 policy_C가 벽이 먼 방에서는 날개 끝에 부딪혔어요.'],
  table:[['말할 수 있어요','아직 말할 수 없어요'],['시뮬레이션 안에서, 틀어진 자리의 정답을 배운 policy_C가 시범만 본 policy_A보다 나았어요','실제 로봇에서도 그래요'],['데이터의 양보다 **종류**가 중요했어요','**사람이** 고쳐 줘서 좋아졌어요'],['벽이 가까운 방에서 배운 정책은 벽이 먼 방에서 **크게 나빠졌어요**','학습이 규칙보다 늘 나아요']],
  why:'policy_A와 policy_C는 **충전대 바로 뒤에 벽이 있는 방**(틈 1~25cm)에서만 배웠어요. 벽이 먼 방은 못 본 장면이에요. 그래서 실물 실험도 충전대를 벽에 붙여요. 이 배치가 **학습 정책에 유리하다**는 것도 발표에서 꼭 같이 말해요.',
  cam:[0,1500,1950,0,0,470],show:['rooms','bot','bot2','t9'],
  anim(t,c){const o=c.o,u=Math.min(1,Math.max(0,(c.loop(t,11)-.6)/7.4)),ub=Math.min(1,u*o.p9a.length/o.p9b.length);o.put(o.bot,o.p9a,u);o.put(o.b2,o.p9b,ub);o.t9a.reveal(u);o.t9b.reveal(ub);o.bot.head.rotation.y=o.b2.head.rotation.y=t*6;o.K.say(this.cam,'ok9',u>=1);o.K.say(this.cam,'hit9',ub>=1);},
  labels:[{at:[-640,120,-54],text:'벽이 바로 뒤: 배운 방',tone:'ok',off:[46,-40]},{at:[440,200,-2],text:'벽이 멂: 처음 보는 방',tone:'bad',off:[6,-40]},{at:'ok9',text:'도킹',tone:'ok',off:[-64,56]},{at:'hit9',text:'날개에 부딪힘',tone:'bad',off:[-92,74]}],
  quiz:{q:'환경이 조금만 달라져도 나빠진다면, 학습 방식은 쓸모없는 것 아닌가요?',a:'배운 환경과 비슷하면 잘 되고 다르면 나빠진다는 걸 확인한 거예요. 벽이 가까운 방과 먼 방을 섞어 다시 가르치니 두 곳에서 비슷한 성적이 나왔어요. 이건 시뮬레이션 추가 실험이고 따로 검증하기 전이에요. 어떤 환경에서 무엇이 강한지 아는 것이 이 프로젝트의 목표예요.'}}
]});
