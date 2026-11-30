// Browser checks run against the rendered UI and a separate calculation of the expected values.
import assert from "node:assert/strict";
const fmt=v=>v.toLocaleString("en-CA",{minimumFractionDigits:2,maximumFractionDigits:2});
export async function checkExecutive(evaluate,call,data,saveShot) {
  const snapshot=()=>evaluate(`Object.fromEntries(["metrics","bridge","volume","sensitivity","insights","risk"].map(k=>[k,document.getElementById(k).innerHTML]))`);
  async function price(i,v) {
    await evaluate(`(()=>{const row=document.querySelectorAll("#products tr")[${i}],box=row.querySelector("[type=checkbox]"),field=row.querySelector("[type=number]");if(!box.checked)box.click();field.value=${JSON.stringify(String(v))};field.dispatchEvent(new Event("input",{bubbles:true}));})()`);
  }
  const reset=()=>evaluate("document.getElementById('reset').click()");
  const rows=id=>evaluate(`Array.from(document.querySelectorAll('#${id} tbody tr'),r=>Array.from(r.cells,c=>c.textContent))`);
  const calc=(prices)=>data.products.map((p,i)=>{
    const v=prices[i]??p.price,q=Math.max(0,p.volume*(1+p.response*(v-p.price)/p.price));
    return {q,revenue:v*q,c:(v-p.cost)*q,delta:(v-p.cost)*q-(p.price-p.cost)*p.volume};
  });
  async function compare(prices,selected=0) {
    const lines=calc(prices),sum=key=>lines.reduce((a,l)=>a+l[key],0),profit=sum("c")-data.fixedCost;
    const metrics=await evaluate("Array.from(document.querySelectorAll('.metric strong'),e=>e.textContent)");
    assert.deepEqual(metrics,["CAD "+fmt(profit),"CAD "+fmt(sum("revenue")),fmt(sum("q"))+" kg",sum("revenue")?fmt(profit/sum("revenue")*100)+"%":"Undefined"]);
    const steps=await rows("bridge"), volumes=await rows("volume");
    let running=calc([]).reduce((a,l)=>a+l.c,-data.fixedCost);
    lines.forEach((l,i)=>{
      running+=l.delta;
      assert.equal(steps[i+1][1],(l.delta>0?"+":"")+fmt(l.delta));
      assert.equal(steps[i+1][2],fmt(running));
      assert.equal(volumes[i][2],fmt(l.q));
    });
    assert.equal(steps.at(-1)[2],fmt(profit));
    const samples=await rows("sensitivity");
    for(const [priceText,profitText] of samples) {
      const overrides=prices.slice();overrides[selected]=Number(priceText.replaceAll(",",""));
      assert.equal(profitText,fmt(calc(overrides).reduce((a,l)=>a+l.c,-data.fixedCost)));
    }
    assert.equal(samples.filter(r=>r[2].includes("Baseline")).length,1);
    assert.equal(samples.find(r=>r[2].includes("Current"))[1],fmt(profit));
    const changed=lines.filter((l,i)=>prices[i]!=null&&prices[i]!==data.products[i].price);
    assert.equal(await evaluate("document.querySelectorAll('#risk article').length"),changed.length);
    if(changed.length) {
      const profitDiff=profit-(calc([]).reduce((a,l)=>a+l.c,-data.fixedCost));
      assert.ok((await evaluate("document.querySelector('#insights').textContent")).includes(fmt(profitDiff)));
    }
  }
  await reset();const initial=await snapshot();
  const a=Number((data.products[0].price+.25).toFixed(2)),b=Number((data.products[1].price+.30).toFixed(2));
  await price(0,a);await compare([a]);
  await price(1,b);await compare([a,b]);
  await evaluate("document.querySelector('#selected').selectedIndex=1;document.querySelector('#selected').dispatchEvent(new Event('change'))");
  await compare([a,b],1);
  for(const width of [1360,375,320]) {
    await call("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:false});
    assert.ok(await evaluate("document.documentElement.scrollWidth<=innerWidth && [...document.querySelectorAll('button,input,select,svg')].every(e=>e.getBoundingClientRect().right<=innerWidth && e.getBoundingClientRect().left>=0)"),"Overflow at "+width);
    if(saveShot && width!==320) await saveShot(width);
  }
  await call("Emulation.clearDeviceMetricsOverride");
  await evaluate("document.querySelector('#products [type=checkbox]').click()");await compare([,b],1);
  await reset();assert.deepEqual(await snapshot(),initial);
  await price(0,.01);await compare([.01]);
  assert.ok((await evaluate("document.querySelector('#risk').textContent")).includes("No positive unit contribution"));
  const high=data.products.map(p=>Math.ceil(p.price*(1-1/p.response))+1);
  for(const [i,v] of high.entries()) await price(i,v);
  await compare(high);
  assert.ok((await evaluate("document.querySelector('#insights').textContent")).includes("exceeds"));
  await reset();assert.deepEqual(await snapshot(),initial);
}
