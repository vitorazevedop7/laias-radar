"""Grava o passeio pelo LAIAS Radar (Chrome headless + DevTools Protocol).

Uma thread tira capturas sem parar (conexão CDP própria); a principal executa o roteiro.
Saída: frames JPEG + frames.json (instantes) + markers.json (início de cada cena).
"""
import base64
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request

import websocket

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
OUT, PROF = sys.argv[1], sys.argv[2]
os.makedirs(f"{OUT}/frames", exist_ok=True)
W, H = 1440, 900
PORT = 9334

CURSOR_JS = r"""
(() => {
  if (document.getElementById('demo-cursor')) return;
  const c = document.createElement('div');
  c.id = 'demo-cursor';
  c.innerHTML = '<svg width="26" height="26" viewBox="0 0 24 24"><path d="M4 2l15 9.5-6.6 1.4 3.9 7.4-2.9 1.5-3.9-7.4L4 19z" fill="#fff" stroke="#12312b" stroke-width="1.4" stroke-linejoin="round"/></svg>';
  Object.assign(c.style, {position:'fixed', left:'0', top:'0', zIndex:2147483647, pointerEvents:'none',
    transform:`translate(${window.__cx||720}px, ${window.__cy||450}px)`, transition:'transform 0.7s cubic-bezier(.2,.7,.2,1)',
    filter:'drop-shadow(0 2px 4px rgba(18,49,43,.35))'});
  document.documentElement.appendChild(c);
  const r = document.createElement('div');
  r.id = 'demo-ripple';
  Object.assign(r.style, {position:'fixed', zIndex:2147483646, pointerEvents:'none', width:'44px', height:'44px',
    marginLeft:'-22px', marginTop:'-22px', borderRadius:'50%', border:'2px solid #0f766e', opacity:'0'});
  document.documentElement.appendChild(r);
})();
"""


class CDP:
    def __init__(self, url):
        self.ws = websocket.create_connection(url, timeout=120, max_size=None)
        self.n = 0

    def __call__(self, method, **params):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": method, "params": params}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get("id") == self.n:
                if "error" in m:
                    raise RuntimeError(f"{method}: {m['error']}")
                return m.get("result", {})


chrome = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={PORT}", f"--user-data-dir={PROF}",
                           "--hide-scrollbars", "--force-device-scale-factor=1", f"--window-size={W},{H}", "about:blank"])
