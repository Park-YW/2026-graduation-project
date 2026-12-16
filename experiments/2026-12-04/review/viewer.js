
'use strict';
const data=JSON.parse(document.querySelector('#payload').textContent), cache=new Map();
const sels=[document.querySelector('#left'),document.querySelector('#right')], canvases=[document.querySelector('#c0'),document.querySelector('#c1')], slider=document.querySelector('#range'),status=document.querySelector('#status');
let yaw=-0.65,pitch=.2,zoom=1,common=[],selected=[],playing=false,last=0,request=0;
for(const sel of sels)data.runs.forEach((r,i)=>sel.add(new Option(r.label,String(i))));
sels[0].value='0';sels[1].value=String(data.runs.findIndex(r=>r.name==='start1_16-1-7'));
async function load(i){
 if(cache.has(i))return cache.get(i);
 const r=data.runs[i],raw=Uint8Array.from(atob(r.positions),x=>x.charCodeAt(0));
 const stream=new Blob([raw]).stream().pipeThrough(new DecompressionStream('gzip'));
 const array=new Float32Array(await new Response(stream).arrayBuffer());
 if(array.length!==r.frames.length*data.vertices*3)throw Error('저장 위치 크기 불일치');
 const value={...r,array};cache.set(i,value);return value;
}
async function change(){
 const token=++request;playing=false;document.querySelector('#play').textContent='재생';status.textContent='선택한 결과를 불러오는 중입니다.';
 try{const rs=await Promise.all(sels.map(s=>load(Number(s.value))));if(token!==request)return;selected=rs;common=rs[0].frames.filter(f=>rs[1].frames.includes(f));slider.max=common.length-1;slider.value=common.length-1;
 rs.forEach((r,i)=>{const m=r.metrics;document.querySelector('#stat'+i).textContent=`전체 실험 교차 최대/끝 ${m.cross_max}/${m.cross_end}개 · 장기 고정 ${m.frozen50}점 · 끝 최대 변 길이 ${m.edge_ratio_max_end.toFixed(2)}배`;});
 status.textContent='준비 완료 · 힘 3 / 제약 반복 25회 / 마지막 1,000프레임';draw();
 }catch(e){status.textContent='불러오기 실패: '+e.message;console.error(e);}
}
function draw(){
 if(selected.length!==2)return;
 const frame=common[Number(slider.value)];document.querySelector('#frame').textContent=frame+' 프레임';
 const center=[0,0,0],lo=[Infinity,Infinity,Infinity],hi=[-Infinity,-Infinity,-Infinity];
 for(const p of data.foot)for(let k=0;k<3;k++){lo[k]=Math.min(lo[k],p[k]);hi[k]=Math.max(hi[k],p[k]);}
 // Fixed scale: include initial cloth and foot, so the camera does not follow deformation.
 for(const r of selected)for(let i=0;i<data.vertices;i++)for(let k=0;k<3;k++){const v=r.array[i*3+k];lo[k]=Math.min(lo[k],v);hi[k]=Math.max(hi[k],v);}
 for(let k=0;k<3;k++)center[k]=(lo[k]+hi[k])/2;
 const extent=Math.max(...hi.map((v,k)=>v-lo[k]));
 selected.forEach((r,index)=>{
 const c=canvases[index],w=Math.round(c.clientWidth),h=Math.round(c.clientHeight),dpr=devicePixelRatio||1;c.width=w*dpr;c.height=h*dpr;const ctx=c.getContext('2d');ctx.setTransform(dpr,0,0,dpr,0,0);ctx.fillStyle='white';ctx.fillRect(0,0,w,h);
 const scale=Math.min(w,h)*.80/extent*zoom,cy=Math.cos(yaw),sy=Math.sin(yaw),cp=Math.cos(pitch),sp=Math.sin(pitch);
 function project(x,y,z){x-=center[0];y-=center[1];z-=center[2];const xx=cy*x+sy*z,zz=-sy*x+cy*z,yy=cp*y-sp*zz;return [w/2+xx*scale,h/2-yy*scale,sp*y+cp*zz];}
 const off=r.frames.indexOf(frame)*data.vertices*3,cloth=[];for(let i=0;i<data.vertices;i++)cloth.push(project(...r.array.subarray(off+i*3,off+i*3+3)));
 const foot=data.foot.map(p=>project(...p));const tris=[];
 for(const [faces,points,type] of [[data.footFaces,foot,0],[data.clothFaces,cloth,1]])for(const f of faces){const p=f.map(i=>points[i]);tris.push({p,type,z:(p[0][2]+p[1][2]+p[2][2])/3});}
 tris.sort((a,b)=>a.z-b.z);
 for(const t of tris){ctx.beginPath();ctx.moveTo(t.p[0][0],t.p[0][1]);ctx.lineTo(t.p[1][0],t.p[1][1]);ctx.lineTo(t.p[2][0],t.p[2][1]);ctx.closePath();ctx.fillStyle=t.type?'rgba(46,112,173,.12)':'#e7e7e7';ctx.strokeStyle=t.type?'rgba(28,81,128,.65)':'rgba(140,140,140,.35)';ctx.lineWidth=t.type?.5:.3;ctx.fill();ctx.stroke();}
 ctx.fillStyle='#cf2929';for(const id of r.frozenIds){const p=cloth[id];ctx.beginPath();ctx.arc(p[0],p[1],3.2,0,Math.PI*2);ctx.fill();}
 ctx.fillStyle='#111';ctx.font='15px Malgun Gothic';ctx.fillText(r.label+' · '+frame+' 프레임',14,25);
 });
}
for(const s of sels)s.addEventListener('change',change);
slider.addEventListener('input',draw);document.querySelector('#zoom').addEventListener('input',e=>{zoom=Number(e.target.value);draw();});
document.querySelector('#reset').onclick=()=>{yaw=-.65;pitch=.2;zoom=1;document.querySelector('#zoom').value=1;draw();};
document.querySelector('#play').onclick=()=>{playing=!playing;if(playing&&Number(slider.value)>=common.length-1)slider.value=0;document.querySelector('#play').textContent=playing?'일시정지':'재생';};
for(const c of canvases){let drag=null;c.onpointerdown=e=>{drag=[e.clientX,e.clientY];c.setPointerCapture(e.pointerId);};c.onpointermove=e=>{if(!drag)return;yaw+=(e.clientX-drag[0])*.008;pitch+=(e.clientY-drag[1])*.008;drag=[e.clientX,e.clientY];draw();};c.onpointerup=()=>drag=null;c.onpointercancel=()=>drag=null;}
window.addEventListener('resize',draw);
function animate(t){if(playing&&t-last>180){last=t;slider.value=Number(slider.value)+1;if(Number(slider.value)>=common.length-1){playing=false;document.querySelector('#play').textContent='재생';}draw();}requestAnimationFrame(animate);}requestAnimationFrame(animate);change();
