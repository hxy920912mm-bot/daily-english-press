# -*- coding: utf-8 -*-
"""首页实测：390 宽移动视口 + 1280 桌面；溢出、卡片数、搜索/筛选、PWA。"""
import base64, json, subprocess, sys, tempfile, time, urllib.request, urllib.parse
import websocket

CHROME = "/usr/local/bin/chromium"
ARG = sys.argv[1]
PAGE = ARG if ARG.startswith("http") else "file://" + urllib.parse.quote(ARG)
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 9380
OUT = sys.argv[3] if len(sys.argv) > 3 else "/tmp/site_shot"
prof = tempfile.mkdtemp(prefix="sitecheck_")
proc = subprocess.Popen([CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
                         "--remote-debugging-port=%d" % PORT, "--remote-allow-origins=*",
                         "--user-data-dir=" + prof, "about:blank"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
ws = None
try:
    for _ in range(60):
        try:
            tabs = json.load(urllib.request.urlopen("http://127.0.0.1:%d/json" % PORT, timeout=1))
            t = [x for x in tabs if x.get("type") == "page"][0]
            ws = websocket.create_connection(t["webSocketDebuggerUrl"], timeout=30)
            break
        except Exception:
            time.sleep(0.3)
    if ws is None:
        raise SystemExit("CDP connect failed")
    mid = [0]
    errors = []

    def send(m, **p):
        mid[0] += 1
        ws.send(json.dumps({"id": mid[0], "method": m, "params": p}))
        while True:
            r = json.loads(ws.recv())
            if r.get("method") == "Runtime.exceptionThrown":
                errors.append(str(r["params"]["exceptionDetails"].get("text")))
            if r.get("method") == "Log.entryAdded" and r["params"]["entry"].get("level") == "error":
                errors.append(r["params"]["entry"].get("text"))
            if r.get("id") == mid[0]:
                return r

    def js(e):
        r = send("Runtime.evaluate", expression=e, returnByValue=True)
        return r.get("result", {}).get("result", {}).get("value")

    def shot(name):
        h = js("document.documentElement.scrollHeight")
        r = send("Page.captureScreenshot", format="png", captureBeyondViewport=True,
                 clip={"x": 0, "y": 0, "width": 390 if name.startswith("m") else 1280, "height": min(h, 6000), "scale": 1})
        open("%s-%s.png" % (OUT, name), "wb").write(base64.b64decode(r["result"]["data"]))

    send("Page.enable"); send("Runtime.enable"); send("Log.enable")
    send("Emulation.setDeviceMetricsOverride", width=390, height=844, deviceScaleFactor=2, mobile=True)
    send("Page.navigate", url=PAGE); time.sleep(1.8)
    print("mobile viewport:", js("innerWidth+'x'+innerHeight"))
    print("mobile scrollWidth:", js("document.documentElement.scrollWidth"))
    print("mobile overflow elems:", js("""[...document.querySelectorAll('body *')].filter(e=>e.getBoundingClientRect().right>innerWidth+1).slice(0,6).map(e=>e.tagName+'.'+e.className+'@'+Math.round(e.getBoundingClientRect().right)).join(' | ')"""))
    print("cards:", js("document.querySelectorAll('.a-card').length"), "stats:", js("[...document.querySelectorAll('.stat b')].map(e=>e.textContent).join('/')"))
    print("search test:", js("""(function(){var q=document.getElementById('q');q.value='睡眠';q.dispatchEvent(new Event('input'));var n=[...document.querySelectorAll('.a-card')].filter(c=>c.style.display!=='none').length;q.value='';q.dispatchEvent(new Event('input'));return n;})()"""))
    print("filter 科技:", js("""(function(){document.querySelector('.cat-btn[data-cat="科技"]').click();var n=[...document.querySelectorAll('.a-card')].filter(c=>c.style.display!=='none').length;document.querySelector('.cat-btn[data-cat="全部"]').click();return n;})()"""))
    print("sw:", js("navigator.serviceWorker ? 'supported' : 'no'"))
    print("links:", js("""[...document.querySelectorAll('a')].filter(a=>a.getAttribute('href')&&!a.getAttribute('href').startsWith('#')&&!a.getAttribute('href').startsWith('http')).map(a=>a.getAttribute('href')).slice(0,5).join(' | ')"""))
    shot("m")
    send("Emulation.setDeviceMetricsOverride", width=1280, height=900, deviceScaleFactor=1, mobile=False)
    send("Page.navigate", url=PAGE); time.sleep(1.5)
    print("desktop scrollWidth:", js("document.documentElement.scrollWidth"))
    print("desktop grid cols:", js("getComputedStyle(document.getElementById('grid')).gridTemplateColumns.split(' ').length"))
    shot("d")
    print("console errors:", errors[:5] or "none")
finally:
    try:
        ws.close()
    except Exception:
        pass
    proc.terminate()
