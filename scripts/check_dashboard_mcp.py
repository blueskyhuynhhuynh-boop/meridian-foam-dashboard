"""Check the synthetic Price Desk through the configured Chrome MCP server."""
import json
import os
from pathlib import Path
import subprocess
import threading
from collections import deque

ROOT = Path(__file__).resolve().parents[1]


def main():
    config = json.loads((ROOT / ".mcp.json").read_text())["mcpServers"]["chrome-devtools"]
    environment = dict(os.environ, **config["env"])
    args = [config["command"], *config["args"], "--filesystem-root=" + str(ROOT / "work")]
    process = subprocess.Popen(args, cwd=ROOT, env=environment, stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, text=True, encoding="utf-8",
                               creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    inbox = deque()
    arrived = threading.Condition()
    def receive():
        for line in process.stdout:
            with arrived:
                inbox.append(json.loads(line))
                arrived.notify()
    threading.Thread(target=receive, daemon=True).start()
    request_id = 0
    def rpc(method, params=None, notify=False):
        nonlocal request_id
        request_id += 1
        request = {"jsonrpc":"2.0", "method":method, "params":params or {}}
        if not notify:
            request["id"] = request_id
        process.stdin.write(json.dumps(request)+"\n")
        process.stdin.flush()
        if notify:
            return
        with arrived:
            while True:
                if not arrived.wait_for(lambda: bool(inbox), timeout=75):
                    raise TimeoutError(method)
                message = inbox.popleft()
                if message.get("id") == request_id:
                    if "error" in message:
                        raise RuntimeError(message["error"])
                    return message["result"]

    try:
        info = rpc("initialize", {"protocolVersion":"2024-11-05", "capabilities":{},
                   "clientInfo":{"name":"meridian-local-check","version":"1"}})
        rpc("notifications/initialized", notify=True)
        schemas = {tool["name"]:tool["inputSchema"] for tool in rpc("tools/list")["tools"]}
        trace = []
        def call(name, **arguments):
            result = rpc("tools/call", {"name":name, "arguments":arguments})
            messages = [item.get("text","") for item in result.get("content",[]) if item["type"]=="text"]
            if result.get("isError"):
                raise RuntimeError(name + ": " + " ".join(messages))
            trace.append(name)
            return "\n".join(messages)

        pages = call("list_pages")
        page = 1 if "1:" in pages else 0
        def page_call(name, **kwargs):
            if "pageId" in schemas[name]["properties"]:
                kwargs["pageId"] = page
            return call(name, **kwargs)

        page_call("navigate_page", url="http://127.0.0.1:8000/")
        if "wait_for" in schemas:
            page_call("wait_for", text=["Reset prices"])
        screenshot = ROOT / "work" / "mcp-dashboard.png"
        observed = page_call("evaluate_script", function="""async () => {
          for (let i=0;i<30 && document.querySelectorAll('.metric').length!==3;i++)
            await new Promise(resolve=>setTimeout(resolve,100));
          const read = () => document.querySelectorAll('.metric strong')[2]?.textContent;
          const before=read();
          const rows=[...document.querySelectorAll('#products tr')];
          const change=(index,value)=>{
            rows[index].querySelector('input[type=checkbox]').click();
            const entry=rows[index].querySelector('input[type=number]');
            entry.value=value;
            entry.dispatchEvent(new Event('input',{bubbles:true}));
            return read();
          };
          const one=change(0,'3.82'), two=change(1,'5.13');
          return {before,one,two};
        }""")
        for text in ("10,195.50","11,103.87","11,646.95"):
            if text not in observed:
                raise AssertionError("Missing dashboard outcome " + text)
        page_call("take_screenshot", filePath=str(screenshot), fullPage=True)
        reset = page_call("evaluate_script", function="""() => {
          document.querySelector('#reset').click();
          return {profit:document.querySelectorAll('.metric strong')[2].textContent,
                  deltas:[...document.querySelectorAll('.metric p:last-child')].map(x=>x.textContent)};
        }""")
        if "10,195.50" not in reset or "CAD\u00a00.00" not in reset.replace("CAD ", "CAD\u00a0"):
            raise AssertionError("Reset did not restore baseline and zero delta")
        errors = page_call("list_console_messages", types=["error"])
        if "no console messages found" not in errors.casefold() and "0 of 0" not in errors:
            raise AssertionError(errors)
        if not screenshot.is_file():
            raise AssertionError("Missing MCP screenshot")
        evidence = {"status":"PASS", "server":info["serverInfo"], "calls":trace,
                    "scenario":observed,"reset":reset,"console_errors":0,
                    "screenshot":"work/mcp-dashboard.png"}
        (ROOT/"work"/"mcp-evidence.json").write_text(json.dumps(evidence,indent=2)+"\n",encoding="utf-8")
        print("MCP scenario, reset, console and screenshot PASS")
    finally:
        process.stdin.close()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.terminate()


if __name__ == "__main__":
    main()
