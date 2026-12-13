/* 전원 선 재기(배터리를 잇기 전). 로봇 모형은 39_layout.js를 그대로 씀. 근거: 12/13에 다시 꽂은 전원 선 11가닥(README 4-2 표), README 4-3 멀티미터. */
{
const PI=Math.PI,H=47,D=4.2,M=.9,lay=GUIDE.chapters.find(c=>c.id==='layout');
const geo=(c,n,pts,r=.8)=>{const m=c.P(n);m.geometry.dispose();m.geometry=new c.T.TubeGeometry(new c.T.CatmullRomCurve3(pts.map(p=>Array.isArray(p)?new c.T.Vector3(...p):p),false,'catmullrom',.5),44,r,8);};
const probe=(c,n,p,rot,end)=>{const V=c.T.Vector3,g=c.P(n);g.position.set(...p);g.rotation.set(...rot);g.updateMatrix();geo(c,n+'w',[new V(0,44,0).applyMatrix4(g.matrix),new V(0,54,0).applyMatrix4(g.matrix),...end]);};
const BODY=['plate','und','xl','dfr','lev','sw','rock','jack','fuse'],WI=['f1','f2','jp','s1','s2','xp','dp','jm','dm','lk','xm'],MT=['meter','slide','dial','prR','prB','prRw','prBw'];
/* 재는 점: [빨간 침, 검은 침, 화면, 이름, 진하게 보일 선, 스위치 켬] */
const PT=c=>({L0:c.hole('L0',1),L1:c.hole('L1',2),L2:c.hole('L2',2),L3:c.hole('L3',1),L4:c.hole('L4',0),Jp:[-106.5,H+29.6,20],Jm:[-106.5,H+29.6,14],Xp:[-63,H+15.2,-6.3],Xm:[-63,H+15.2,-11.7]});
const A=[['L0','L1','l0','① L0–L1: 0 근처',['f1','f2']],['L2','L1','l1','② 스위치 O: "1"',['s1','s2']],['L2','L1','l0','③ 스위치 I: 0 근처',['s1','s2'],1],['L4','L3','l0','④ L3–L4: 0 근처',['lk']],['Jp','L1','l0','⑤ ⊕ 나사–L1: 0 근처',['jp']],['Jm','L3','l0','⑥ ⊖ 나사–L3: 0 근처',['jm']],['Xp','L2','l0','⑦ 아래 나사–L2: 0 근처',['xp']],['Xm','L4','l0','⑧ 위 나사–L4: 0 근처',['xm']]];
const Z=[['L3','L1','l1','⑨ L1–L3: 0 근처가 아님',['f2','jp','s1','jm','dm','lk']],['L3','L2','la','⑩ L2–L3: 0 근처가 아님',['s2','xp','dp','jm','dm','lk']]];
const run=(list)=>(t,c)=>{const n=list.length,u=c.loop(t,n*D),i=Math.floor(u/D),e=c.ease(u-i*D,0,M),P=PT(c),a=list[(i+n-1)%n],w=list[i],h=16*Math.sin(PI*e),f=j=>P[a[j]].map((v,k)=>c.lerp(v,P[w[j]][k],e)+(k===1?h:0)),on=u-i*D>M+.1;
  c.P('rock').rotation.y=w[5]?.2:-.2;WI.forEach(k=>c.fade(k,w[4].includes(k)?1:.12));['l0','l1','la'].forEach(k=>c.show(k,on&&k===w[2]));
  probe(c,'prR',f(0),[.5,0,-.62],[[-34,104,-6],[-8,78,-4],[2,H+10,8]]);probe(c,'prB',f(1),[.25,0,.55],[[-158,74,30],[-120,H+6,72],[-60,H+4,84],[-6,H+8,64]]);};
const tags=list=>list.map((w,q)=>({at:[12,H+14,18],text:w[3],tone:w[2]==='l0'?'ok':'act',off:[0,-58],when:t=>{const u=t%(list.length*D);return Math.floor(u/D)===q&&u-q*D>M+.1;}}));
GUIDE.add({id:'powercheck',title:'전원 선 재기 (배터리 잇기 전)',guide:'README 4장',
cam:[-124,252,164,-54,48,10],
base:[...BODY,...WI,...MT],
build(c){
  lay.build(c);
  /* 멀티미터 SMG M300 (모양은 단순화) */
  const me=c.group('meter',[14,H+2,38],{rot:[0,-.42,0]});me.scale.setScalar(1.3);c.box(32,7,44,0x343a40,[0,3.5,0],{parent:me});c.box(26,.3,11,0xc3cdb4,[0,7.1,-14],{parent:me});
  for(const [n,s,w,x] of [['l1','1',6,-9],['l0','0.003',18,2],['la','?',6,3]])c.text(s,w,8.8,[x,7.4,-14],{parent:me,name:n,color:'#14181b'});
  c.box(27,.3,3.4,0x14181b,[0,7.1,-2],{parent:me});['V~','V=','A=','Ω'].forEach((s,i)=>c.text(s,5,3.6,[-9.6+i*6.4,7.2,-6.4],{parent:me,color:s==='Ω'?'#ffd166':'#dfe5e9'}));c.box(4,1.6,3,0xffd166,[9.6,7.7,-2],{parent:me,name:'slide'});
  [['2',45],['20',90],['200',135],['500',180],['OFF',-90]].forEach(([s,a])=>{const r=a*PI/180;c.text(s,5,3.6,[Math.sin(r)*10.4,7.2,10.5-Math.cos(r)*9.4],{parent:me,color:s==='2'?'#ffd166':'#dfe5e9'});});
  const di=c.group('dial',[0,7,10.5],{parent:me,rot:[0,-PI/4,0]});c.cyl(6.4,2.2,0x1b1f23,[0,1.1,0],{parent:di});c.box(1.3,.5,5.4,0xffd166,[0,2.4,-3.4],{parent:di});
  for(const [n,k] of [['prR',0xc8372d],['prB',0x23272b]]){const g=c.group(n);c.cyl(.3,6,0xd5dade,[0,3,0],{parent:g,r2:.9,metal:.8});c.cyl(.9,8,0xd5dade,[0,10,0],{parent:g,metal:.8});c.cyl(2.6,30,k,[0,29,0],{parent:g});c.cyl(3.6,1.6,k,[0,14.5,0],{parent:g});c.wire([[0,0,0],[0,1,0]],.8,k,{name:n+'w'});}
  /* 1장: 빈 구멍 크게 */
  const z=c.group('zoom',[0,0,0]),Bx=(w,h,d,k,x,y,q,o)=>c.box(w,h,d,k,[x,y+h/2,q],{parent:z,...o});Bx(27,38,52,0x9aa2aa,0,0,0,{rough:.6});Bx(11,1,48,0x7f878e,8,37.6,0);c.box(400,3,300,0xd9c3a0,[0,-1.6,0],{parent:z,rough:.95});
  for(let m=0;m<4;m++){const q=(m-1.5)*10.6;c.cyl(4.3,1,0x15181b,[8,38.3,q],{parent:z});c.cyl(2.6,1.1,0xc9a24c,[8,38.4,q],{parent:z,metal:.6});if(m!==1)c.wire([[8,36,q],[8,52,q],[14+m*4,74,q-6],[34,96,q-14]],2.4,0xd5261f,{parent:z});const l=c.group(m===1?'lever':undefined,[-13.5,12,q],{parent:z});c.box(4,24,7.4,0xf26b1d,[-1,12,0],{parent:l});}
},
steps:[
 {title:'침은 빈 구멍 속 쇠에',do:['배터리 두 선이 **따로따로 감겨 있는지** 먼저 봐요. 충전기도 안 꽂아요.','멀티미터는 **Ω**, 다이얼 **2**예요. 침끼리 맞대서 0.003쯤 나오는지 봐요.','커넥터의 **빈 구멍** 안에 침을 넣어 속의 **쇠**에 대요.','잘 안 닿으면 그 구멍의 **주황 레버를 올리고** 넣은 다음, 레버를 내려요. 침이 물려서 손이 편해요.'],
  why:'한 커넥터의 구멍 네 개는 속에서 **모두 이어져** 있어요. 그래서 빈 구멍에 대도 꽂힌 선을 재는 것과 같아요.',
  warn:'회색 플라스틱에 대면 항상 "1"이 나와요. 꼭 쇠에 대요.',
  check:'침을 같은 커넥터의 빈 구멍 두 곳에 대면 0 근처가 나와요(L4는 빈 구멍이 두 개예요).',
  cam:[-92,104,92,4,36,-2],show:['zoom','lever','prR'],
  anim(t,c){const k=c.loop(t,6),a=c.ease(k,.4,1.2)-c.ease(k,3,3.7),p=c.ease(k,1.5,2.5)-c.ease(k,5.2,5.9),g=c.P('prR');c.P('lever').rotation.z=1.25*a;g.scale.setScalar(1.5);g.position.set(8,38+34*(1-p),-5.3);g.rotation.set(.2,0,-.3);},
  labels:[{at:[8,39,-5.3],text:'빈 구멍 속 쇠',tone:'act',off:[96,30]},{at:[-15,28,-5.3],text:'레버 올리기',tone:'act',off:[-50,40]}]},
 {title:'①~⑧: 이어져 있어야 하는 곳',do:['그림이 ①부터 ⑧까지 차례로 **침을 댈 곳**과 그 선을 보여 줘요.','**③번만 스위치를 켜고(I)** 재요. 끝나면 바로 **O(끔)**로 돌려요.','나머지는 모두 스위치를 **끈 채** 재요.'],
  table:[['','재는 곳','정상'],['①','L0 – L1','**0 근처**'],['②','L1 – L2, 스위치 **O**','**"1"**'],['③','L1 – L2, 스위치 **I**','**0 근처**'],['④','L3 – L4','**0 근처**'],['⑤','충전 구멍 **⊕** 나사 – L1','**0 근처**'],['⑥','충전 구멍 **⊖** 나사 – L3','**0 근처**'],['⑦','XL4016 IN **아래** 나사 – L2','**0 근처**'],['⑧','XL4016 IN **위** 나사 – L4','**0 근처**']],
  why:'선이 겉으로는 꽂혀 보여도 덜 물려 있을 수 있어요. 12/10에도 L3–L4 짧은 선이 덜 물려서 값이 끊겼어요.',
  check:'②만 "1"이고 나머지 일곱 개는 0 근처예요. 다르면 그 선을 빼서 다시 꽂고 재요.',
  anim:run(A),labels:tags(A),
  quiz:{q:'②에서 "1"이 나오는 게 왜 정상인가요?',a:'스위치가 꺼져서 L1과 L2 사이가 **끊어져** 있기 때문이에요. 꺼도 0 근처가 나오면 스위치가 전기를 못 끊는 거라 위험해요.'}},
 {title:'⑨⑩: 이어지면 안 되는 곳',do:['스위치가 **O(끔)**인지 먼저 봐요.','**L1–L3**, **L2–L3**를 재요. 둘 다 **+와 −** 사이예요.','숫자가 바로 안 멈추면 5초쯤 기다렸다가 봐요.'],
  table:[['','재는 곳','정상','멈춰야 할 때'],['⑨','L1 – L3','**"1"**이나 큰 값','0 근처에 머묾'],['⑩','L2 – L3','"1"이나 **점점 커지는 숫자**','0 근처에 머묾']],
  why:'여기가 0 근처면 배터리를 잇는 순간 +와 −가 바로 이어져 큰 전류가 흘러요. 퓨즈가 끊어지고, 선이 뜨거워질 수 있어요. ⑩은 두 전원 속 콘덴서가 차면서 숫자가 커질 수 있어요.',
  warn:'0 근처에 **계속 머물면** 여기서 멈추고 알려 주세요. 배터리도 충전기도 꽂지 않아요.',
  check:'둘 다 0 근처가 아니에요. 이제 충전기로 +와 −를 확인할 차례예요.',
  anim:run(Z),labels:tags(Z)}
]});
}
