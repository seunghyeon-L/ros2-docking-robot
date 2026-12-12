/* 작업 3D 안내 엔진 (three.js r128, 전역 THREE). 장면은 chapters/*.js에서 GUIDE.add({...})로 등록한다.
   만드는 법은 README.md. 좌표: y가 위, 단위는 장마다 자유(보통 mm). */
(function(){
'use strict';
const $=id=>document.getElementById(id);
const chapters=[];
let cur=null,si=0,built={},t0=0,paused=false,pausedAt=0,camFrom=null,camTo=null,camT=1,errs=[];
let renderer,camera,controls,hasGL=false,last=0;
const stage=$('stage'),labelsEl=$('labels'),leads=$('leads');
const ease=(t,a,b)=>{if(b<=a)return t>=b?1:0;const x=Math.min(1,Math.max(0,(t-a)/(b-a)));return x*x*(3-2*x);};
const lerp=(a,b,k)=>a+(b-a)*k;
const loop=(t,d)=>((t%d)+d)%d;

function makeCtx(){
  const root=new THREE.Group(),parts={},T=THREE;
  function mat(color,o={}){return new T.MeshStandardMaterial({color:new T.Color(color).convertSRGBToLinear(),roughness:o.rough??(o.metal?.35:.65),metalness:o.metal??0.02,transparent:(o.opacity??1)<1,opacity:o.opacity??1,side:o.double?T.DoubleSide:T.FrontSide,emissive:o.emissive??0x000000,envMapIntensity:o.metal?1:.4});}
  function reg(obj,o){const par=typeof o.parent==='string'?parts[o.parent][0]:(o.parent||root);if(o.rot)obj.rotation.set(...o.rot);par.add(obj);if(o.name){(parts[o.name]=parts[o.name]||[]).push(obj);}return obj;}
  const c={T,root,parts,ease,lerp,loop,mat,
    /* 빈 묶음: 안에 여러 조각을 넣고 한꺼번에 움직일 때 */
    group(name,pos=[0,0,0],o={}){const g=new T.Group();g.position.set(...pos);return reg(g,{...o,name});},
    box(w,h,d,color,pos,o={}){const m=new T.Mesh(new T.BoxGeometry(w,h,d),mat(color,o));m.position.set(...pos);return reg(m,o);},
    /* axis: 'y'(기본) 'x' 'z', r2: 위쪽 반지름(원뿔) */
    cyl(r,h,color,pos,o={}){const g=new T.CylinderGeometry(o.r2??r,r,h,o.seg||28);if(o.axis==='x')g.rotateZ(-Math.PI/2);if(o.axis==='z')g.rotateX(Math.PI/2);const m=new T.Mesh(g,mat(color,o));m.position.set(...pos);return reg(m,o);},
    sphere(r,color,pos,o={}){const m=new T.Mesh(new T.SphereGeometry(r,28,20),mat(color,o));m.position.set(...pos);if(o.scale)m.scale.set(...o.scale);return reg(m,o);},
    /* 전선: 점을 부드럽게 잇는 관 */
    wire(points,r,color,o={}){const cv=new T.CatmullRomCurve3(points.map(p=>new T.Vector3(...p)),false,'catmullrom',o.tension??.35);const m=new T.Mesh(new T.TubeGeometry(cv,o.seg||Math.max(16,points.length*14),r,10),mat(color,o));m.userData.curve=cv;return reg(m,o);},
    /* 회전체: [[반지름,y],...] (납 원뿔 모양 등) */
    lathe(profile,color,pos,o={}){const m=new T.Mesh(new T.LatheGeometry(profile.map(p=>new T.Vector2(p[0],p[1])),36),mat(color,{double:true,...o}));m.position.set(...pos);return reg(m,o);},
    /* 평면 도형(위에서 본 [x,z] 점들)을 높이 h로 세움. 바닥이 y=pos[1] */
    prism(pts,h,color,pos,o={}){const s=new T.Shape(pts.map(p=>new T.Vector2(p[0],-p[1])));(o.holes||[]).forEach(H=>{const p=new T.Path();p.absarc(H[0],-H[1],H[2],0,Math.PI*2,true);s.holes.push(p);});const g=new T.ExtrudeGeometry(s,{depth:h,bevelEnabled:false,curveSegments:20});g.rotateX(-Math.PI/2);const m=new T.Mesh(g,mat(color,o));m.position.set(...pos);return reg(m,o);},
    /* 글자 판: 보드 인쇄, 이름표. 기본은 위를 봄(flat). face:'front'면 +z를 봄 */
    text(str,w,h,pos,o={}){const cv=document.createElement('canvas');const k=Math.min(1024,Math.max(128,Math.round(256*w/h)));cv.width=k;cv.height=Math.round(k*h/w);const g=cv.getContext('2d');if(o.bg){g.fillStyle=o.bg;g.fillRect(0,0,cv.width,cv.height);}g.fillStyle=o.color||'#ffffff';g.textAlign='center';g.textBaseline='middle';let fs=cv.height*.8;g.font=`700 ${fs}px "Malgun Gothic","Apple SD Gothic Neo",sans-serif`;const tw=g.measureText(str).width;if(tw>cv.width*.94){fs*=cv.width*.94/tw;g.font=`700 ${fs}px "Malgun Gothic","Apple SD Gothic Neo",sans-serif`;}g.fillText(str,cv.width/2,cv.height*.54);const tx=new T.CanvasTexture(cv);tx.encoding=T.sRGBEncoding;tx.anisotropy=4;const m=new T.Mesh(new T.PlaneGeometry(w,h),new T.MeshBasicMaterial({map:tx,toneMapped:false,transparent:true,side:T.DoubleSide,depthWrite:false}));if(o.face!=='front')m.rotation.x=-Math.PI/2;const g2=new T.Group();g2.add(m);g2.position.set(...pos);return reg(g2,o);},
    /* 화살표 from -> to */
    arrow(from,to,color,o={}){const a=new T.Vector3(...from),b=new T.Vector3(...to),d=b.clone().sub(a),L=d.length(),r=o.r||L*.035,g=new T.Group(),hl=Math.min(L*.35,r*6);const s=new T.Mesh(new T.CylinderGeometry(r,r,L-hl,16),mat(color,{rough:.8,...o}));s.position.y=(L-hl)/2;const h=new T.Mesh(new T.ConeGeometry(r*2.6,hl,20),mat(color,{rough:.8,...o}));h.position.y=L-hl/2;g.add(s,h);g.position.copy(a);g.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),d.normalize());return reg(g,{...o,rot:undefined});},
    /* 전선을 따라 흐르는 점(전류·신호). 반환값.set(t)를 anim에서 부름 */
    flow(wireName,color,o={}){const n=o.n||5,r=o.r||1.2,g=new T.Group(),ms=[];for(let i=0;i<n;i++){const m=new T.Mesh(new T.SphereGeometry(r,14,10),new T.MeshBasicMaterial({color:new T.Color(color).convertSRGBToLinear(),toneMapped:false}));g.add(m);ms.push(m);}reg(g,o);const curves=(Array.isArray(wireName)?wireName:[wireName]).flatMap(w=>parts[w].map(p=>p.userData.curve));const L=curves.map(c=>c.getLength()),tot=L.reduce((a,b)=>a+b,0);g.userData.set=(t,speed=.25)=>ms.forEach((m,i)=>{let s=(((t*speed+i/n)%1)+1)%1*tot,k=0;while(k<L.length-1&&s>L[k]){s-=L[k];k++;}m.position.copy(curves[k].getPointAt(Math.min(1,s/L[k])));});g.userData.set(0);return g;},
    P:name=>{const p=parts[name];if(!p)throw new Error('없는 부품 이름: '+name);return p[0];},
    move(name,dx,dy,dz){(parts[name]||[]).forEach(m=>{const h=m.userData.home;m.position.set(h.p.x+dx,h.p.y+dy,h.p.z+dz);});},
    show(name,on){(parts[name]||[]).forEach(m=>m.visible=!!on);},
    fade(name,k){(parts[name]||[]).forEach(m=>m.traverse(q=>{if(q.material){q.material.transparent=true;q.material.opacity=(q.userData.op??1)*k;}}));}
  };
  return c;
}
let envTex=null;
/* 금속이 은색으로 보이려면 비칠 것이 있어야 함: 밝은 방을 만들어 반사용으로 구움 */
function env(){if(envTex)return envTex;const r=new THREE.Scene(),b=(w,h,d,x,y,z,c,i)=>{const m=new THREE.Mesh(new THREE.BoxGeometry(w,h,d),new THREE.MeshBasicMaterial({color:new THREE.Color(c).multiplyScalar(i),side:THREE.DoubleSide}));m.position.set(x,y,z);r.add(m);};
  b(20,12,20,0,3,0,0xb9c2c9,.75);b(9,.2,9,0,8.6,0,0xffffff,5);b(.2,5,7,-9.6,3,0,0xffffff,2.6);b(7,5,.2,2,3,9.6,0xffffff,2);b(20,.2,20,0,-2.8,0,0x6d757c,.7);
  const g=new THREE.PMREMGenerator(renderer);envTex=g.fromScene(r,.03).texture;g.dispose();return envTex;}
