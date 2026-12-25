// Generate all SVGs and the editable diagrams.net workbook. Node.js, no dependencies.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const root = path.dirname(fileURLToPath(import.meta.url));
function render(d){
 const W=1640, H=1180, top=172, step=210, nw=390, nh=126, xs=[64,625,1186], gx=[36,597,1158], gy=107, gw=446, gh=916;
 const palette={human:["#f3f5f7","#667385","#586778"],ui:["#eaf6fa","#1686a0","#156c7e"],process:["#eaf8f1","#248d6d","#21775f"],data:["#f3effb","#8054b9","#714ba5"],warn:["#fdf0f2","#bb4163","#a23754"]};
 const edgecol={control:"#258f6d",failure:"#bc4164",normal:"#647587"};
 const esc=s=>String(s??"").replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
 const wrap=(s,max)=>{let o=[],line="";for(let w of s.split(" ")){if(line&&line.length+w.length+1>max){o.push(line);line=w}else line+=(line?" ":"")+w}if(line)o.push(line);return o};
 let nodes={}, ordered=[], distances=[], routeWarnings=[], labelWarnings=[];
 d.rows.forEach((row,r)=>row.forEach((c,i)=>{if(!c)return;let n={id:c[0],title:c[1],sub:c[2],type:c[3],proposal:c[4]==="proposal",x:xs[i],y:top+r*step,w:nw,h:nh,row:r,col:i,used:{L:0,R:0,T:0,B:0}};nodes[n.id]=n;ordered.push(n)}));
 const rect=(n,p=0)=>({x:n.x-p,y:n.y-p,w:n.w+2*p,h:n.h+2*p});
 const hit=(r,q)=>r.x<q.x+q.w&&r.x+r.w>q.x&&r.y<q.y+q.h&&r.y+r.h>q.y;
 const segHit=(a,b,n,p=5)=>{const r=rect(n,p);if(a.x===b.x)return a.x>r.x&&a.x<r.x+r.w&&Math.max(a.y,b.y)>r.y&&Math.min(a.y,b.y)<r.y+r.h;if(a.y===b.y)return a.y>r.y&&a.y<r.y+r.h&&Math.max(a.x,b.x)>r.x&&Math.min(a.x,b.x)<r.x+r.w;return true};
 const sides=["L","R","T","B"], P=(x,y)=>({x,y});
 const port=(n,s)=>{let i=n.used[s],v=[0,-26,26,-43,43,-55,55][i%7],h=[0,-70,70,-125,125,-150,150][i%7];switch(s){case"L":return[P(n.x,n.y+nh/2+v),P(n.x-16,n.y+nh/2+v)];case"R":return[P(n.x+nw,n.y+nh/2+v),P(n.x+nw+16,n.y+nh/2+v)];case"T":return[P(n.x+nw/2+h,n.y),P(n.x+nw/2+h,n.y-16)];case"B":return[P(n.x+nw/2+h,n.y+nh),P(n.x+nw/2+h,n.y+nh+16)]}};
 const eq=(a,b)=>a.x===b.x&&a.y===b.y;
 const compact=p=>{let q=[];for(let v of p){if(q.length&&eq(q[q.length-1],v))continue;if(q.length>1){let a=q[q.length-2],b=q[q.length-1];if(a.x===b.x&&b.x===v.x||a.y===b.y&&b.y===v.y){q.pop()}}q.push(v)}return q};
 const pathSegs=p=>p.slice(1).map((b,i)=>[p[i],b]);
 const len=(a,b)=>Math.abs(a.x-b.x)+Math.abs(a.y-b.y);
 function conflict(a,b,c,e){if(a.x===b.x&&c.x===e.x&&Math.abs(a.x-c.x)<8){let overlap=Math.min(Math.max(a.y,b.y),Math.max(c.y,e.y))-Math.max(Math.min(a.y,b.y),Math.min(c.y,e.y));return overlap>3?300+overlap*2:0}if(a.y===b.y&&c.y===e.y&&Math.abs(a.y-c.y)<8){let overlap=Math.min(Math.max(a.x,b.x),Math.max(c.x,e.x))-Math.max(Math.min(a.x,b.x),Math.min(c.x,e.x));return overlap>3?300+overlap*2:0}if(a.x===b.x&&c.y===e.y){return a.x>Math.min(c.x,e.x)&&a.x<Math.max(c.x,e.x)&&c.y>Math.min(a.y,b.y)&&c.y<Math.max(a.y,b.y)?65:0}if(a.y===b.y&&c.x===e.x)return conflict(c,e,a,b);return 0}
 const channelsX=[25,53,463,485,514,540,570,614,1017,1040,1064,1092,1120,1177,1587,1615];
 const channelsY=[150,316,337,358,526,547,569,736,757,778,946,966,986];
 let routes=[], prevSegs=[];
 for (const [from,to,label,type,dash] of d.edges){
  let a=nodes[from],b=nodes[to];if(!a||!b)throw Error(`Bad edge ${d.id} ${from} ${to}`);
  let best=null,score=Infinity;
  for(let sa of sides)for(let sb of sides){
    let [start,s]=port(a,sa),[end,t]=port(b,sb);
    // Keep each candidate outside its card. The start and end leads may touch only their own node.
    let ca=[[s,t],[s,P(s.x,t.y),t],[s,P(t.x,s.y),t]];
    for(let x of channelsX)ca.push([s,P(x,s.y),P(x,t.y),t]);
    for(let y of channelsY)ca.push([s,P(s.x,y),P(t.x,y),t]);
    for(let x of channelsX)for(let y of channelsY){ca.push([s,P(x,s.y),P(x,y),P(t.x,y),t]);ca.push([s,P(s.x,y),P(x,y),P(x,t.y),t])}
    for(let inner of ca){
      if(inner.some((v,i)=>i&&v.x!==inner[i-1].x&&v.y!==inner[i-1].y))continue;
      let seg=pathSegs(inner); if(seg.some(([u,v])=>ordered.some(n=>segHit(u,v,n,6))))continue;
      let p=compact([start,...inner,end]),segs=pathSegs(p);
      if(segs.some(([u,v])=>u.x!==v.x&&u.y!==v.y))continue;
      // Direction at endpoints must enter/leave the chosen sides rather than retrace a lead.
      const first=p[1],last=p[p.length-2];
      if(sa==="L"&&first.x>=start.x||sa==="R"&&first.x<=start.x||sa==="T"&&first.y>=start.y||sa==="B"&&first.y<=start.y)continue;
      if(sb==="L"&&last.x>=end.x||sb==="R"&&last.x<=end.x||sb==="T"&&last.y>=end.y||sb==="B"&&last.y<=end.y)continue;
      let cost=segs.reduce((sum,[u,v])=>sum+len(u,v),0)+(p.length-2)*25+(a.used[sa]+b.used[sb])*5;
      if(cost>=score)continue;
      for(let [u,v] of segs)for(let [q,r] of prevSegs)cost+=conflict(u,v,q,r);
      if(cost<score){score=cost;best={p,sa,sb,segs}}
    }
  }
  if(!best){routeWarnings.push(`${from}→${to}`);continue}
  a.used[best.sa]++;b.used[best.sb]++;prevSegs.push(...best.segs);
  routes.push({...best,from,to,label,type:type||"normal",dash:!!dash}); 
 }
 let labels=[], boxes=[];
 for(let e of routes){
  const ll=wrap(e.label,18), w=Math.max(...ll.map(s=>s.length))*7.1+20,h=ll.length*15+10; let best=null,score=Infinity;
  for(let [a,b] of e.segs)if(len(a,b)>30){
   for(let f of [.5,.3,.7,.25,.75,.19,.81,.1,.9])for(let off of [0,-12,12,-24,24,-40,40]){
    const x=a.x+(b.x-a.x)*f+(a.x===b.x?off:0),y=a.y+(b.y-a.y)*f+(a.y===b.y?off:0);
    const r={x:x-w/2,y:y-h/2,w,h};if(r.x<14||r.x+w>W-14||r.y<140||r.y+h>1000)continue;
    if(ordered.some(n=>hit(r,rect(n,5)))||boxes.some(q=>hit(r,{x:q.x-4,y:q.y-4,w:q.w+8,h:q.h+8})))continue;
    // Prefer long segments, on the line, away from endpoints; avoid covering other edges.
    let cost=Math.abs(off)*2+Math.abs(f-.5)*60+120/len(a,b)+(len(a,b)<(a.y===b.y?w:h)+14?28:0);
    for(let r2 of routes)if(r2!==e)for(let [c,f2] of r2.segs){if(segHit(c,f2,r,1))cost+=30;}
    if(cost<score){score=cost;best={...r,ll,x,y,box:r}}
   }
  }
  if(!best){ labelWarnings.push(e.from+"→"+e.to+":"+e.label);continue }
  boxes.push(best.box);labels.push({...best,type:e.type});
 }
 const txt=(x,y,s,extra="")=>`<text x="${x}" y="${y}" ${extra}>${esc(s)}</text>`;
 const lines=(x,y,arr,dy,extra="")=>`<text x="${x}" y="${y}" ${extra}>${arr.map((l,i)=>`<tspan x="${x}" dy="${i?dy:0}">${esc(l)}</tspan>`).join("")}</text>`;
 const icon=(n,x,y,col)=>{const v={
 human:`<circle cx="8" cy="5" r="3"/><path d="M2 16v-2a6 6 0 0 1 12 0v2"/>`,
 ui:`<rect x="1" y="2" width="15" height="12" rx="2"/><path d="M1 6h15M6 17h5"/>`,
 process:`<path d="m6 3-4 5 4 5m5-10 4 5-4 5"/>`,
 data:`<ellipse cx="9" cy="4" rx="7" ry="3"/><path d="M2 4v10c0 4 14 4 14 0V4M2 9c0 4 14 4 14 0"/>`,
 warn:`<path d="M9 1 16 4v5c0 4-4 7-7 9-3-2-7-5-7-9V4z"/><path d="M9 6v5m0 3h.1"/>`
 }[n.type];return `<g transform="translate(${x} ${y})" fill="none" stroke="${col}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${v}</g>`};
 const path=p=>{let s=`M ${p[0].x} ${p[0].y}`;for(let i=1;i<p.length-1;i++){let a=p[i-1],b=p[i],c=p[i+1],r=Math.min(10,len(a,b)/2,len(b,c)/2);if(!r){s+=` L ${b.x} ${b.y}`;continue}let u=P(b.x+(a.x-b.x)*r/len(a,b),b.y+(a.y-b.y)*r/len(a,b)),v=P(b.x+(c.x-b.x)*r/len(b,c),b.y+(c.y-b.y)*r/len(b,c));s+=` L ${u.x} ${u.y} Q ${b.x} ${b.y} ${v.x} ${v.y}`};let e=p[p.length-1];return s+` L ${e.x} ${e.y}`};
 const mode=d.mode==="as-is"?"AS-IS / ФАКТИЧЕСКИЙ СРЕЗ":"TO-BE / ЦЕЛЬ И ПРЕДЛОЖЕНИЯ";
 let svg=`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-labelledby="title description"><title id="title">${esc(d.title)} — ${mode}</title><desc id="description">${esc(d.sub+" "+d.notes.join(" "))}</desc><defs>${Object.entries(edgecol).map(([k,c])=>`<marker id="arrow-${k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M1 1L9 5L1 9" fill="none" stroke="${c}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></marker>`).join("")}</defs><rect width="${W}" height="${H}" fill="#f3f5f6"/><g font-family="DejaVu Sans Mono, SFMono-Regular, Consolas, monospace" fill="#172a3a">`;
 svg+=txt(40,25,`OPERATOR COMPLEX  /  ${d.id.slice(0,2)}  /  ${mode}`,`font-size="14" font-weight="700" fill="${d.mode==="as-is"?"#36717c":"#936323"}" letter-spacing="1"`);
 svg+=txt(40,64,d.title,`font-size="34" font-weight="700"`)+txt(40,89,d.sub,`font-size="15" fill="#526575"`);
 svg+=txt(1598,26,"25.12.2026 · main @ 026c3ed",`text-anchor="end" font-size="12" fill="#657487"`);
 d.lanes.forEach((l,i)=>{svg+=`<rect x="${gx[i]}" y="${gy}" width="${gw}" height="${gh}" rx="16" fill="#f8fafb" stroke="#cad4d9" stroke-width="1.5"/>`+txt(gx[i]+20,gy+29,l,`font-size="17" font-weight="700" fill="#556574"`);});
 for(let e of routes){let c=edgecol[e.type];svg+=`<path d="${path(e.p)}" fill="none" stroke="#f8fafb" stroke-width="6" stroke-linejoin="round" stroke-linecap="round"/><path d="${path(e.p)}" fill="none" stroke="${c}" stroke-width="2.1" stroke-linejoin="round" stroke-linecap="round" ${e.dash?'stroke-dasharray="7 6"':''} marker-end="url(#arrow-${e.type})"/><circle cx="${e.p[0].x}" cy="${e.p[0].y}" r="3.3" fill="${c}"/>`}
 for(let n of ordered){let [fill,stroke,ink]=palette[n.type],t=wrap(n.title,29),su=wrap(n.sub,40);let y=n.y+34;
  if(t.length>2||su.length>3)routeWarnings.push(`text too long: ${n.id} ${t.length}/${su.length}`);
  svg+=`<g><rect x="${n.x}" y="${n.y}" width="${nw}" height="${nh}" rx="15" fill="${fill}" stroke="${stroke}" stroke-width="2.3" ${n.proposal?'stroke-dasharray="8 5"':''}/><rect x="${n.x+13}" y="${n.y+16}" width="28" height="28" rx="7" fill="${stroke}" opacity=".09"/>${icon(n,n.x+19,n.y+21,ink)}${lines(n.x+53,y,t,22,`font-size="18" font-weight="700" fill="#192b3a"`)}${lines(n.x+53,y+t.length*22+3,su,17,`font-size="13" fill="#526575"`)}${n.proposal?txt(n.x+nw-10,n.y+nh-10,"ПЛАН",`font-size="9.5" text-anchor="end" fill="${ink}" font-weight="700"`):""}</g>`;
 }
 for(let l of labels){let c=edgecol[l.type];svg+=`<rect x="${l.x-l.w/2}" y="${l.y-l.h/2}" width="${l.w}" height="${l.h}" rx="11" fill="#ffffff" stroke="${c}" stroke-opacity=".35" stroke-width="1"/>${lines(l.x,l.y-(l.ll.length-1)*7.5+4,l.ll,15,`font-size="12" text-anchor="middle" fill="${c}"`)}`}
 svg+=`<rect x="36" y="1037" width="1568" height="96" rx="13" fill="#fff" stroke="#d8e0e4"/>`+txt(55,1060,"ГРАНИЦЫ И ОГОВОРКИ",`font-size="12" font-weight="700" fill="#596b76" letter-spacing="1"`);
 d.notes.forEach((n,i)=>svg+=txt(55,1084+i*23,"• "+n,`font-size="14" fill="#334858"`));
 let lx=39;
 for(let [type,lab] of [["human","Оператор / внешний вход"],["ui","Интерфейс"],["process","Обработка"],["data","Данные / архив"],["warn","Сбой / ограничение"]]){let [f,s]=palette[type];svg+=`<rect x="${lx}" y="1151" width="19" height="13" rx="3" fill="${f}" stroke="${s}" stroke-width="1.6"/>`+txt(lx+26,1162,lab,`font-size="12" fill="#526575"`);lx+=lab.length*7.5+52}
 svg+=`<path d="M${lx} 1158 h31" stroke="#647587" stroke-width="2" stroke-dasharray="6 4"/>`+txt(lx+40,1162,"Предложение / частичная связь",`font-size="12" fill="#526575"`)+`</g></svg>`;
 return {svg,nodes:ordered,routes,labels,routeWarnings,labelWarnings,counts:{nodes:ordered.length,edges:routes.length,labels:labels.length}};
}
function drawio(specs,renders){
 const esc=s=>String(s??"").replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;").replaceAll("'","&apos;");
 const pal={human:["#f3f5f7","#667385"],ui:["#eaf6fa","#1686a0"],process:["#eaf8f1","#248d6d"],data:["#f3effb","#8054b9"],warn:["#fdf0f2","#bb4163"]};
 const cols={normal:"#647587",control:"#258f6d",failure:"#bc4164"};
 const geometry=(x,y,w,h)=>`<mxGeometry x="${x}" y="${y}" width="${w}" height="${h}" as="geometry"/>`;
 const vertex=(id,val,style,x,y,w,h)=>`<mxCell id="${id}" value="${esc(val)}" style="${style}" vertex="1" parent="1">${geometry(x,y,w,h)}</mxCell>`;
 const pages=specs.map((d,i)=>{const r=renders[i];let c=`<mxCell id="0"/><mxCell id="1" parent="0"/>`;
 c+=vertex("header",`${d.mode.toUpperCase()} / ${d.title}<br><span style="font-size:14px;color:#526575">${d.sub}</span>`,"text;html=1;align=left;verticalAlign=middle;fontSize=28;fontStyle=1;whiteSpace=wrap;fontColor=#172a3a;",38,14,1564,83);
 d.lanes.forEach((lane,i)=>{c+=vertex(`lane${i}`,lane,"rounded=1;arcSize=4;html=1;verticalAlign=top;align=left;spacingTop=12;spacingLeft=18;fontSize=17;fontStyle=1;fillColor=#f8fafb;strokeColor=#cad4d9;fontColor=#556574;movable=0;connectable=0;",[36,597,1158][i],107,446,916)});
 for(let n of r.nodes){let [f,s]=pal[n.type];let val=`<b>${n.title}</b><br><span style="font-size:13px;color:#526575">${n.sub}</span>${n.proposal?'<br><span style="font-size:10px;">ПЛАН</span>':""}`;c+=vertex("n-"+n.id,val,`rounded=1;arcSize=13;whiteSpace=wrap;html=1;align=left;verticalAlign=middle;spacingLeft=17;spacingRight=13;fillColor=${f};strokeColor=${s};strokeWidth=2;fontColor=#192b3a;fontSize=18;fontFamily=DejaVu Sans Mono;${n.proposal?"dashed=1;dashPattern=8 5;":""}`,n.x,n.y,n.w,n.h)}
 let nn=Object.fromEntries(r.nodes.map(n=>[n.id,n]));for(let [j,e] of r.routes.entries()){let a=nn[e.from],b=nn[e.to],p=e.p[0],q=e.p[e.p.length-1],s=`edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;strokeColor=${cols[e.type]};strokeWidth=2;endArrow=open;endFill=0;fontSize=12;fontColor=${cols[e.type]};labelBackgroundColor=#ffffff;exitX=${(p.x-a.x)/a.w};exitY=${(p.y-a.y)/a.h};entryX=${(q.x-b.x)/b.w};entryY=${(q.y-b.y)/b.h};${e.dash?"dashed=1;dashPattern=7 6;":""}`;c+=`<mxCell id="e-${j}" value="${esc(e.label)}" style="${s}" edge="1" parent="1" source="n-${e.from}" target="n-${e.to}"><mxGeometry relative="1" as="geometry"><Array as="points">${e.p.slice(1,-1).map(v=>`<mxPoint x="${v.x}" y="${v.y}"/>`).join("")}</Array></mxGeometry></mxCell>`}
 c+=vertex("notes",`<b>Границы и оговорки</b><br>${d.notes.map(n=>"• "+n).join("<br>")}`,"rounded=1;whiteSpace=wrap;html=1;align=left;verticalAlign=middle;spacingLeft=16;fontSize=14;fillColor=#ffffff;strokeColor=#d8e0e4;fontColor=#334858;",36,1037,1568,96);
 c+=vertex("legend","Цвета: серый — оператор · голубой — UI · зелёный — обработка · фиолетовый — данные · красный — сбой/ограничение · пунктир — предложение/частичная связь","text;html=1;align=left;fontSize=13;fontColor=#526575;",38,1140,1564,31);
 return `<diagram id="${d.mode}-${d.id}" name="${esc(d.mode.toUpperCase()+" · "+d.id.slice(0,2)+" "+d.title)}"><mxGraphModel dx="1640" dy="1180" grid="1" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="1640" pageHeight="1180" math="0" shadow="0"><root>${c}</root></mxGraphModel></diagram>`});
 return `<?xml version="1.0" encoding="UTF-8"?><mxfile host="app.diagrams.net" modified="2026-12-25T00:00:00.000Z" agent="Operator Complex diagram generator" compressed="false" version="26.0.0" type="device">${pages.join("")}</mxfile>`;
}
const specs=JSON.parse(fs.readFileSync(path.join(root,'diagram-specs.json'),'utf8'));
const renders=specs.map(d=>({...render(d),mode:d.mode,id:d.id}));
const fail=renders.filter(r=>r.routeWarnings.length||r.labelWarnings.length);
if(fail.length) throw Error(JSON.stringify(fail.map(r=>({id:r.id,mode:r.mode,r:r.routeWarnings,l:r.labelWarnings}))));
let mismatches=[];
function output(file,data){const p=path.join(root,file); if(process.argv.includes('--check')){if(!fs.existsSync(p)||fs.readFileSync(p,'utf8')!==data)mismatches.push(file);}else{fs.mkdirSync(path.dirname(p),{recursive:true});fs.writeFileSync(p,data,'utf8');}}
for(const r of renders)output(r.mode+'/'+r.id+'.svg',r.svg+'\n');
output('operator-complex.drawio',drawio(specs,renders)+'\n');
if(mismatches.length)throw Error('Stale files: '+mismatches.join(', '));
console.log('OK: '+renders.length+' diagrams, '+renders.reduce((n,r)=>n+r.counts.edges,0)+' routed and labelled connections.');
