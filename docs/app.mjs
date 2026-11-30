import {project,sensitivity} from "./pricing.mjs";
import {bridge,volumes,curve,el,num,signed} from "./charts.mjs";
const id=key=>document.getElementById(key);
const money=v=>"CAD "+num(v);
const kg=v=>num(v)+" kg";
const percent=v=>num(v)+"%";
const metrics=[["profit","Operating profit",money," CAD"],["revenue","Company revenue",money," CAD"],
  ["volume","Projected sales",kg," kg"],["operatingMargin","Operating margin",percent," pp"]];
function renderMetrics(base,scen) {
  id("metrics").replaceChildren(...metrics.map(([key,title,format,unit])=>{
    const a=base[key], b=scen[key], card=el("article"); card.className="metric";
    card.append(el("h3",title),el("strong",b===null?"Undefined":format(b)),el("p","Baseline "+(a===null?"undefined":format(a))));
    if(a===null||b===null) card.append(el("small","Margin requires positive revenue."));
    else {
      const d=b-a;
      const relative=a>0?signed(d/a*100)+"%":a===0?"zero baseline":"negative baseline";
      const change=el("small",signed(d)+unit+" · "+relative);
      change.className=d>0?"up":d<0?"down":"";
      card.append(change);
    }
    return card;
  }));
}
function details(p) {
  const card=el("article"); card.append(el("h3",p.name));
  const fields=[["Price / kg",money(p.basePrice)+" → "+money(p.price)],["Variable cost / kg",money(p.cost)],
    ["Contribution / kg",money(p.basePrice-p.cost)+" → "+money(p.margin)],["Monthly volume",kg(p.volume)+" → "+kg(p.quantity)],
    ["Assumed response",p.response+"% kg per +1% price"]];
  if(p.required!==null) {
    fields.push(["Break-even volume",kg(p.required)],["Volume cushion / shortfall",signed(p.quantity-p.required)+" kg"]);
    const room=p.volume-p.required;
    fields.push([room>=0?"Allowable loss":"Required gain",kg(Math.abs(room))+" ("+percent(100*Math.abs(room)/p.volume)+")"]);
  } else fields.push(["Break-even volume",p.volume===0?"No baseline volume":p.margin<=0?"No positive unit contribution":"No positive baseline contribution"]);
  const dl=el("dl");
  fields.forEach(([key,v])=>dl.append(el("dt",key),el("dd",v)));
  card.append(dl);return card;
}
function insights(b,s,changed) {
  if(!changed.length) return ["Baseline prices are in effect for every product."];
  const notes=[`Monthly operating profit changes by ${signed(s.profit-b.profit)} CAD and projected sales by ${signed(s.volume-b.volume)} kg.`];
  const drivers=[...changed].sort((a,b)=>b.delta-a.delta);
  if(drivers[0].delta>0) notes.push(`${drivers[0].name} adds the most contribution (${money(drivers[0].delta)}).`);
  if(drivers.at(-1).delta<0) notes.push(`${drivers.at(-1).name} has the largest contribution decline (${money(-drivers.at(-1).delta)}).`);
  if(s.revenue>b.revenue && s.profit<b.profit) notes.push("Revenue rises while operating profit falls.");
  for(const p of changed) if(p.lossLimit!==null && p.quantity<p.required)
    notes.push(`${p.name}: modeled volume loss of ${kg(p.volume-p.quantity)} exceeds the allowable ${kg(p.lossLimit)}.`);
  return notes;
}
try {
  const response=await fetch("./data.json");
  if(!response.ok) throw Error("Forecast data could not be loaded.");
  const data=await response.json(), baseline=project(data.products,data.fixedCost), inputs=[];
  id("period").textContent=`Forecast ${data.forecastMonth} · Sales through ${data.asOf} · Synthetic data`;
  for(const p of data.products) {
    const row=id("products").insertRow(), title=el("th",p.name);title.scope="row";row.append(title);
    const cell=(key,node)=>{const td=row.insertCell();td.dataset.label=key;td.append(node);return td;};
    cell("Baseline / kg",money(p.price));
    const toggle=el("input"), price=el("input");
    toggle.type="checkbox";toggle.setAttribute("aria-label","Change price for "+p.name);
    Object.assign(price,{type:"number",min:"0.01",step:"0.01",disabled:true,value:p.price.toFixed(2)});
    price.setAttribute("aria-label","Scenario CAD per kg for "+p.name);
    cell("Change price",toggle);cell("Scenario CAD/kg",price);
    inputs.push({toggle,price,p,quantity:cell("Projected sales",""),limit:cell("Allowable loss","")});
    toggle.oninput=render;price.oninput=render;
    const option=el("option",p.name);option.value=p.code;id("selected").append(option);
  }
  function render() {
    const changes={};let invalid=false;
    for(const {toggle,price,p} of inputs) {
      price.disabled=!toggle.checked;
      if(toggle.checked && price.value!=="" && price.validity.valid) changes[p.code]=price.valueAsNumber;
      else if(toggle.checked) invalid=true;
    }
    id("error").hidden=!invalid;
    id("error").textContent=invalid?"Enter at least CAD 0.01 in whole cents. An invalid entry uses its baseline price.":"";
    const scenario=project(data.products,data.fixedCost,changes),changed=scenario.lines.filter(p=>p.price!==p.basePrice);
    renderMetrics(baseline,scenario);
    scenario.lines.forEach((p,i)=>{
      inputs[i].quantity.textContent=kg(p.quantity);
      inputs[i].limit.textContent=p.lossLimit===null?"—":kg(p.lossLimit);
    });
    id("insights").replaceChildren(...insights(baseline,scenario,changed).map(s=>el("li",s)));
    id("risk").replaceChildren(...changed.map(details));
    bridge(baseline,scenario);volumes(scenario);
    const selected=scenario.lines.find(p=>p.code===id("selected").value);
    curve(sensitivity(data,changes,data.products.find(p=>p.code===selected.code)),selected);
  }
  id("selected").onchange=render;
  id("reset").disabled=false;
  id("reset").onclick=()=>{
    inputs.forEach(({toggle,price,p})=>{toggle.checked=false;price.value=p.price.toFixed(2);});
    id("selected").selectedIndex=0;render();
  };
  id("assumptions").textContent=`${data.forecast.selected} supplies baseline kg. Fixed costs of ${money(data.fixedCost)} are deducted once per month. Assumed volume change per 1% price increase: ${data.products.map(p=>p.name+" "+p.response+"%").join(", ")}. Demand stops at zero kg.`;
  render();
} catch(error) {id("error").hidden=false;id("error").textContent=error.message;}
