"""Optional local integration tests. Run from the extracted source."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import uuid


def symbols(root):
    env = {k:v for k,v in os.environ.items() if k.upper() in
           {"TEMP","TMP","FORGEPAD_HOME","PYTHONPATH","PYTHONDONTWRITEBYTECODE","SYSTEMROOT","PATH"}}
    args = [sys.executable, str(Path(__file__).with_name("readonly_mcp.py")),
            "--root", str(root), "--allow-symbols"]
    with subprocess.Popen(args, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True, encoding="utf-8") as p:
        timer = threading.Timer(35, p.kill)
        timer.start()
        def request(i, method, params):
            msg = dict(jsonrpc="2.0", method=method, params=params)
            if i:
                msg["id"] = i
            print(json.dumps(msg), file=p.stdin, flush=True)
            if i:
                reply = json.loads(p.stdout.readline())
                assert reply["id"] == i
                return reply["result"]
        try:
            request(1, "initialize", dict(protocolVersion="2025-06-18", capabilities={},
                                           clientInfo=dict(name="check",version="1")))
            request(None, "notifications/initialized", {})
            tools = request(2, "tools/list", {})
            assert [tool["name"] for tool in tools["tools"]] == ["search_symbols"]
            r = request(3, "tools/call", dict(name="search_symbols", arguments={"query":"demo_function"}))
            assert not r.get("isError") and "demo.py" in str(r) and "body_marker" not in str(r)
            print("MCP stdio discovery and symbol scope passed", flush=True)
        finally:
            p.stdin.close()
            p.wait()
            timer.cancel()


def browser():
    import playwright
    from forgepad import Proposal
    from forgepad.report import preview
    html = preview(Proposal("demo.py","old\n","<script>bad()</script>\n"))
    script = """
const {chromium}=require(process.argv[1]);
const assert=require('node:assert/strict');
(async()=>{
 const app=await chromium.launch({channel:process.platform==='linux'?'chrome':'msedge',chromiumSandbox:true,headless:true,
   args:['--disable-background-networking','--disable-sync']});
 try {
   const page=await app.newPage({offline:true,javaScriptEnabled:false});
   await page.setContent(require('node:fs').readFileSync(0,'utf8'));
   assert.equal(await page.locator('script').count(),0);
   assert.match(await page.locator('pre').innerText(),/<script>/);
   await page.locator('summary').click();
   assert.equal(await page.locator('pre').isVisible(),false);
   console.log('Offline browser preview, escaping and disclosure passed');
 } finally {await app.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
"""
    driver = Path(playwright.__file__).parent/"driver"/"package"
    subprocess.run(["node","-e",script,str(driver)],input=html.encode(),check=True,timeout=50)


def docker_check(root):
    from forgepad import Client
    from forgepad.container_check import docker_validator
    (root/"tests").mkdir()
    (root/"tests"/"test_demo.py").write_text(
        "import unittest, os, demo\n"
        "class TestDemo(unittest.TestCase):\n"
        "    def test_value(self):\n"
        "        self.assertEqual(os.getuid(), 65534)\n"
        "        self.assertEqual(demo.demo_function(), 42)\n")
    with Client(root, state=root.parent/"state") as client:
        validate = docker_validator(client._project, "demo.py")
        if not validate((root/"demo.py").read_text()):
            raise RuntimeError("Expected the original test to fail")
        if validate("def demo_function(): return 42"):
            raise RuntimeError("Docker check failed")
        print("Docker negative and positive controls passed")


def main():
    if not __debug__:
        raise RuntimeError("Run this check with assertions enabled")
    temp = Path(tempfile.gettempdir())/uuid.uuid4().hex
    temp.mkdir()
    try:
        os.environ["FORGEPAD_HOME"] = str(temp/"state")
        root = temp/"sample"
        root.mkdir()
        (root/"demo.py").write_text("def demo_function(): return 'body_marker'")
        if sys.argv[1:] == ["docker"]:
            return docker_check(root)
        if "browser" not in sys.argv:
            symbols(root)
        if "mcp" not in sys.argv:
            browser()
    finally:
        shutil.rmtree(temp)


if __name__ == "__main__":
    main()