function build(ch){
  if(built[ch.id])return built[ch.id];
  const scene=new THREE.Scene();
  if(hasGL)scene.environment=env();
  scene.add(new THREE.HemisphereLight(0xffffff,0x8a949c,.35));
  const k=new THREE.DirectionalLight(0xffffff,.65);k.position.set(.5,1,.7);scene.add(k);
  const f=new THREE.DirectionalLight(0xffffff,.2);f.position.set(-.7,.3,-.6);scene.add(f);
  const ctx=makeCtx();scene.add(ctx.root);ch.build(ctx);
  ctx.root.traverse(o=>{if(o.material)o.userData.op=o.material.opacity;});
  Object.values(ctx.parts).flat().forEach(m=>m.userData.home={p:m.position.clone(),q:m.quaternion.clone(),s:m.scale.clone()});
  return built[ch.id]={scene,ctx};
}
const names=(ch,ctx)=>Object.keys(ctx.parts);
function applyStep(ch,st,ctx){
  const all=names(ch,ctx),vis=new Set(st.show||ch.base||all);(st.add||[]).forEach(n=>vis.add(n));(st.hide||[]).forEach(n=>vis.delete(n));
  const dim=new Set(st.dim||[]),hi=new Set(st.hi||[]);
  all.forEach(n=>ctx.parts[n].forEach(m=>{const h=m.userData.home;m.position.copy(h.p);m.quaternion.copy(h.q);m.scale.copy(h.s);m.visible=vis.has(n);
    m.traverse(q=>{if(q.material){const o=(q.userData.op??1)*(dim.has(n)?.16:1);q.material.opacity=o;q.material.transparent=o<1||!!q.material.map;if(q.material.emissive)q.material.emissive.setHex(0);}});}));
  ctx._hi=[...hi];
}
function camFor(st,ch){const c=st.cam||ch.cam;const p=new THREE.Vector3(c[0],c[1],c[2]),g=new THREE.Vector3(c[3]||0,c[4]||0,c[5]||0);const asp=stage.clientWidth/Math.max(1,stage.clientHeight);const k=asp<1.35?Math.min(1.9,1.35/asp):1;return {p:g.clone().add(p.sub(g).multiplyScalar(k)),g};}
function go(id,i,jump){
  const ch=chapters.find(c=>c.id===id)||chapters[0];cur=ch;si=Math.max(0,Math.min(ch.steps.length-1,i|0));
  const st=ch.steps[si];$('pick').value=ch.id;renderText(ch,st);
  try{history.replaceState(null,'','#'+ch.id+'-'+(si+1));}catch(e){}
  t0=performance.now();paused=false;$('pause').textContent='움직임 멈추기';$('pause').hidden=!st.anim;
  if(!hasGL)return;
  const {ctx,scene}=build(ch);applyStep(ch,st,ctx);
  const to=camFor(st,ch);const d=to.p.distanceTo(to.g);camera.near=d/60;camera.far=d*30;camera.updateProjectionMatrix();controls.minDistance=d*.2;controls.maxDistance=d*3;
  if(jump||!camTo||build.lastCh!==ch.id){camera.position.copy(to.p);controls.target.copy(to.g);controls.update();camT=1;}else{camFrom={p:camera.position.clone(),g:controls.target.clone()};camT=0;}
  camTo=to;build.lastCh=ch.id;makeLabels(st);scene.visible=true;
}
const esc=s=>String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;');
const rich=s=>esc(s).replace(/\*\*(.+?)\*\*/g,'<b>$1</b>').replace(/`(.+?)`/g,'<code>$1</code>');
function renderText(ch,st){
  let h=`<div id="count">${si+1} / ${ch.steps.length}${ch.guide?' · '+esc(ch.guide):''}</div><h1>${rich(st.title)}</h1>`;
  if(st.do&&st.do.length===1)h+=`<p class="one">${rich(st.do[0])}</p>`;else if(st.do)h+='<ol>'+st.do.map(x=>`<li>${rich(x)}</li>`).join('')+'</ol>';
  if(st.table)h+='<div class="tw"><table><tr>'+st.table[0].map(x=>`<th>${rich(x)}</th>`).join('')+'</tr>'+st.table.slice(1).map(r=>'<tr>'+r.map(x=>`<td>${rich(x)}</td>`).join('')+'</tr>').join('')+'</table></div>';
  if(st.warn)h+=`<div class="note warn"><b>조심</b>${rich(st.warn)}</div>`;
  if(st.why)h+=`<div class="note why"><b>왜 이렇게 하나요</b>${rich(st.why)}</div>`;
  if(st.check)h+=`<div class="note check"><b>이러면 다음으로</b>${rich(st.check)}</div>`;
  if(st.quiz)h+=`<details><summary>${rich(st.quiz.q)}</summary><p>${rich(st.quiz.a)}</p></details>`;
  $('text').innerHTML=h;$('text').scrollTop=0;
  const ci=chapters.indexOf(ch);$('prev').disabled=ci===0&&si===0;
  const end=si===ch.steps.length-1;$('next').disabled=end&&ci===chapters.length-1;
  $('next').textContent=!end?'다음':(ci<chapters.length-1?'다음 작업: '+chapters[ci+1].title:'끝');
}
let lbs=[];
function makeLabels(st){labelsEl.innerHTML='';leads.innerHTML='';lbs=(st.labels||[]).map(l=>{const d=document.createElement('div');d.className='lb'+(l.tone?' '+l.tone:'');d.textContent=l.text;labelsEl.appendChild(d);const ln=document.createElementNS('http://www.w3.org/2000/svg','line');ln.setAttribute('stroke','currentColor');ln.setAttribute('stroke-width','1.5');ln.setAttribute('opacity','.55');leads.appendChild(ln);return {...l,d,ln};});}
const v=()=>new THREE.Vector3();
function placeLabels(ctx){
  const W=stage.clientWidth,H=stage.clientHeight;
  lbs.forEach(l=>{const p=v();if(typeof l.at==='string'){const m=ctx.P(l.at);new THREE.Box3().setFromObject(m).getCenter(p);}else p.set(...l.at);p.project(camera);
    const x=(p.x+1)/2*W,y=(1-p.y)/2*H,o=l.off||[0,-34],w=l.d.offsetWidth/2+4,h=l.d.offsetHeight/2+4;
    const X=Math.max(w,Math.min(W-w,x+o[0])),Y=Math.max(h,Math.min(H-h,y+o[1]));const off=p.z>1||(l.when&&!l.when(ctx._t||0));
    l.d.style.left=X+'px';l.d.style.top=Y+'px';l.d.style.visibility=off?'hidden':'visible';
    l.ln.setAttribute('x1',X);l.ln.setAttribute('y1',Y);l.ln.setAttribute('x2',x);l.ln.setAttribute('y2',y);l.ln.style.visibility=off?'hidden':'visible';l._r=[X-w+4,Y-h+4,X+w-4,Y+h-4];l._a=[x,y];});
}
function frame(now){
  requestAnimationFrame(frame);const dt=Math.min(.05,(now-last)/1000);last=now;if(!cur)return;
  const {scene,ctx}=build(cur),st=cur.steps[si],t=Math.max(0,paused?pausedAt:(now-t0)/1000);
  try{if(st.anim)st.anim(t,ctx);}catch(e){if(!errs.includes(e.message)){errs.push(e.message);console.error(cur.id,si+1,e);}}
  ctx._t=t;const pulse=.28+.28*Math.sin(now/260);(ctx._hi||[]).forEach(n=>(ctx.parts[n]||[]).forEach(m=>m.traverse(q=>{if(q.material&&q.material.emissive){q.material.emissive.setHex(0xd9590f);q.material.emissiveIntensity=pulse;}})));
  if(camT<1){camT=Math.min(1,camT+dt/.7);const k=ease(camT,0,1);camera.position.lerpVectors(camFrom.p,camTo.p,k);controls.target.lerpVectors(camFrom.g,camTo.g,k);}
  controls.update();renderer.render(scene,camera);placeLabels(ctx);
}
function resize(){if(!hasGL)return;const w=stage.clientWidth,h=stage.clientHeight;if(!w||!h)return;renderer.setSize(w,h);camera.aspect=w/h;camera.updateProjectionMatrix();if(cur&&camT===1){const to=camFor(cur.steps[si],cur);camera.position.copy(to.p);controls.target.copy(to.g);camTo=to;}}
function step(d){const ci=chapters.indexOf(cur),n=si+d;if(n<0){if(ci>0)go(chapters[ci-1].id,chapters[ci-1].steps.length-1);}else if(n>=cur.steps.length){if(ci<chapters.length-1)go(chapters[ci+1].id,0);}else go(cur.id,n);}
function fromHash(){const m=decodeURIComponent(location.hash.slice(1)).split(/[-\/]/);return [m[0],(parseInt(m[1])||1)-1];}
window.GUIDE={
  add(ch){chapters.push(ch);},chapters,go,
  start(){
    const pick=$('pick');chapters.forEach((c,i)=>{const o=document.createElement('option');o.value=c.id;o.textContent=`${i+1}. ${c.title}`;pick.appendChild(o);});
    pick.onchange=()=>go(pick.value,0);$('prev').onclick=()=>step(-1);$('next').onclick=()=>step(1);
    addEventListener('keydown',e=>{if(e.target===pick)return;if(e.key==='ArrowRight')step(1);if(e.key==='ArrowLeft')step(-1);});
    $('pause').onclick=()=>{const n=performance.now();if(paused){t0=n-pausedAt*1000;paused=false;}else{pausedAt=(n-t0)/1000;paused=true;}$('pause').textContent=paused?'다시 움직이기':'움직임 멈추기';};
    $('reset').onclick=()=>{if(!hasGL)return;camFrom={p:camera.position.clone(),g:controls.target.clone()};camTo=camFor(cur.steps[si],cur);camT=0;};
    try{renderer=new THREE.WebGLRenderer({antialias:true,alpha:true});renderer.setPixelRatio(Math.min(devicePixelRatio||1,2));stage.prepend(renderer.domElement);camera=new THREE.PerspectiveCamera(36,1,1,5000);controls=new THREE.OrbitControls(camera,renderer.domElement);controls.enableDamping=true;controls.addEventListener('start',()=>{camT=1;});renderer.outputEncoding=THREE.sRGBEncoding;renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1.05;hasGL=true;}
    catch(e){stage.insertAdjacentHTML('beforeend','<p style="padding:16px">이 기기에서는 3D 그림을 그릴 수 없어요. 오른쪽(아래) 설명은 그대로 볼 수 있어요.</p>');}
    new ResizeObserver(resize).observe(stage);resize();const [c,s]=fromHash();go(c,s,true);addEventListener('hashchange',()=>{const [c,s]=fromHash();if(c!==cur.id||s!==si)go(c,s,true);});
    if(hasGL)requestAnimationFrame(frame);
  },
  /* 검사: 모든 단계를 돌며 없는 이름, 움직임 오류, 화면 밖·겹친 이름표를 찾음. 콘솔에서 GUIDE.test() */
  test(only){
    const out=[],keep=[cur.id,si];
    chapters.filter(c=>!only||c.id===only).forEach(ch=>{const {ctx}=build(ch);ch.steps.forEach((st,i)=>{const w=`${ch.id}/${i+1}`;
      if(!st.title||!(st.do||st.table))out.push(w+' 제목이나 할 일이 없음');
      ['show','add','hide','dim','hi'].forEach(k=>(st[k]||[]).forEach(n=>{if(!ctx.parts[n])out.push(`${w} ${k}: 없는 이름 ${n}`);}));
      go(ch.id,i,true);controls.update();camera.updateMatrixWorld();
      try{if(st.anim)for(let t=0;t<12;t+=.25){st.anim(t,ctx);Object.entries(ctx.parts).forEach(([n,a])=>a.forEach(m=>{if(![m.position.x,m.position.y,m.position.z].every(isFinite))throw new Error('위치가 숫자가 아님 '+n);}));}}catch(e){out.push(w+' anim: '+e.message);}
      if(document.documentElement.scrollWidth>innerWidth+1)out.push(w+' 화면이 옆으로 넘침');
      try{ctx.root.updateMatrixWorld(true);placeLabels(ctx);const sr=stage.getBoundingClientRect(),tb=[...document.querySelectorAll('#tools button')].filter(b=>!b.hidden).map(b=>b.getBoundingClientRect());lbs.forEach((a,x)=>{const z=a._r;if(tb.some(b=>z[0]<b.right-sr.left&&b.left-sr.left<z[2]&&z[1]<b.bottom-sr.top&&b.top-sr.top<z[3]))out.push(`${w} 이름표가 버튼에 가림: ${a.text}`);const [ax,ay]=a._a;if(ax<0||ay<0||ax>stage.clientWidth||ay>stage.clientHeight)out.push(`${w} 이름표 대상이 화면 밖: ${a.text}`);lbs.slice(x+1).forEach(b=>{let both=!a.when||!b.when;for(let t=0;!both&&t<40;t+=.1)both=a.when(t)&&b.when(t);if(!both)return;const p=a._r,q=b._r;if(p[0]<q[2]&&q[0]<p[2]&&p[1]<q[3]&&q[1]<p[3])out.push(`${w} 이름표 겹침: ${a.text} / ${b.text}`);});});}catch(e){out.push(w+' 이름표: '+e.message);}
    });});
    go(keep[0],keep[1],true);return out.length?out:['문제 없음'];
  }
};
})();
