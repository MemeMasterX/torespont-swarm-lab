"""Exercise the vote/receipt flow with Chrome and ChromeDriver on a Swarm runner."""
import json
import os
import shutil
import subprocess
import tempfile
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

from local import freeport


def verify(condition, message):
    if not condition:
        raise AssertionError(message)


def exercise(driver, width, chrome):
    def req(method, path, data=None):
        body = None if data is None else json.dumps(data).encode()
        r = Request(driver + path, data=body, method=method, headers={"Content-Type":"application/json"})
        with urlopen(r, timeout=20) as response:
            return json.load(response)["value"]

    options = {"args":["--headless=new", "--no-sandbox", "--disable-dev-shm-usage",
                        f"--window-size={width},880"], "binary":chrome}
    session = req("POST", "/session", {"capabilities":{"alwaysMatch":{
        "browserName":"chrome", "goog:chromeOptions":options}}})
    prefix = "/session/" + session["sessionId"]
    def js(code):
        return req("POST", prefix + "/execute/sync", {"script":code, "args":[]})
    def wait(code):
        end = time.monotonic() + 15
        while time.monotonic() < end:
            result = js("return " + code)
            if result:
                return result
            time.sleep(.15)
        raise RuntimeError("A böngészőben nem teljesült: " + code)
    try:
        if width < 600:
            req("POST", prefix + "/goog/cdp/execute", {"cmd":"Emulation.setDeviceMetricsOverride",
                "params":{"width":width,"height":844,"deviceScaleFactor":1,"mobile":True}})
        req("POST", prefix + "/url", {"url":"http://127.0.0.1:8080/"})
        wait("document.querySelector('#status').dataset.up === 'yes'")
        wait("document.querySelector('#store-status').textContent.includes('frissítve')")
        verify(js("return document.documentElement.scrollWidth <= window.innerWidth"), "Vízszintes túlcsordulás.")
        js("document.querySelector('input[value=changed]').click(); document.querySelector('#submit').click()")
        key = wait("document.querySelector('#receipt-id').textContent")
        js("document.querySelector('#read').click()")
        wait("document.querySelector('#reader').textContent.startsWith('API ')")
        req("POST", prefix + "/refresh", {})
        verify(wait("document.querySelector('#receipt-id').textContent") == key, "Az újratöltés másik nyugtát adott.")
        print(f"PASS  {width}px széles nézet: szavazat, nyugta, visszaolvasás és oldalfrissítés.")
    finally:
        req("DELETE", prefix)


if __name__ == "__main__":
    chrome = os.environ.get("CHROME_BIN") or shutil.which("google-chrome") or shutil.which("chromium")
    driver_bin = shutil.which("chromedriver")
    if not driver_bin and os.environ.get("CHROMEWEBDRIVER"):
        candidate = os.path.join(os.environ["CHROMEWEBDRIVER"], "chromedriver")
        if os.access(candidate, os.X_OK):
            driver_bin = candidate
    if not chrome or not driver_bin:
        raise SystemExit("A böngészőpróbához Chrome és a hozzá tartozó ChromeDriver szükséges.")
    port = freeport()
    driver = f"http://127.0.0.1:{port}"
    with tempfile.TemporaryFile() as log:
        proc = subprocess.Popen([driver_bin, f"--port={port}"], stdout=log, stderr=log)
        try:
            for _ in range(100):
                try:
                    with urlopen(driver + "/status", timeout=1):
                        break
                except URLError:
                    time.sleep(.1)
            for width in [1280,390]:
                exercise(driver,width,chrome)
        finally:
            proc.terminate()
            proc.wait(timeout=10)
