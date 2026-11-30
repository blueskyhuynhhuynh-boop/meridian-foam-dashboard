import {createServer} from "node:http";
import {checkExecutive} from "./executive.mjs";
// Local Chrome smoke test and evidence captures for both generated runs.
import {spawn} from "node:child_process";
import {mkdir, mkdtemp, readFile, readdir, writeFile} from "node:fs/promises";
import {tmpdir} from "node:os";
import {join} from "node:path";
import assert from "node:assert/strict";

await mkdir("delivery",{recursive:true});
const profile=await mkdtemp(join(tmpdir(),"meridian-chrome-"));
const chrome=spawn(process.env.CHROME_PATH || "C:/Program Files/Google/Chrome/Application/chrome.exe",
  ["--headless=new","--remote-debugging-port=0","--user-data-dir="+profile,"--window-size=1360,1130","--no-first-run","--disable-dev-shm-usage","about:blank"],
  {windowsHide:true,stdio:"ignore"});
let socket, server;
async function localPreview() {
  const types={"index.html":"text/html","app.mjs":"text/javascript","pricing.mjs":"text/javascript",
    "charts.mjs":"text/javascript","style.css":"text/css","data.json":"application/json"};
  server=createServer(async (req,res)=>{
    const file=new URL(req.url,"http://localhost").pathname.slice(1)||"index.html";
    if(!Object.hasOwn(types,file)){res.writeHead(404).end();return;}
    try {
      const bytes=await readFile(join("docs",file));
      res.writeHead(200,{"Content-Type":types[file]+"; charset=utf-8"}).end(bytes);
    } catch {res.writeHead(500).end();}
  });
  await new Promise((resolve,reject)=>server.once("error",reject).listen(0,"127.0.0.1",resolve));
  return "http://127.0.0.1:"+server.address().port+"/";
}
try {
  let port;
  for(let i=0;i<500 && !port;i++) {
    try {port=(await readFile(join(profile,"DevToolsActivePort"),"utf8")).split("\n")[0]} catch {}
    assert.equal(chrome.exitCode,null,"Chrome exited before opening its debugging port");
    if(!port) await new Promise(r=>setTimeout(r,80));
  }
  assert.ok(port,"Chrome debugging port did not open");
  const [page]=await (await fetch("http://127.0.0.1:"+port+"/json/list")).json();
  socket=new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((resolve,reject)=>{socket.addEventListener("open",resolve,{once:true});socket.addEventListener("error",reject,{once:true})});
  const calls=new Map(), errors=[];
  let id=0, payload;
  function call(method,params={}) {
    const key=++id;
    return new Promise((resolve,reject)=>{
      calls.set(key,{resolve,reject});
      socket.send(JSON.stringify({id:key,method,params}));
    });
  }
  socket.addEventListener("message",event=>{
    const msg=JSON.parse(event.data);
    if(msg.id && calls.has(msg.id)){
      const {resolve,reject}=calls.get(msg.id); calls.delete(msg.id);
      if(msg.error) reject(new Error(msg.error.message)); else resolve(msg.result);
    }
    if(msg.method==="Runtime.exceptionThrown") errors.push(msg.params.exceptionDetails.text);
    if(msg.method==="Fetch.requestPaused"){
      void call("Fetch.fulfillRequest",{requestId:msg.params.requestId,responseCode:200,
        responseHeaders:[{name:"Content-Type",value:"application/json"}],body:payload.toString("base64")}).catch(e=>errors.push(e.message));
    }
  });
  await call("Page.enable");
  await call("Runtime.enable");
  const live=process.argv.includes("--live");
  if(!live) await call("Fetch.enable",{patterns:[{urlPattern:"*/data.json"}]});
  async function evaluate(expression) {
    const result=await call("Runtime.evaluate",{expression,returnByValue:true});
    assert.ok(!result.exceptionDetails,result.exceptionDetails?.text);
    return result.result.value;
  }
  const site=live?"https://blueskyhuynhhuynh-boop.github.io/meridian-foam-dashboard/":await localPreview();
  const active=JSON.parse(await readFile("docs/data.json","utf8")).runId;
  for(const folder of (live?[active]:(await readdir("work/runs")).filter(name=>/^\d{8}T\d{6}-[a-f\d]{8}$/.test(name)).sort())){
    const path=join("work/runs",folder);
    const log=JSON.parse(await readFile(join(path,"run.json"),"utf8"));
    if(log.status!=="PASS") continue;
    payload=await readFile(join(path,"dashboard.json"));
    const data=JSON.parse(payload);
    await call("Page.navigate",{url:site+"?run="+folder});
    for(let i=0;i<250;i++){
      if(await evaluate("document.querySelectorAll('.metric').length===4 && location.search.includes("+JSON.stringify(folder)+")")) break;
      await new Promise(r=>setTimeout(r,80));
    }
    assert.equal(await evaluate("document.querySelectorAll('.metric').length"),4);
    if(folder===active){
      await checkExecutive(evaluate,call,data,live?null:async width=>{
        const shot=await call("Page.captureScreenshot",{format:"png",captureBeyondViewport:false});
        await writeFile("delivery/executive-"+width+".png",Buffer.from(shot.data,"base64"));
      });
      console.log(live?"LIVE":"LOCAL","PASS executive views, sensitivity samples, edge prices, reset and widths 1360/375/320");
    }
    const metrics="Array.from(document.querySelectorAll('.metric strong'),n=>n.textContent).join('|')";
    const base=await evaluate(metrics);
    assert.ok(base.includes("kg"));
    assert.equal(await evaluate("document.querySelectorAll('#products tr').length"),3);
    const quantities="Array.from(document.querySelectorAll('#products tr'),r=>r.cells[4].textContent)";
    const baselineLines=await evaluate(quantities);
    const baselineInputs=await evaluate("Array.from(document.querySelectorAll('input[type=number]'),n=>n.value)");
    for(const [i,delta] of [[0,.25],[1,.30]]){
      const value=(data.products[i].price+delta).toFixed(2);
      await evaluate(`(()=>{const row=document.querySelectorAll('#products tr')[${i}];row.querySelector('[type=checkbox]').click();const input=row.querySelector('[type=number]');input.value='${value}';input.dispatchEvent(new Event('input',{bubbles:true}));})()`);
      assert.notEqual(await evaluate(metrics),base);
      const current=await evaluate(quantities);
      assert.deepEqual(current.slice(i+1),baselineLines.slice(i+1));
      const inactive=await evaluate("Array.from(document.querySelectorAll('input[type=number]'),n=>[n.disabled,n.value])");
      assert.deepEqual(inactive.slice(i+1),baselineInputs.slice(i+1).map(v=>[true,v]));
    }
    const shot=await call("Page.captureScreenshot",{format:"png",captureBeyondViewport:false});
    if(!live) await writeFile(join(path,"dashboard.png"),Buffer.from(shot.data,"base64"));
    await evaluate("document.querySelector('#products tr input[type=checkbox]').click()");
    assert.equal((await evaluate(quantities))[0],baselineLines[0]);
    assert.notEqual((await evaluate(quantities))[1],baselineLines[1]);
    assert.ok(await evaluate("document.querySelector('#products tr input[type=number]').disabled"));
    await evaluate("document.getElementById('reset').click()");
    assert.equal(await evaluate(metrics),base);
    assert.equal(await evaluate("document.querySelectorAll('input[type=checkbox]:checked').length"),0);
    assert.deepEqual(await evaluate("Array.from(document.querySelectorAll('input[type=number]'),n=>n.value)"),baselineInputs);
    console.log(folder,"single and combined changes, unchanged products, toggle-off, reset and screenshot PASS");
  }
  if(!live) {
    // Separate browser fixture for negative and zero starting denominators and a zero-volume product.
    const fixture=JSON.parse(await readFile("docs/data.json","utf8"));
    fixture.products.forEach((p,i)=>{p.volume=i===0?100:0;p.price=5;p.cost=3;p.response=-1.4;});
    for(const fixed of [200,400]){
      fixture.fixedCost=fixed;payload=Buffer.from(JSON.stringify(fixture));
      await call("Page.navigate",{url:site+"?fixture="+fixed});
      for(let i=0;i<80;i++){
        if(await evaluate("location.search==='?fixture="+fixed+"' && !!document.querySelector('#sensitivity svg')")) break;
        await new Promise(r=>setTimeout(r,80));
      }
      assert.ok((await evaluate("document.querySelector('.metric small').textContent")).includes(fixed===200?"zero baseline":"negative baseline"));
      await evaluate("(()=>{const boxes=document.querySelectorAll('[type=checkbox]'),n=document.querySelectorAll('[type=number]');for(const i of [0,1]){boxes[i].click();n[i].value='4.9';n[i].dispatchEvent(new Event('input'));}})()");
      assert.ok((await evaluate("document.querySelector('#insights').textContent")).includes("Revenue rises while operating profit falls"));
      assert.ok((await evaluate("document.querySelector('#risk').textContent")).includes("No baseline volume"));
    }
    console.log("PASS zero/negative starting profit, zero-volume risk and revenue/profit divergence");
  }
  assert.deepEqual(errors,[]);
} finally {
  server?.close();
  socket?.close();
  chrome.kill();
}
