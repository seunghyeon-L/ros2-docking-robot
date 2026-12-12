/* 2층 조립. 단위 mm. 근거: 주말_하드웨어_안내.md 6A장, README G단계, robot_3d/index.html(배치 제안), RPLIDAR C1 데이터시트 v1.0(밑면에서 29.8mm, 삼각형이 앞, 케이블은 뒤).
   로봇: 원점 = 바퀴축 가운데의 바닥, 앞 = +x, 왼쪽 = -z. 부품 모형은 00_overview.js의 GUIDE.kit. Pi는 라이다와 2cm 띄운 자리(제안). */
{
const PI=Math.PI,TOP=110,SCAN=TOP+1+29.8,PX=-90.3,PY=TOP+1;       // TOP 위층 판 윗면, SCAN 스캔면, (PX,PY) Pi 묶음 자리
const POST=[[47,46],[-107,-46],[47,-46],[-107,46]];                // 나사 조이는 순서(대각선)
const HOLE=[[39,-24.5],[39,24.5],[-19,-24.5],[-19,24.5]];          // Pi 고정 구멍(58x49)
const tube=(c,n,pts,r)=>{const m=c.P(n);m.geometry.dispose();m.geometry=new c.T.TubeGeometry(new c.T.CatmullRomCurve3(pts.map(p=>new c.T.Vector3(...p)),false,'catmullrom',.4),70,r,10);};
/* 선의 길. u: 꽂힌 정도 0~1, up: 라이다 선이 위로 솟은 정도 */
const pathE=u=>{const x=-135-34*(1-u);return [[22,63,-34],[20,67,-42],[4,82,-40],[-40,88,-36],[-95,88,-30],[-134,92,-12],[x-36,104,10],[x-38,118,18],[x-26,123,19]];};
const pathL=(u,up=0)=>{const x=-135-34*(1-u);return [[-8,113,-40],[-30,113,-41],[-62,113+42*up,-41],[-90,113+46*up,-40],[-122,113+14*up,-38],[x-30,114,-26],[x-36,120,-6],[x-26,123,1]];};
const pathP=u=>{const z=46+16*(1-u);return [[-60,54,34],[-48,58,36],[-44,68,22],[-70,74,12],[-92,70,24],[-80,66,38],[-62,76,44],[-58,96,z+14],[-59,112,z+16],[-59.3,118.5,z+10]];};
const cables=(c,e,l,p,up)=>{tube(c,'cE',pathE(e),1.9);tube(c,'cL',pathL(l,up),1.9);tube(c,'cP',pathP(p),2.1);c.move('plE',-34*(1-e),0,0);c.move('plL',-34*(1-l),0,0);c.move('plP',0,0,16*(1-p));};
const BAD=t=>{const k=t%9;return k<4.5||k>8.5;};                          // 7단계: 걸려 있는 때
const CAB=['cE','cL','cP','plE','plL','plP'],BOT=['floor','low','wh','pA','pB','nut'],UP=['deck','line','lid','pi','pads','ties','ada'];
GUIDE.add({id:'assembly',title:'2층 조립: 라이다와 Pi 얹기',guide:'하드웨어 안내서 6A장',
cam:[150,260,330,-25,70,0],
base:[...BOT,...UP,'scr',...CAB],
build(c){
  const K=GUIDE.kit(c),b=(g,w,h,d,col,x,y,z,o)=>c.box(w,h,d,col,[x,y+h/2,z],{parent:g,...o});c.K=K;
  c.box(900,4,900,0xe9e3d6,[0,-2,0],{name:'floor',rough:1});
  /* 아래층 */
  const low=c.group('low');K.plate(low,47);b(low,26,18,20,0xb9c0c6,-119,15,0,{metal:.4});c.cyl(12.5,11,0xeeeeea,[-122,12.5,0],{parent:low,axis:'z'});
  const at=(x,y,z,ry=0)=>c.group(undefined,[x,y,z],{parent:low,rot:[0,ry,0]});
  for(const q of [-1,1]){K.motor(at(0,0,q*40.5));const w=c.group('wh',[0,32.5,q*62.5]);K.wheel(w);}
  K.battery(at(-37,24,0));const es=at(22,47,0,PI/2);K.esp(es);for(const z of [-9,9])b(es,4,2.4,3.4,0xf4f6f7,17,14.7,z);      // EN, BOOT 버튼
  K.tb(at(-33,47,32));K.xl(at(-45,47,-29));K.dfr(at(-84,47,30));K.sw(at(-122,47,-34));
  const jk=at(-121,47,34);b(jk,24,12,15,0x24272b,0,0,0);c.cyl(4.6,5,0xc8ccd2,[-13,6,0],{parent:jk,axis:'x',metal:.6});b(low,16,3,21,0x1d5fc4,-18,47,0);
  for(const [x,z] of [[-100,2],[-88,-20],[-88,-40]]){b(low,20,9,18,0x8d939b,x,47,z);for(let i=0;i<4;i++)b(low,3.2,2.4,9,0xf26b1d,x-7.5+i*5,56,z);}
  b(low,30,4,40,0xe0cb98,68,47,0);b(low,37,30,40,0xf0ddb0,101.5,47,0,{rough:.9});for(const z of [-8,8])b(low,.8,30,5,0xc0641f,120,47,z,{metal:.5});
  c.wire([[-74,36,4],[-84,44,10],[-96,62,24],[-100,64,18]],1.7,0xd5261f,{name:'red'});const rt=c.group('redEnd',[-100,64,18]);c.cyl(2.5,9,0xf2d23c,[0,0,-3],{parent:rt,axis:'z'});
  /* 기둥: 30mm 두 개 + 너트 */
  POST.forEach(([x,z])=>{const A=c.group('pA',[x,47,z]),B=c.group('pB',[x,77,z]);for(const g of [A,B]){c.cyl(3.3,29.6,0xcaa640,[0,15,0],{parent:g,metal:.6,seg:6});c.cyl(1.5,6,0xb58f2e,[0,-3,0],{parent:g,metal:.6,seg:12});}c.cyl(3.4,2.4,0xc9ced3,[x,42.7,z],{name:'nut',metal:.7,seg:6});});
  /* 위층: deck을 움직이면 얹힌 것도 같이 움직임 */
  const dk=c.group('deck');K.plate(dk,TOP);
  b(c.group('line',[0,0,0],{parent:dk}),5,.3,98,0x2f6fd0,0,TOP,0,{rough:1});
  const li=c.group('lid',[0,TOP,0],{parent:dk});b(li,48,1,48,0xf4f6f7,0,0,0,{rough:1});b(li,55.6,23.1,55.6,0x34393f,0,1,0);
  c.cyl(27,15.6,0x1d1f23,[0,31.9,0],{parent:li,seg:44,rough:.3});c.cyl(27.3,4,0xa3262b,[0,30.8,0],{parent:li,seg:44,rough:.3});c.cyl(27,2.6,0x24282d,[0,41,0],{parent:li,r2:22,seg:44});
  c.prism([[17,0],[6,-6.5],[6,6.5]],.5,0xffffff,[0,42.4,0],{parent:li});c.text('RPLIDAR',20,5,[-6,42.6,0],{parent:li,rot:[0,-PI/2,0]});
  c.cyl(3,7,0x15181b,[-30,7,0],{parent:li,axis:'x'});c.wire([[-33,7,0],[-39,6,-2],[-41,4,-14],[-40,3.5,-30],[-32,3.5,-40],[-22,3.5,-41],[-10,3.5,-40]],1.7,0x15181b,{parent:li});
  const ad=c.group('ada',[0,TOP,-40],{parent:dk});b(ad,24,1.6,14,0x1d5fc4,2,2,0);b(ad,7,3,8,0xcfd5da,-8,3.6,0,{metal:.6});b(ad,5,5,9,0xf4f4f1,12,3.6,0);
  HOLE.forEach(([x,z])=>b(dk,10,5,10,0xf6f2e6,PX+x,TOP,z,{name:'pads',rough:1}));
  const pi=c.group('pi',[PX,PY,0],{parent:dk});K.pi(pi);HOLE.forEach(([x,z])=>c.cyl(3,.3,0xd8b23a,[x,5.7,z],{parent:pi,metal:.6}));
  HOLE.forEach(([x,z])=>{const s=Math.sign(z),X=PX+x;c.wire([[X,104.5,z],[X,111,z],[X,118.6,z],[X,119.6,z+s*4],[X,117,z+s*8],[X,110,z+s*8.6],[X,104.5,z+s*7],[X,103.6,z+s*3],[X,104.5,z]],1.1,0xfdfdfb,{name:'ties',parent:dk});c.box(4,4,4,0xfdfdfb,[X,112.6,z+s*9.4],{name:'ties',parent:dk});});
  POST.forEach(([x,z],i)=>{const g=c.group('scr',[x,TOP,z]);c.cyl(3,2,0xc9ced3,[0,1,0],{parent:g,metal:.7});c.box(4,.4,.9,0x4a525a,[0,2.05,0],{parent:g});c.box(.9,.4,4,0x4a525a,[0,2.05,0],{parent:g});c.cyl(1.5,6,0xc9ced3,[0,-3,0],{parent:g,metal:.7});});
  /* USB 선과 플러그(다 꽂힌 자리 기준) */
  [['cE',0x2b6cb0],['cL',0x6b3fa0],['cP',0xc2410c]].forEach(([n,k])=>c.wire([[0,0,0],[0,1,0]],1.9,k,{name:n}));
  const plug=(n,x,y,z,k,ax)=>{const g=c.group(n,[x,y,z],{rot:[0,ax==='z'?PI/2:0,0]});c.box(9,4.6,12,0xcfd5da,[-2,0,0],{parent:g,metal:.6});c.box(20,8,15,k,[-16,0,0],{parent:g,rough:.5});};
  plug('plE',-135,123.5,19,0x2b6cb0);plug('plL',-135,123.5,1,0x6b3fa0);const pp=c.group('plP',[-59.3,118.5,30]);c.box(8.4,3,9,0xcfd5da,[0,0,0],{parent:pp,metal:.6});c.box(11,6.5,18,0xc2410c,[0,0,12],{parent:pp,rough:.5});
  c.wire([[-70,60,-4],[-70,76,-2],[-70,80,18],[-70,76,36],[-70,62,38],[-70,60,-4]],1.1,0xfdfdfb,{name:'bind'});
  /* 안내용: 바퀴축 면, 앞 화살표, 나쁜 선 */
  c.box(1,168,172,0x2f6fd0,[0,84,0],{name:'axp',opacity:.22});c.arrow([36,TOP+1.5,0],[80,TOP+1.5,0],0x17864a,{r:2.4,name:'fwd'});
  c.wire([[-4,62,-50],[-8,74,-62],[-20,70,-66],[-38,60,-62],[-52,62,-48]],1.9,0x2b6cb0,{name:'loose'});
  /* 스캔면 */
  const sc=c.group('scan',[0,SCAN,0]);c.cyl(230,.5,0xe02020,[0,0,0],{parent:sc,seg:72,opacity:.13});const rim=new c.T.Mesh(new c.T.TorusGeometry(230,.9,8,90),c.mat(0xe02020,{opacity:.6}));rim.rotation.x=PI/2;sc.add(rim);
  c.box(230,1,1.6,0xe02020,[115,0,0],{parent:c.group('beam',[0,SCAN,0]),opacity:.85});
  const wedge=(n,a,w,r0)=>{const p=[];for(let i=0;i<=8;i++){const t=a-w+2*w*i/8;p.push([230*Math.cos(t),230*Math.sin(t)]);}p.push([r0*Math.cos(a+w),r0*Math.sin(a+w)],[r0*Math.cos(a-w),r0*Math.sin(a-w)]);c.prism(p,1.2,0x2a343c,[0,SCAN-.6,0],{name:n,opacity:.5});};
  wedge('wPi',PI,.25,112);wedge('wC',-PI+.47,.11,84);
  for(const z of [-24,-14,-4,6,16,26])c.sphere(3,0xe02020,[-112,SCAN,z],{name:'fake'});for(const z of [-44,-38])c.sphere(3,0xe02020,[-74+(z+44)*-1.4,SCAN,z],{name:'fakeC'});
  /* 재기 */
  const dim=(n,a,e,k)=>{const m=a.map((v,i)=>(v+e[i])/2);c.arrow(m,a,k,{r:1.7,name:n});c.arrow(m,e,k,{r:1.7,name:n});};
  dim('dH',[46,0,84],[46,SCAN,84],0xb4460a);c.box(96,1.2,1.2,0xe02020,[0,SCAN,84],{name:'dH'});c.box(1.2,1.2,56,0xe02020,[0,SCAN,56],{name:'dH'});
  dim('dL',[74,0,84],[74,107,84],0x1d4f91);dim('dL',[-126,0,84],[-126,107,84],0x1d4f91);for(const x of [74,-126])c.box(1.2,1.2,x>0?36:34,0x1d4f91,[x,107,67],{name:'dL'});
  c.box(5,200,120,0xeed49a,[165,100,0],{name:'wall',rough:.95,opacity:.75});dim('dW',[165,0,84],[165,200,84],0x5b6672);c.box(1.2,1.2,26,0x5b6672,[165,200,72],{name:'dW'});
  c.box(1.4,124,1.4,0x2f6fd0,[0,96,84],{name:'dA'});c.cyl(3,2,0x2f6fd0,[0,32.5,78],{name:'dA',axis:'z'});
},
steps:[
 {title:'위층을 얹기 전에 아래층부터 끝내요',do:['배선과 측정(W0~W9)이 **모두 통과**했는지 봐요. 아래층을 위에서 사진으로 찍어요.','스위치를 끄고, **배터리 빨간 선을 L0에서 빼서** 끝을 테이프로 감아요.','ESP32와 DFR0884에 **USB 선을 미리** 꽂아 둬요.','로커 스위치와 충전 구멍은 손이 바로 닿으면 그대로 둬요. 위층으로 올리려면 **지금** 옮겨요.'],
  warn:'배터리 빨간 선 말고는 레버 커넥터에서 **아무 선도 빼지 않아요.** 스위치 자리를 옮겼으면 전압을 다시 재요(안내서 6A-4의 6번).',
  why:'두 판 사이는 6cm뿐이에요. 위층을 얹으면 드라이버를 세워 넣을 수 없어요. 전기가 살아 있으면 떨어뜨린 나사 하나로 합선될 수 있어요.',
  check:'ESP32의 **EN 버튼**과 **L0 레버**에 옆이나 뒤에서 손이 닿아요. **바퀴를 든 채 하는 모터 시험**을 마쳤어요(모터 전원 선은 2층을 얹으면 손이 안 닿아요).',
  cam:[-75,315,215,-32,48,6],show:['floor','low','wh','red','redEnd','cE','cP','deck'],
  anim(t,c){const k=c.loop(t,8),e=c.ease,o=e(k,.5,1.3)-e(k,7.2,7.9),d=e(k,3.4,4.8)-e(k,6.2,7.2);tube(c,'cE',[[22,63,-34],[16,72,-46],[-20,84,-52],[-60,74,-64],[-104,58,-74],[-140,40,-78]],1.9);
    const tip=[-100-4*o,60+26*o,14+30*o];tube(c,'red',[[-74,36,4],[-84,44,12],[-92,60+10*o,22+12*o],tip],1.7);c.P('redEnd').position.set(...tip);c.P('redEnd').visible=o>.5;c.move('deck',0,150*(1-d),0);c.fade('deck',.25+.5*d);c.show('deck',d>.02);tube(c,'cP',[[-60,54,34],[-50,62,44],[-58,62,62],[-84,50,84],[-104,30,96]],2.1);},
  labels:[{at:[-100,58,4],text:'L0: 빨간 선 빼기',tone:'act',off:[-70,-74]},{at:[31,64,-17],text:'EN·BOOT 버튼',off:[64,-40]},{at:[4,78,-50],text:'USB 2개 미리 꽂기',tone:'act',off:[30,-60]}]},
 {title:'기둥 4개 세우기',do:['육각 기둥(스탠드오프) **2개를 이어** 60mm로 만들어요. 4개 만들어요.','판 구멍에 꽂고 **밑에서 너트**로 조여요.','손으로 돌려 멈춘 뒤 **1/4바퀴만** 더 조여요(제안).'],
  warn:'구멍을 **새로 뚫거나 힘으로 당기지 않아요.** 아크릴은 갈라져요. 두 판에서 같은 자리에 맞는 구멍 4곳을 먼저 찾아요(구멍이 맞는지는 미확인).',
  why:'높이를 60mm로 해야 아래층 부품이 들어가고, 라이다가 바닥에서 약 14cm 높이에 와요.',
  check:'기둥 4개가 똑바로 서 있고 손으로 흔들어도 안 돌아가요. 기둥은 **8개**가 필요하니 먼저 세어 봐요(10개 들이).',
  cam:[185,190,235,-18,62,0],show:['floor','low','wh','pA','pB','nut'],
  anim(t,c){const e=c.ease,k=c.loop(t,8);POST.forEach((p,i)=>{const s=.3*i,j=e(k,.4+s,1.5+s),d=e(k,1.8+s,2.8+s),n=e(k,2.9+s,3.8+s),o=1-e(k,7.2,7.9),A=c.parts.pA[i],B=c.parts.pB[i],N=c.parts.nut[i],h=1-d*o;A.position.y=47+36*h;B.position.y=77+36*h+16*(1-j*o);B.rotation.y=-9*(j*o);N.position.y=42.7-20*(1-n*o);N.rotation.y=9*(n*o);});},
  labels:[{at:[47,92,46],text:'30mm 두 개 = 60mm',tone:'act',off:[20,-70]},{at:[47,44,46],text:'밑에서 너트',off:[70,30]},{at:[-107,92,46],text:'뒤쪽도 2개',off:[-20,-50]}]},
 {title:'라이다: 바퀴축 바로 위, 삼각형이 앞',do:['빈 위층 판을 얹어 보고, **양쪽 바퀴 가운데 위**에 마스킹테이프로 선을 그어요. 판을 내려 책상에서 붙여요.','붙일 자리의 **갈색 보호 종이를 벗겨요.**','라이다 밑에 폼 양면테이프를 붙이고, 가운데를 선에 맞춰 눌러요.','윗면의 **삼각형이 범퍼 쪽(앞)**, 케이블이 뒤로 가게 해요.'],
  warn:'라이다를 나사로 달지 않아요. 나사가 **4mm 넘게** 들어가면 안이 부서져요.',
  why:'로봇은 바퀴축을 가운데로 돌아요. 라이다가 그 위에 있으면 제자리에서 돌 때 같은 자리에서 봐요. 삼각형이 가리키는 쪽이 라이다의 0도예요(제조사 문서).',
  cam:[170,250,265,-14,84,0],show:[...BOT,'deck','line','lid','ada','axp','fwd'],
  anim(t,c){const k=c.loop(t,6),d=c.ease(k,.5,2)-c.ease(k,5,5.8);c.move('lid',0,38*(1-d),0);c.show('ada',d>.98);},
  labels:[{at:[0,60,86],text:'바퀴축',off:[-74,14]},{at:[78,112,0],text:'앞 (범퍼)',tone:'ok',off:[40,44]},{at:'lid',text:'삼각형이 앞으로',tone:'act',off:[40,-66]}],
  quiz:{q:'케이블이 Pi에 걸려서 라이다를 90도 돌려 붙였어요. 괜찮을까요?',a:'괜찮아요. 어느 쪽이 앞인지는 **라이다 방향 맞추기**(런북 2장)에서 재서 프로그램에 적어요. 비스듬하지 않게 90도 단위로 반듯하게만 붙여요. 대신 나중에 돌려 붙이면 그 측정을 다시 해야 해요.'}},
 {title:'Pi: 테이프 없이 띄워서 묶기',do:['폼보드 조각 4개를 **판에** 붙여요. Pi 네 귀퉁이가 올라갈 자리예요.','Pi를 올려요. **USB 구멍이 뒤**를 보고, 라이다와 **약 2cm** 떨어지게 해요(제안).','Pi의 고정 구멍과 판 구멍에 케이블타이를 걸어요. **안 흔들릴 만큼만** 조여요.'],
  warn:'빌린 Pi에는 **테이프를 붙이지 않고, 구멍을 뚫지 않고, 납땜하지 않아요.** 케이블타이가 구멍에 안 들어가면 밀어 넣지 말고 사진을 보내 주세요(들어가는지 미확인).',
  why:'Pi 밑면에는 금속 다리가 나와 있어요. 나사 머리나 벗겨진 선에 닿으면 합선돼요. 2cm는 라이다 케이블이 지나가고, 전원 버튼을 누르고, microSD를 뺄 자리예요.',
  check:'밑에 **공기가 통하고**, 금속이 하나도 안 닿아요. 쿨러와 microSD 위로 케이블타이가 지나가지 않아요.',
  cam:[-30,262,186,-62,108,8],show:['deck','lid','ada','pads','pi','ties'],
  anim(t,c){const e=c.ease,k=c.loop(t,8),o=e(k,7.2,7.9);c.parts.pads.forEach((m,i)=>{const d=e(k,.2+i*.15,.8+i*.15)*(1-o);m.position.y=TOP+2.5+30*(1-d);m.visible=d>.02;});c.move('pi',0,36*(1-e(k,1.5,2.7)*(1-o)),0);c.parts.ties.forEach((m,i)=>m.visible=k>3.1+(i>>1)*.5&&k<7.2);},
  labels:[{at:[PX-19,113,24.5],text:'폼보드 받침',off:[-46,60]},{at:[-38,112,16],text:'약 2cm 띄움',tone:'act',off:[46,66]},{at:[PX+39,118,-32],text:'케이블타이',tone:'ok',off:[16,-62]}]},
 {title:'위층 얹고 나사 4개 조이기',do:['아래층에 꽂아 둔 USB 선 끝을 **뒤쪽과 옆**으로 빼 놓아요.','라이다와 Pi가 붙은 위층을 기둥 위에 얹어요.','나사 4개를 **모두 헐겁게** 먼저 끼워요.','①→②→③→④ **대각선 순서**로 살짝 조여요.'],
  why:'한 나사를 먼저 꽉 조이면 판이 기울어서 나머지 구멍이 안 맞고, 아크릴에 힘이 몰려 갈라져요. 선이 판 사이에 끼면 피복이 벗겨져요.',
  check:'판이 흔들리지 않고, 선이 기둥이나 판에 **끼어 있지 않아요.** 나중에 나사 4개만 풀면 위층을 통째로 들어낼 수 있어요.',
  cam:[70,325,275,-28,76,6],show:[...BOT,...UP,'scr','cE','cP'],
  anim(t,c){const e=c.ease,k=c.loop(t,9),o=e(k,8.2,8.9),d=e(k,.4,2)*(1-o);tube(c,'cE',[[22,63,-34],[16,72,-42],[-40,86,-38],[-95,86,-32],[-140,86,-34],[-182,66,-40]],1.9);tube(c,'cP',[[-60,54,34],[-50,62,40],[-58,74,54],[-66,72,78],[-70,52,98]],2.1);c.move('deck',0,80*(1-d),0);
    c.parts.scr.forEach((m,i)=>{const a=e(k,2+i*.25,2.8+i*.25)*(1-o),b=e(k,3.8+i*.7,4.4+i*.7)*(1-o);m.position.y=TOP+5-5*b+60*(1-a);m.rotation.y=-5*b;m.visible=a>.02;});},
  labels:[{at:[47,112,46],text:'①',tone:'act',off:[26,30]},{at:[-107,112,-46],text:'②',tone:'act',off:[-30,-30]},{at:[47,112,-46],text:'③',tone:'act',off:[30,-30]},{at:[-107,112,46],text:'④',tone:'act',off:[-30,26]}]},
 {title:'USB 3개 꽂고, 바퀴에서 먼 곳에 묶기',do:['스위치를 **끈 채로** 꽂아요. ① 라이다, ② ESP32, ③ 전원(USB-C)은 **맨 나중**이에요.','라이다와 ESP32가 꽂힌 구멍에 마스킹테이프로 **이름**을 적어요.','남는 선은 접어서 **두 판 사이**에 케이블타이로 묶어요.','바퀴를 손으로 두 바퀴씩 돌려서 닿는 선이 없는지 봐요.'],
  warn:'Pi에는 **이 3개만** 꽂아요. ESP32 선은 0.3m라 빠듯해요. 안 닿으면 당기지 말고 쉴드 자리를 옮기거나 더 긴 **데이터용** 선을 써요.',
  why:'로봇이 라이다와 ESP32를 **꽂은 구멍**으로 알아보는 경우가 있어요. 구멍이 바뀌면 프로그램이 엉뚱한 쪽과 말해요. 선이 바퀴에 감기면 USB 구멍이 부러져요.',
  check:'바퀴를 돌려도 **스치는 소리가 없어요.** 살짝 흔들어도 플러그가 안 빠져요.',
  cam:[-300,240,160,-72,82,4],show:[...BOT,...UP,'scr',...CAB,'bind'],
  anim(t,c){const e=c.ease,k=c.loop(t,10),o=1-e(k,9.2,9.9);cables(c,e(k,1.9,2.7)*o,e(k,.6,1.4)*o,e(k,3.2,4)*o,0);c.show('bind',k>4.6&&k<9.2);c.parts.wh.forEach(m=>m.rotation.z=-PI*2*e(k,5.2,8.6));},
  labels:[{at:[-152,124,1],text:'① 라이다',tone:'act',off:[-62,-34]},{at:[-152,124,19],text:'② ESP32',tone:'act',off:[-50,46]},{at:[-59,118,50],text:'③ 전원 (맨 나중)',tone:'act',off:[50,-60]},{at:[0,34,76],text:'바퀴 옆엔 선 없음',tone:'ok',off:[0,46]}]},
 {title:'스캔면에는 아무것도 없어야 해요',do:['빨간 원판이 라이다가 보는 **스캔면**이에요. 라이다 밑면에서 **약 3cm 위**의 얇은 면이에요.','눈을 라이다 높이에 맞추고 한 바퀴 돌며 봐요.','케이블, 케이블타이 꼬리, Pi의 USB 구멍이 모두 **라이다 몸통의 네모난 아랫부분보다 낮게** 눕혀요.'],
  warn:'받침 5mm 위의 Pi는 **여유가 거의 없어요**(계산). 높으면 받침을 얇게 하거나 라이다 밑 테이프를 한 겹 더 붙여요.',
  why:'걸린 물건 뒤쪽은 **아예 안 보여요.** 로봇은 거기에 늘 벽이 있다고 생각해요. 그 쪽에 충전대가 있으면 못 찾아요.',
  check:'라이다 높이에서 볼 때 사방이 트여 있어요.',
  cam:[-210,330,-330,-35,100,0],show:[...BOT,'deck','lid','ada','pi','pads','ties','scr',...CAB,'scan','beam','wPi','wC','fake','fakeC'],
  anim(t,c){const e=c.ease,k=c.loop(t,9),bad=1-e(k,4,5.2)+e(k,8.2,8.9),on=bad>.6;cables(c,1,1,1,bad);c.move('pi',0,13*bad,0);c.parts.pads.forEach(m=>{m.scale.y=1+2.6*bad;m.position.y=TOP+2.5*(1+2.6*bad);});c.show('ties',!on);c.move('plE',0,13*bad,0);c.move('plL',0,13*bad,0);c.move('plP',0,13*bad,0);
    for(const n of ['wPi','wC','fake','fakeC'])c.show(n,on);c.P('beam').rotation.y=-t*2.4;},
  labels:[{at:[-126,SCAN,24],when:BAD,text:'Pi가 높으면: 뒤가 안 보임',tone:'bad',off:[20,-92]},{at:[-78,SCAN+14,-40],when:BAD,text:'솟은 케이블: 가짜 벽',tone:'bad',off:[-56,88]},{at:[150,SCAN,60],when:t=>!BAD(t),text:'사방이 트임',tone:'ok',off:[10,-50]}],
  quiz:{q:'케이블 하나가 스캔면 위로 서 있어요. 로봇은 그것을 무엇으로 볼까요?',a:'바로 옆에 붙어 따라다니는 **벽**으로 봐요. 로봇이 움직여도 늘 같은 자리에 있으니 지도가 망가지고, 그 뒤에 있는 것은 전혀 못 봐요.'}},
 {title:'높이와 가운데, 수평 재기',do:['평평한 바닥에서 **라이다 밑면까지** 재고 **29.8mm**를 더해요. 이것이 스캔 높이예요.','라이다 가운데가 바퀴축에서 **앞뒤, 좌우로 몇 mm** 벗어났는지 재요.','위층 판의 **앞 끝과 뒤 끝** 높이를 재요.','바퀴 밑에 종이를 한 장씩 넣고 당겨 봐요.'],
  table:[['잰 것','정상'],['스캔 높이','**120~150mm** (예상 약 141mm)'],['라이다 가운데와 바퀴축','0mm. 아니면 값을 적어요'],['앞 끝과 뒤 끝 높이 차이','**4mm 안** (제안)'],['바퀴 밑 종이','양쪽 다 비슷하게 눌려 있어요']],
  why:'충전대 높이는 **200mm**예요. 라이다가 그보다 낮고 수평이어야 충전대를 봐요. 1도만 기울어도 1m 앞에서는 1.7cm 높이가 달라져요. 한쪽 바퀴가 떠 있으면 미끄러져서 비뚤게 가요.',
  check:'값 4개를 안내서 8장 표(21번, 36~38번)에 적었어요. 배터리로 Pi를 켜기 전에 안내서 6A-5의 마지막 줄을 봐요. 그다음은 **라이다 방향 맞추기**예요.',
  cam:[26,190,480,14,78,0],show:[...BOT,'deck','line','lid','ada','pi','pads','ties','scr',...CAB,'dH','dL','dA','wall','dW'],
  anim(t,c){cables(c,1,1,1,0);const k=c.loop(t,7.5),g=(n,a,h)=>c.K.glow(n,.8*c.K.bump(k,a,a+1.9,.3),h);g('dH',.3,0xe8680f);g('dA',2.6,0x2f8cff);g('dL',4.9,0x2f8cff);},
  labels:[{at:[46,96,84],text:'약 141mm',tone:'act',off:[46,-96]},{at:[165,150,84],text:'충전대 200mm',off:[-20,-84]},{at:[0,150,84],text:'바퀴축 위',off:[-50,-44]},{at:[-126,60,84],text:'앞뒤 높이 같게',off:[16,86]}],
  quiz:{q:'재 보니 라이다가 바퀴축보다 1cm 앞에 붙었어요. 떼어야 할까요?',a:'안 떼도 돼요. **몇 mm 앞인지** 알려 주면 프로그램 설정에 적어서 맞춰요. 떼었다 붙이면 방향도 다시 재야 해요.'}}
]});
}
