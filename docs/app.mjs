import {project} from "./pricing.mjs";
const byId = id => document.getElementById(id);
const money = new Intl.NumberFormat("en-CA",{style:"currency",currency:"CAD",currencyDisplay:"code"});
const kg = new Intl.NumberFormat("en-CA",{maximumFractionDigits:2});
const columns = [["volume","Projected sales",v=>kg.format(v)+" kg"],["revenue","Company revenue",v=>money.format(v)],
                 ["profit","Operating profit",v=>money.format(v)]];
function element(tag, content) {
  const node = document.createElement(tag);
  if (content !== undefined) node.textContent = content;
  return node;
}
try {
  const response = await fetch("./data.json");
  if (!response.ok) throw new Error("Run the local refresh to create dashboard data.");
  const data = await response.json();
  const baseline = project(data.products,data.fixedCost);
  byId("period").textContent = `Forecast ${data.forecastMonth} | Sales through ${data.asOf} | Synthetic data`;
  const inputs = new Map();
  for (const product of data.products) {
    const row = element("tr");
    const title = element("th",product.name);
    title.scope = "row";
    row.append(title,element("td",money.format(product.price)+"/kg"));
    const toggle = element("input");
    toggle.type = "checkbox";
    toggle.setAttribute("aria-label","Change price for "+product.name);
    const price = element("input");
    Object.assign(price,{type:"number",min:"0.01",step:"0.01",value:product.price.toFixed(2),disabled:true});
    price.setAttribute("aria-label","Scenario CAD per kg for "+product.name);
    for (const input of [toggle,price]) {
      input.addEventListener("input",render);
      const cell = element("td");
      cell.append(input);
      row.append(cell);
    }
    const quantity = element("td"), threshold = element("td");
    row.append(quantity,threshold);
    byId("products").append(row);
    inputs.set(product.code,{toggle,price,quantity,threshold,product});
  }
  function render() {
    const changes = {};
    let invalid = false;
    for (const [code,{toggle,price}] of inputs) {
      price.disabled = !toggle.checked;
      if (toggle.checked && price.validity.valid && price.valueAsNumber>0) changes[code]=price.valueAsNumber;
      else if (toggle.checked) invalid=true;
    }
    byId("error").hidden = !invalid;
    byId("error").textContent = invalid ? "Enter a positive price in cents. Invalid entries use the baseline price." : "";
    const scenario = project(data.products,data.fixedCost,changes);
    byId("metrics").replaceChildren(...columns.map(([k,label,format])=>{
      const cents = value => Math.round(value * 100);
      const delta = (cents(scenario[k]) - cents(baseline[k])) / 100;
      const card = element("article"); card.className = "metric";
      const change = element("p",(delta>0?"+":"")+format(delta)+" vs baseline");
      if (Math.abs(delta)>0.001) change.className=delta>0?"up":"down";
      card.append(element("h3",label),element("strong",format(scenario[k])),
                  element("p","Baseline "+format(baseline[k])),change);
      return card;
    }));
    for(const line of scenario.lines) {
      const item=inputs.get(line.code);
      item.quantity.textContent=kg.format(line.quantity)+" kg";
      item.threshold.textContent=line.lossLimit===null?"-":kg.format(line.lossLimit)+" kg";
    }
  }
  byId("reset").disabled=false;
  byId("reset").addEventListener("click",()=>{
    for(const {toggle,price,product} of inputs.values()) {
      toggle.checked=false;
      price.value=product.price.toFixed(2);
    }
    render();
  });
  const effects=data.products.map(p=>`${p.name} ${p.response}% sales per +1% price`).join(" | ");
  byId("assumptions").textContent=`${data.forecast.selected}. ${effects}. Volume loss limit holds unit cost and other products constant.`;
  render();
} catch (error) {
  byId("period").textContent="Forecast unavailable";
  byId("error").hidden=false;
  byId("error").textContent=error.message;
}
