/* 납땜 한 곳. 단위 mm. 근거: 주말_하드웨어_안내.md 2장. 보드는 뒷면이 위(우리 로봇 추천 방향), 긴 핀은 아래 브레드보드에 꽂힌 상태. */
GUIDE.add({id:'solder',title:'납땜 한 곳 하는 법',guide:'하드웨어 안내서 2장',
cam:[7,13,15,0,4,0],
base:['board','pins','pads','holder'],
build(c){
  const X=[-5.08,-2.54,0,2.54,5.08],B=4.1;                       // B = 보드 뒷면(지금 위쪽) 높이
  c.box(17,3,9,0xf3f1ea,[0,-1.5,0],{name:'holder',rough:.9});
  c.box(13.4,2.5,2.5,0x1c1f22,[0,1.25,0],{name:'holder'});
  c.prism([[-7.6,-4],[7.6,-4],[7.6,4],[-7.6,4]],1.6,0x1f6b4a,[0,2.5,0],{name:'board',rough:.8,holes:X.map(x=>[x,0,.5])});
  X.forEach((x,i)=>{const n=i===2?'pin3':'pins';c.box(.64,10.5,.64,0xd9b24c,[x,.35,0],{name:n,metal:.6});const g=i===2?'pad3':'pads';
    c.cyl(1,.06,0xd8a93a,[x,B+.03,0],{name:g,metal:.5});});
  // 인두: 끝이 원점, 오른쪽으로 기움
  const ir=c.group('iron',[.52,B+.12,.1],{rot:[0,0,-.72]});
  c.cyl(.28,7,0xc7ccd1,[0,3.5,0],{parent:ir,r2:1.5,metal:.7});c.cyl(1.5,9,0xaeb5bb,[0,11.5,0],{parent:ir,metal:.7});c.cyl(2.6,16,0x2b5b88,[0,24,0],{parent:ir});
  c.cyl(.36,1.6,0xf4f7f9,[0,.8,0],{parent:ir,r2:.66,metal:.95,rough:.12,name:'tinned'});
  // 실납: 끝이 원점, 왼쪽에서 들어옴
  const so=c.group('wire',[-.62,B+.45,.05],{rot:[0,0,1.02]});c.cyl(.4,16,0xb9c0c6,[0,8,0],{parent:so,metal:.8,rough:.3});
  const good=[[.33,1.38],[.36,1.15],[.44,.8],[.6,.42],[.82,.12],[1,0]];
  c.lathe(good,0xdde2e6,[0,B+.06,0],{name:'joint',metal:.85,rough:.16});
  c.lathe([[.34,1.2],[.5,1.15],[.66,.8],[.6,.35],[.4,.08]],0xe6b27a,[0,B+.08,0],{name:'smoke0',opacity:0});
  for(let i=0;i<5;i++)c.sphere(.35,0xc9d2d8,[0,B+1.5,0],{name:'smoke',opacity:.35});
  // 잘된 것 / 잘못된 것
  c.lathe(good,0xdde2e6,[X[0],B+.06,0],{name:'g_good',metal:.85,rough:.16});
  c.sphere(.78,0xdde2e6,[X[1],B+.95,0],{name:'g_ball',metal:.85,rough:.16});
  c.lathe([[.34,.35],[.45,.15],[.6,.02]],0xdde2e6,[X[2],B+.06,0],{name:'g_little',metal:.85,rough:.2});
  c.lathe(good,0xdde2e6,[X[3],B+.06,0],{name:'g_bridge',metal:.85,rough:.16});c.lathe(good,0xdde2e6,[X[4],B+.06,0],{name:'g_bridge',metal:.85,rough:.16});
  c.sphere(1,0xdde2e6,[(X[3]+X[4])/2,B+.3,0],{name:'bridge',metal:.85,rough:.16,scale:[1.25,.42,.62]});
  // 납흡입기
  const su=c.group('sucker',[(X[3]+X[4])/2,B+.9,0],{rot:[0,0,.35]});c.cyl(.75,5,0xf1f1ee,[0,2.5,0],{parent:su,r2:1.3});c.cyl(2.6,22,0x2d6fb3,[0,16,0],{parent:su});c.cyl(.8,6,0x222222,[0,29.5,0],{parent:su,name:'plunger'});
  // 거치대와 스펀지
  c.box(16,1.2,12,0x3b4248,[17,.6,-3],{name:'stand'});c.box(7,1.4,7,0xe8c86a,[13.5,1.9,-2],{name:'stand',rough:1});
},
steps:[
 {title:'시작 전에: 손, 눈, 작업대',do:['창문을 열어요. 작은 선풍기가 있으면 연기를 **옆으로** 보내요.','**배터리 팩**과 빌린 **Raspberry Pi**를 작업대에서 치워요.','인두기는 손에서 놓을 때마다 **거치대**에 꽂아요. 전선이 발이나 팔에 걸리지 않게 해요.','스펀지를 물에 적셔서 **꼭 짜요**.'],
  warn:'인두 끝은 약 350°C예요. 닿으면 바로 화상이에요. 떨어지는 인두기를 손으로 잡으려 하지 마세요. 납을 만진 손은 먹기 전에 씻어요.',
  why:'배터리에 인두나 납 방울이 닿으면 합선으로 불이 날 수 있어요. Pi는 빌린 물건이라 납땜하는 곳에 두지 않아요.',
  cam:[10,20,30,6,7,0],show:['board','pins','pin3','pads','pad3','holder','iron','tinned','stand'],hi:['iron'],
  labels:[{at:[.6,4.4,0],text:'약 350°C',tone:'bad',off:[-70,-30]},{at:[13.5,2.6,-2],text:'젖은 스펀지',off:[30,40]}]},
 {title:'인두 끝을 은색으로 만들기',do:['켜고 2~3분 기다려요. 온도 다이얼이 있으면 **320~350°C**(납이 든 실납 기준).','실납을 인두 끝에 살짝 대요. **1초 안에 녹으면** 충분히 뜨거운 거예요.','끝에 납이 얇게 입혀지면 젖은 스펀지에 한 번 닦아요.'],
  why:'깨끗한 은색 끝이라야 열이 잘 옮겨 가요. 까맣게 탄 끝은 뜨거워도 납을 밀어내요. 쉴 때도 납을 조금 입혀 두면 끝이 타지 않아요.',
  check:'인두 끝이 **은색으로 반짝여요.**',
  cam:[5,10,11,1,6,0],show:['iron','tinned','wire'],
  anim(t,c){const k=c.loop(t,5);c.move('iron',1,1.5,0);const into=c.ease(k,.3,1.3)-c.ease(k,2.6,3.4);c.move('wire',-3.2+3.3*into,1.4+.1*into,0);c.show('tinned',k>1.6||t>5);},
  labels:[{at:[1.6,6.2,0],text:'끝이 은색이면 준비 끝',tone:'ok',off:[60,-60]}]},
 {title:'1~2초: 패드와 핀을 함께 데우기',do:['인두 끝을 **둥근 금속(패드)**과 **핀**에 **동시에** 대요.','속으로 "하나, 둘" 세요. 아직 납은 안 대요.'],
  why:'납은 **뜨거운 쪽으로 퍼져요.** 핀만 데우면 납이 핀에만 뭉치고 패드에는 안 붙어요. 겉으로는 붙은 것 같아도 전기가 안 통하거나 나중에 떨어져요.',
  warn:'한 곳에 **5초 넘게** 대지 않아요. 패드가 기판에서 들뜨거나 검은 플라스틱이 녹아요. 안 되면 떼고 식힌 뒤 다시 해요.',
  cam:[5,9.5,10,0,4.3,0],show:['board','pins','pin3','pads','pad3','holder','iron','tinned'],
  anim(t,c){const k=c.loop(t,4.5),d=1-c.ease(k,.2,1)+c.ease(k,3.8,4.4);c.move('iron',2.6*d,2.8*d,0);const h=c.ease(k,1,2.8)-c.ease(k,3.9,4.4);['pin3','pad3'].forEach(n=>c.P(n).material.color.setRGB(.85+.15*h,.69-.32*h,.28-.2*h));},
  labels:[{at:[0,5.4,0],text:'핀',off:[-60,-50]},{at:[-.8,4.16,.5],text:'패드',off:[-80,30]},{at:[.6,4.3,.1],text:'둘 다 닿게',tone:'act',off:[90,30]}]},
 {title:'약 1초: 납은 핀과 패드가 만나는 곳에',do:['인두는 그대로 두고, 실납을 **인두 반대쪽**에서 핀 밑동에 대요.','실납이 **2~3mm** 들어가면 충분해요.'],
  why:'실납을 인두에 대면 바로 녹지만, 그건 인두가 뜨거운 것뿐이에요. 핀과 패드에 대서 녹으면 **그곳이 충분히 뜨겁다는 증거**예요.',
  check:'납이 저절로 **쏙 빨려 들어가듯** 패드 전체로 퍼져요.',
  cam:[4,9,10,0,4.5,0],show:['board','pins','pin3','pads','pad3','holder','iron','tinned','wire','joint','smoke'],
  anim(t,c){const k=c.loop(t,5),a=c.ease(k,.3,1.2);c.move('wire',-2.6*(1-a)+.35*c.ease(k,1.2,3)-2.6*c.ease(k,3.6,4.4),2*(1-a)-.2*c.ease(k,1.2,3)+2*c.ease(k,3.6,4.4),0);const g=c.ease(k,1.3,3);const j=c.P('joint');j.scale.set(.55+.45*g,Math.max(.02,g),.55+.45*g);c.show('joint',g>0);c.parts.smoke.forEach((m,i)=>{const s=c.loop(k*.8+i/5,1);m.position.set(Math.sin(i*2+s*3)*.6-.4,5.8+s*5,-.5);const o=g>0&&k<4.2?(1-s)*.3:0;m.material.opacity=o;m.material.transparent=true;m.scale.setScalar(.6+s*1.6);});},
  labels:[{at:[-.7,4.6,0],text:'납은 여기',tone:'act',off:[-80,40]},{at:[.6,4.4,0],text:'인두는 그대로',off:[90,40]}],
  quiz:{q:'실납이 인두에는 녹는데 핀 쪽에 대면 안 녹아요. 왜일까요?',a:'핀과 패드가 아직 덜 뜨거운 거예요. 실납을 떼고 인두를 1초쯤 더 댄 뒤 다시 해요. 자꾸 그러면 인두 끝이 까매졌거나 한쪽에만 닿은 거예요.'}},
 {title:'떼는 순서: 납 먼저, 인두는 나중',do:['**실납을 먼저** 떼요.','그다음 인두를 위로 떼요.','**5초 동안 건드리지 않아요.**'],
  why:'인두를 먼저 떼면 납이 굳으면서 실납이 그대로 붙어 버려요. 굳는 동안 흔들리면 속이 푸석해져서(냉납) 나중에 접촉이 끊겨요.',
  cam:[4,9,10,0,4.5,0],show:['board','pins','pin3','pads','pad3','holder','iron','tinned','wire','joint'],
  anim(t,c){const k=c.loop(t,6),w=c.ease(k,.6,1.4),i=c.ease(k,1.9,2.8);c.move('wire',-3.5*w,2.6*w,0);c.move('iron',3.2*i,4*i,0);const q=1-c.ease(k,2.4,4.6);c.P('joint').material.color.setRGB(.87+.13*q,.89-.2*q,.9-.42*q);},
  labels:[{at:[-1.2,5.2,0],text:'① 납',tone:'act',off:[-70,-50]},{at:[1.8,5.8,0],text:'② 인두',tone:'act',off:[90,10]},{at:[0,4.4,.8],text:'③ 5초 기다리기',tone:'ok',off:[0,90]}]},
 {title:'잘된 것과 잘못된 것',do:['휴대폰 카메라로 **크게 확대해서** 한 곳씩 봐요.'],
  table:[['모양','뜻','고치기'],['화산처럼 매끈한 원뿔','**잘됨**','그대로'],['공처럼 뭉침','패드를 덜 데움','인두를 다시 대고 2초'],['밑이 얇고 구멍이 보임','납 부족','조금 더 넣기'],['옆 핀과 이어짐','**합선**','다음 장면처럼 떼기'],['거칠고 잿빛','굳을 때 움직임','다시 녹이고 가만히']],
  cam:[0,12,13.5,0,4.3,0],show:['board','pins','pin3','pads','pad3','holder','g_good','g_ball','g_little','g_bridge','bridge'],
  labels:[{at:[-5.08,5,0],text:'잘됨',tone:'ok',off:[-20,-70]},{at:[-2.54,5.4,0],text:'공 모양',tone:'bad',off:[-10,70]},{at:[0,4.3,0],text:'부족',tone:'bad',off:[0,-80]},{at:[3.81,4.5,0],text:'합선',tone:'bad',off:[20,70]}],
  quiz:{q:'모터 드라이버에서 VM 핀과 바로 옆 VCC 핀이 납으로 이어지면 어떻게 될까요?',a:'VM에는 모터용 **6V**, VCC에는 ESP32용 **3.3V**가 들어가요. 이어지면 6V가 ESP32 쪽으로 들어가 망가뜨릴 수 있어요. 그래서 전원을 넣기 전에 멀티미터로 이웃 핀을 꼭 재요.'}},
 {title:'이어진 납 떼기',do:['**가벼우면:** 깨끗이 닦은 인두 끝을 두 핀 **사이에 대고 몸 쪽으로** 천천히 끌어내요. 납이 인두에 묻어 나와요.','**많으면:** 납흡입기를 끝까지 눌러 걸고, 인두로 납을 녹인 채 흡입기 끝을 바짝 대고 버튼을 눌러요.'],
  check:'멀티미터 **Ω, 다이얼 2**로 두 핀을 재서 **"1"(범위 넘음)**이나 큰 값이 나와요. 0 근처로 계속 있으면 아직 이어진 거예요.',
  why:'납은 뜨거운 금속에 달라붙어요. 깨끗한 인두 끝이 걸레처럼 남는 납을 가져가요.',
  cam:[7,12,12,3.4,4.3,0],show:['board','pins','pin3','pads','pad3','holder','g_bridge','bridge','sucker','plunger','iron','tinned'],
  anim(t,c){const k=c.loop(t,6);const inn=c.ease(k,.3,1.2);c.P('iron').position.set(3.9+3*(1-inn)+3*c.ease(k,3.8,4.6),4.5+3*(1-inn)+3*c.ease(k,3.8,4.6),.9);const s=c.ease(k,1.5,2.4)-c.ease(k,4,5);c.move('sucker',-2.4*(1-s),7*(1-s),0);const pop=c.ease(k,2.9,3);c.P('plunger').position.y=29.5-4*(1-pop);c.show('bridge',k<3);},
  labels:[{at:[3.81,4.6,0],text:'녹인 채 바짝 대고 버튼',tone:'act',off:[-110,80]}]},
 {title:'버리는 점퍼선으로 3~4번 연습',do:['F-F 점퍼선 2~3가닥을 반으로 잘라 서로 이어 봐요. 방법은 **모터 케이블 잇기** 장에 있어요.','살짝 당겨도 안 빠지고 모양이 매끈하면 실제 부품으로 가요.','쉬는 시간: **1시간에 10분**. 피곤하면 합선 실수가 늘어요.'],
  check:'당겨도 안 빠지는 이음을 **연속으로 2번** 만들었어요. 사진을 보내 주면 같이 볼게요.',
  cam:[5,10,12,0,4.3,0],show:['board','pins','pin3','pads','pad3','holder','g_good'],
  labels:[{at:[-5.08,5,0],text:'이 모양이 목표',tone:'ok',off:[30,-70]}]}
]});