frames, markers = [], []
stop = threading.Event()
try:
    for _ in range(100):
        try:
            tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json"))
            break
        except Exception:
            time.sleep(0.2)
    url = [t for t in tabs if t["type"] == "page"][0]["webSocketDebuggerUrl"]
    cmd, cap = CDP(url), CDP(url)
    cmd("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=1, mobile=False)
    cmd("Page.enable")
    cap("Page.enable")

    def js(expr):
        r = cmd("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True)
        return r.get("result", {}).get("value")

    def load(u, wait=6.0):
        cmd("Page.navigate", url=u)
        time.sleep(wait)
        js(CURSOR_JS)

    t0 = [None]

    def capture():
        i = 0
        cap.ws.send(json.dumps({"id": 900001, "method": "Page.startScreencast", "params": {
            "format": "jpeg", "quality": 88, "maxWidth": W, "maxHeight": H, "everyNthFrame": 1}}))
        cap.ws.settimeout(0.5)
        while not stop.is_set():
            try:
                m = json.loads(cap.ws.recv())
            except Exception:
                continue
            if m.get("method") != "Page.screencastFrame":
                continue
            p = m["params"]
            t = time.time() - t0[0]
            with open(f"{OUT}/frames/{i:05d}.jpg", "wb") as f:
                f.write(base64.b64decode(p["data"]))
            frames.append(t)
            i += 1
            cap.ws.send(json.dumps({"id": 900002 + i, "method": "Page.screencastFrameAck",
                                    "params": {"sessionId": p["sessionId"]}}))

    def mark(name):
        markers.append({"name": name, "t": round(time.time() - t0[0], 3)})
        print("cena", name, markers[-1]["t"], flush=True)

    pos = [720, 450]

    def move(x, y, settle=0.8):
        pos[0], pos[1] = x, y
        js(f"window.__cx={x};window.__cy={y};document.getElementById('demo-cursor').style.transform='translate({x}px,{y}px)'")
        cmd("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)
        time.sleep(settle)

    def center(sel, idx=0):
        return js(f"""(() => {{ const e=[...document.querySelectorAll({json.dumps(sel)})][{idx}]; if(!e) return null;
            e.scrollIntoView({{block:'nearest'}}); const b=e.getBoundingClientRect();
            return [Math.round(b.left+Math.min(b.width/2, 160)), Math.round(b.top+b.height/2)]; }})()""")

    def click(sel, idx=0, after=1.0):
        c = center(sel, idx)
        if not c:
            raise RuntimeError(f"não achei {sel}")
        move(*c)
        js(f"(() => {{ const r=document.getElementById('demo-ripple'); r.style.left='{c[0]}px'; r.style.top='{c[1]}px';"
           "r.animate([{opacity:.9,transform:'scale(.4)'},{opacity:0,transform:'scale(1.4)'}],{duration:500}); })()")
        for t in ("mousePressed", "mouseReleased"):
            cmd("Input.dispatchMouseEvent", type=t, x=c[0], y=c[1], button="left", clickCount=1)
        time.sleep(after)

    def scroll_to(y_expr, wait=1.6):
        js(f"window.scrollTo({{top: {y_expr}, behavior: 'smooth'}})")
        time.sleep(wait)

    def key(k, code, vk):
        cmd("Input.dispatchKeyEvent", type="keyDown", key=k, code=code, windowsVirtualKeyCode=vk)
        cmd("Input.dispatchKeyEvent", type="keyUp", key=k, code=code, windowsVirtualKeyCode=vk)

    # --- Roteiro ---------------------------------------------------------------
    load("http://localhost:5173/")
    t0[0] = time.time()
    th = threading.Thread(target=capture, daemon=True)
    th.start()

    mark("abertura")
    move(400, 600, 1.2)
    time.sleep(2.0)
    click("a.btn.primary[href='#radar']", after=2.2)

    mark("radar")
    time.sleep(1.0)
    click(".kind-tab", 1, after=1.6)   # Artigos
    click(".kind-tab", 3, after=1.6)   # Notícias
    click(".kind-tab", 0, after=1.2)   # Tudo
    click(".chips .chip", 5, after=1.8)  # um tema
    click(".chips .chip", 0, after=1.2)  # todos
    scroll_to("document.querySelector('#radar .rows').getBoundingClientRect().top + scrollY - 140", 1.6)

    mark("item")
    click("#radar li button.row", 1, after=2.4)
    js("document.querySelector('.drawer').scrollTo({top: document.querySelector('.drawer .summary').offsetTop - 120, behavior:'smooth'})")
    time.sleep(3.2)

    mark("rascunho")
    js("document.querySelector('.drawer').scrollTo({top: document.querySelector('.drawer .gen').offsetTop - 200, behavior:'smooth'})")
    time.sleep(1.4)
    before = js("document.querySelectorAll('.drawer .draft').length")
    click(".drawer .gen button", 1, after=0.2)  # Legenda
    mark("gerando")
    for _ in range(120):
        if js("document.querySelectorAll('.drawer .draft').length") > before:
            break
        time.sleep(0.25)
    mark("gerado")
    time.sleep(0.6)
    js("document.querySelector('.drawer').scrollTo({top: document.querySelector('.drawer .draft').offsetTop - 140, behavior:'smooth'})")
    time.sleep(3.0)
    c = center(".drawer .draft select.status")
    move(*c)
    js("document.querySelector('.drawer .draft select.status').focus()")
    key("ArrowDown", "ArrowDown", 40)  # Rascunho -> Revisado
    time.sleep(2.4)
    draft_id = js("1")  # só para manter o ritmo
    key("Escape", "Escape", 27)
    time.sleep(1.2)

    mark("fontes")
    scroll_to("document.querySelector('#fontes').getBoundingClientRect().top + scrollY - 24", 2.0)
    move(900, 520, 1.0)
    time.sleep(1.2)
    click("#fontes .btn.primary", after=2.2)  # Adicionar fonte
    time.sleep(1.2)
    key("Escape", "Escape", 27)
    time.sleep(1.0)

    mark("visitante")
    load("http://localhost:8001/", wait=4.0)
    mark("visitante_ok")
    move(360, 760, 1.2)
    time.sleep(3.5)
    mark("fim")
finally:
    stop.set()
    time.sleep(1.0)
    json.dump(frames, open(f"{OUT}/frames.json", "w"))
    json.dump(markers, open(f"{OUT}/markers.json", "w"), indent=1)
    chrome.terminate()
    print("frames", len(frames))
