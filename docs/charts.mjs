const ns = "http://www.w3.org/2000/svg";
export const num = n => n.toLocaleString("en-CA",{minimumFractionDigits:2,maximumFractionDigits:2});
export const signed = n => (n>0?"+":"")+num(n);
const short = n => new Intl.NumberFormat("en-CA",{notation:"compact",maximumFractionDigits:1}).format(n);
export function el(tag, text) {
  const node=document.createElement(tag);
  if(text!==undefined) node.textContent=text;
  return node;
}
function draw(parent, tag, attrs, label) {
  const node=document.createElementNS(ns,tag);
  for(const [key,value] of Object.entries(attrs)) node.setAttribute(key,value);
  if(label!==undefined) node.textContent=label;
  parent.append(node);
  return node;
}
function canvas(height,label) {
  const svg=document.createElementNS(ns,"svg");
  svg.setAttribute("viewBox",`0 0 440 ${height}`);
  svg.setAttribute("role","img");
  svg.setAttribute("aria-label",label);
  return svg;
}
function scale(values,start,end) {
  const min=Math.min(0,...values), span=Math.max(0,...values)-min || 1;
  return v=>start+(end-start)*(v-min)/span;
}
function line(svg,x1,y1,x2,y2,stroke="#95a99f",dash="") {
  draw(svg,"line",{x1,y1,x2,y2,stroke,"stroke-dasharray":dash});
}
function label(svg,x,y,value,anchor="start") {
  draw(svg,"text",{x,y,"text-anchor":anchor},value);
}
function bar(svg,x,y,width,height,fill,title) {
  const b=draw(svg,"rect",{x,y,width:Math.max(0,width),height,fill,rx:2});
  draw(b,"title",{},title);
}
function show(id,svg,headers,rows,legend) {
  const host=document.getElementById(id);
  const details=el("details"),table=el("table");
  details.open=host.querySelector("details")?.open ?? false;
  details.append(el("summary","View chart values"));
  const head=table.createTHead().insertRow();
  headers.forEach(h=>head.append(el("th",h)));
  const body=table.createTBody();
  rows.forEach(row=>{
    const tr=body.insertRow();
    row.forEach(cell=>tr.append(el("td",cell)));
  });
  details.append(table);
  host.replaceChildren(svg,el("p",legend),details);
}
export function bridge(base,scenario) {
  let running=base.profit;
  const rows=[["Baseline",0,running]];
  for(const p of scenario.lines) {
    rows.push([p.name,running,running+p.delta]);
    running+=p.delta;
  }
  rows.push(["Scenario",0,scenario.profit]);
  const h=rows.length*30+32,svg=canvas(h,"Operating profit bridge in CAD. Exact values in chart table.");
  const x=scale(rows.flatMap(row=>row.slice(1)),137,366);
  line(svg,x(0),4,x(0),h-22);
  label(svg,x(0),h-5,"0","middle");
  const table=rows.map(([name,start,end],i)=>{
    const total=i===0||i===rows.length-1,delta=end-start,y=8+i*30;
    label(svg,2,y+13,name);
    bar(svg,Math.min(x(start),x(end)),y,Math.abs(x(end)-x(start)),17,total?"#204c40":delta<0?"#ad5037":"#218065",num(delta)+" CAD");
    if(!delta) line(svg,x(end),y,x(end),y+17,"#476259");
    if(i<rows.length-1) line(svg,x(end),y+17,x(end),y+30,"#80988e","2 2");
    label(svg,438,y+13,total?short(end):(delta>0?"+":"")+short(delta),"end");
    return [name,total?"—":signed(delta),num(end)];
  });
  show("bridge",svg,["Step","Change CAD","Running CAD"],table,"Dark bars show company totals. Signed steps show product effects.");
}
export function volumes(scenario) {
  const rows=scenario.lines,h=rows.length*50+26,svg=canvas(h,"Baseline and scenario kilograms by product. Exact values in chart table.");
  const x=scale(rows.flatMap(p=>[p.volume,p.quantity]),138,427);
  line(svg,x(0),5,x(0),h-24);
  const table=rows.map((p,i)=>{
    const y=i*50+8;
    label(svg,2,y+20,p.name);
    [p.volume,p.quantity].forEach((v,j)=>bar(svg,x(0),y+j*14,x(v)-x(0),11,j?"#15735a":"#aabfb0",num(v)+" kg"));
    return [p.name,num(p.volume),num(p.quantity),p.volume?signed(100*(p.quantity/p.volume-1))+"%":"—"];
  });
  label(svg,138,h-3,"0 kg");
  label(svg,427,h-3,short(Math.max(...rows.flatMap(p=>[p.volume,p.quantity])))+" kg","end");
  show("volume",svg,["Product","Base kg","Scenario kg","Δ %"],table,"Upper pale bar · Baseline     /     Lower dark bar · Scenario");
}
export function curve(points,p) {
  const svg=canvas(165,"Company operating profit by product price. Markers and values appear below.");
  const x=scale(points.map(i=>i.price),56,418), y=scale(points.map(i=>i.profit),136,14);
  line(svg,56,y(0),418,y(0),"#93aaa0","4 3");
  label(svg,52,y(0)+4,"0","end");
  const peak=Math.max(...points.map(i=>i.profit)),low=Math.min(...points.map(i=>i.profit));
  for(const v of new Set([peak,low])) if(Math.abs(y(v)-y(0))>14) label(svg,52,y(v)+4,short(v),"end");
  draw(svg,"polyline",{points:points.map(i=>[x(i.price),y(i.profit)].join(",")).join(" "),fill:"none",stroke:"#127053","stroke-width":3});
  const table=points.map(i=>{
    const base=i.price===p.basePrice,current=i.price===p.price;
    if(base||current) {
      line(svg,x(i.price),12,x(i.price),136,base?"#395c79":"#ad5037","3 3");
      if(base) draw(svg,"circle",{cx:x(i.price),cy:y(i.profit),r:6,fill:"#fff",stroke:"#395c79","stroke-width":2});
      if(current) draw(svg,"rect",{x:x(i.price)-3,y:y(i.profit)-3,width:6,height:6,fill:"#ad5037"});
    }
    return [num(i.price),num(i.profit),[base?"Baseline":"",current?"Current":""].filter(Boolean).join(" / ")];
  });
  label(svg,56,159,"0.01 CAD/kg"); label(svg,418,159,num(points.at(-1).price)+" CAD/kg","end");
  show("sensitivity",svg,["Price CAD/kg","Profit CAD","Marker"],table,`○ Baseline ${num(p.basePrice)} CAD/kg   ·   ■ Current ${num(p.price)} CAD/kg`);
}
