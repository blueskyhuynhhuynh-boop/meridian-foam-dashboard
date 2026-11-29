import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {project} from "../docs/pricing.mjs";
const data = JSON.parse(readFileSync(new URL("../docs/data.json", import.meta.url)));
const [block,sheet,pack] = data.products;
const cases = [
  ["Blocks +0.25",{BLK:block.price+.25}],
  ["Sheets +0.30",{SHT:sheet.price+.30}],
  ["Blocks +0.25, sheets +0.30",{BLK:block.price+.25,SHT:sheet.price+.30}],
  ["Packaging -0.20",{PKG:pack.price-.20}],
  ["Reset",{}],
];
const baseline = project(data.products,data.fixedCost);
for (const [name,changes] of cases) {
  const actual = project(data.products,data.fixedCost,changes);
  let quantity=0,sales=0,expense=data.fixedCost;
  for (const p of data.products) {
    const price=Object.hasOwn(changes,p.code)?changes[p.code]:p.price;
    const lost=p.volume * (-p.response) * (price-p.price)/p.price;
    const demand=lost>=p.volume?0:p.volume-lost;
    quantity+=demand;
    sales+=demand*price;
    expense+=demand*p.cost;
  }
  assert.ok(Math.abs(actual.volume-quantity)<1e-8);
  assert.ok(Math.abs(actual.revenue-sales)<=.01);
  assert.ok(Math.abs(actual.profit-(sales-expense))<=.01);
  if (name==="Reset") assert.deepEqual(actual,baseline);
  console.log(name, actual.volume.toFixed(2), actual.revenue.toFixed(2), actual.profit.toFixed(2));
}
const synthetic = [{code:"A",volume:100,price:5,cost:3,response:-1},{code:"B",volume:200,price:4,cost:2,response:-.5}];
const single=project(synthetic,100,{A:6});
assert.equal(single.volume,280); assert.equal(single.revenue,1280); assert.equal(single.profit,540);
assert.ok(Math.abs(single.lines[0].lossLimit-100/3)<1e-8);
const double=project(synthetic,100,{A:6,B:4.8});
assert.equal(double.volume,260); assert.equal(double.revenue,1344); assert.equal(double.profit,644);
