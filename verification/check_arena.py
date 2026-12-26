"""Tests for the standalone Signal Lab page.

    python -m verification.check_arena [PAGE] [--browser | --browser-only] [--shots=DIR]

The browser pass clicks every control on the live tab and gives the files a
visitor would download to Icarus, Yosys, GTKWave's VCD reader and the certificate
checker. It runs offline, so any network use fails.
"""
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
import base64, hashlib, json, os, re, shutil, subprocess, sys, tempfile

LINKS = ("https://github.com/Elgoghel/tt-protocol-emulator", "https://elgoghel.github.io/tt-protocol-emulator/")
# V3 features and claims that must not come back.
GONE = ("Autonomous", "Tap timing", "delay chain", "144c159", "Baud", "window ps", "Fixed Waveform", "Timing window", "1-Clock Glitch", "1-clock glitch")


class Parser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.stack, self.scripts, self.text = set(), [], [], ""

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag not in ("input", "meta", "br", "hr", "link", "img", "path"):
            self.stack.append(tag)
        assert not set(attrs) & {"src", "poster", "action"}, attrs
        if "href" in attrs:
            assert attrs["href"].startswith("data:") or attrs["href"] in LINKS, attrs
        if "id" in attrs:
            assert attrs["id"] not in self.ids, attrs
            self.ids.add(attrs["id"])

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        if tag == "path":
            return
        assert self.stack.pop() == tag, tag
        if tag == "script":
            self.scripts.append(self.text)
            self.text = ""

    def handle_data(self, value):
        if self.stack and self.stack[-1] == "script":
            self.text += value


def verify(path):
    from verification.frozen_arena import WASM, payload
    parser = Parser()
    html = path.read_text(encoding="utf8")
    parser.feed(html)
    parser.close()
    assert not parser.stack and len(parser.scripts) == 2 and "@import" not in html
    raw, js = parser.scripts
    data, wasm = payload()
    assert json.loads(raw) == json.loads(json.dumps(data)), "page is older than its evidence"
    assert hashlib.sha256(wasm).hexdigest() == WASM and base64.b64encode(wasm).decode() in js
    for word in GONE:
        assert word not in html, word
    lab = "".join((Path("verification/arena")/f).read_text(encoding="utf8") for f in ("learner.js", "driver.js", "protocol.js", "ui.js"))
    # The only timers allowed release a download URL and reset the Copy label.
    assert re.findall(r"setTimeout\(\(\)=>(\w+|\$)", lab) == ["URL", "$"] and "setInterval" not in lab
    subprocess.run(["node", "--check"], input=js.encode(), check=True)
    with ThreadPoolExecutor(4) as pool:
        for out in pool.map(lambda s: subprocess.run(["node", "verification/arena_fuzz.cjs", str(s), "32"],
                                                    check=True, capture_output=True, text=True).stdout, range(1, 5)):
            print(out.strip())
    print(subprocess.run(["node", "verification/arena_protocols.cjs", "1"], check=True, capture_output=True, text=True).stdout.strip())
    print(subprocess.run(["node", "verification/arena_limits.cjs"], check=True, capture_output=True, text=True).stdout.strip())
    print("Page data, inline script, offline links, WASM hash and routed switch replay PASS")


def tool(folder, *args):
    """Run one program with its own temp folder. On Windows, parallel Yosys and
    vcd2fst processes pick the same names in a shared one and fail at random."""
    own = {k: str(folder.resolve()) for k in ("TMP", "TEMP", "TMPDIR")}
    r = subprocess.run(args, cwd=folder, capture_output=True, text=True, env={**os.environ, **own})
    assert not r.returncode, (args[0], r.returncode, r.stdout[-400:], r.stderr[-400:])
    return r


def replay(verilog, module, machine, folder):
    """Compile the downloaded Verilog. Drive every edge of the machine and compare replies."""
    edges, state, steps = {(q, b) for q in range(len(machine)) for b in (0, 1)}, 0, []
    while edges:
        # Walk to the nearest edge not yet used. Reset when none can be reached.
        todo, seen, hit = [(state, ())], {state}, None
        for q, word in todo:
            hit = next((word+(b,) for b in (0, 1) if (q, b) in edges), None)
            if hit:
                break
            for b in (0, 1):
                if machine[q][b][0] not in seen:
                    seen.add(machine[q][b][0])
                    todo.append((machine[q][b][0], word+(b,)))
        if not hit:
            assert state, "edge cannot be reached"
            steps.append((1, 0, 0))
            state = 0
            continue
        for b in hit:
            edges.discard((state, b))
            state, y = machine[state][b]
            steps.append((0, b, y))
    folder.mkdir(parents=True, exist_ok=True)
    (folder/"dut.v").write_text(verilog, encoding="utf8")
    body = "".join(f"rst_n={1-r}; symbol={b}; #1 clk=1; #1 if(reply!=={y}) $fatal(1,\"step {i}\"); clk=0;\n"
                   for i, (r, b, y) in enumerate([(1, 0, 0)]+steps))
    (folder/"tb.v").write_text("module tb; reg clk=0,rst_n=0,symbol=0; wire reply;\n"
        f"{module} dut(clk,rst_n,symbol,reply);\ninitial begin\n{body}$display(\"PASS\"); end\nendmodule\n")
    run = lambda *a: tool(folder, *a)
    build = run("iverilog", "-g2005", "-Wall", "-o", "tb.vvp", "dut.v", "tb.v")
    assert not build.stderr.replace("\r", "").strip().splitlines() or "dut.v" not in build.stderr, build.stderr
    assert run("vvp", "-N", "tb.vvp").stdout.strip() == "PASS"
    run("yosys", "-q", "-p", f"read_verilog dut.v; synth -top {module}; check -assert; select -assert-none t:$_DLATCH_*")
    return len(steps)


def waves(text, folder, signals=12):
    """Read the VCD here, and through GTKWave's own converter. Return edges per signal."""
    ids, now, value, edges = {}, 0, {}, {}
    for line in text.split("$enddefinitions $end")[0].splitlines():
        if line.startswith("$var"):
            ids[line.split()[3]] = line.split()[4]
    for line in text.split("$enddefinitions $end")[1].split():
        if line[0] == "#":
            assert int(line[1:]) >= now
            now = int(line[1:])
        elif line[0] in "01x" and line[1:] in ids:
            name = ids[line[1:]]
            value[name] = line[0]
            edges.setdefault(name, []).append((now, line[0], value.get("clock")))
        elif line[0] == "b" and "x" not in line:
            value["bus"] = int(line[1:], 2)
        elif ids.get(line) == "run_clock":
            value["clock"] = value["bus"]
    folder.mkdir(parents=True, exist_ok=True)
    (folder/"run.vcd").write_text(text, encoding="utf8")
    tool(folder, "vcd2fst", "run.vcd", "run.fst")
    back = tool(folder, "fst2vcd", "run.fst").stdout
    assert back.count("$var") == len(ids) == signals and int(re.findall(r"^#(\d+)", back, re.M)[-1]) == now
    return edges


def launch(pw):
    """Edge on Windows. Elsewhere the Chromium in CHROMIUM, or Playwright's own."""
    if os.name == "nt":
        return pw.chromium.launch(channel="msedge", headless=True)
    return pw.chromium.launch(headless=True, executable_path=os.environ.get("CHROMIUM"))


def session(pw, path, size, errors):
    b = launch(pw)
    context = b.new_context(offline=True, viewport=size, accept_downloads=True)
    context.grant_permissions(["clipboard-read", "clipboard-write"])
    page = context.new_page()
    page.on("console", lambda m: errors.append(m.text) if m.type in ("error", "warning") else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: errors.append(r.url) if not r.url.startswith(("file:", "data:", "blob:")) else None)
    page.goto(path.resolve().as_uri())
    page.wait_for_selector("#engine.on")
    return b, page


def fetch(page, selector):
    with page.expect_download() as d:
        page.click(selector)
    return d.value.suggested_filename, d.value.path().read_text(encoding="utf8")


def inspector(page):
    if page.get_attribute("#inspector", "open") is None:
        page.click("#inspector > summary")


def discover(page):
    inspector(page)
    page.click("#run")
    page.wait_for_function("document.querySelector('#status').className.match(/done|error/)", timeout=30000)
    assert "done" in page.get_attribute("#status", "class"), page.inner_text("#status")


def strike(page):
    page.click("#inject")
    page.wait_for_function("document.querySelector('#status').className.match(/fault|error/)", timeout=30000)
    assert "fault" in page.get_attribute("#status", "class"), page.inner_text("#status")


def files(page, name, table, folder):
    """Download everything the live run offers and check it against the device."""
    from decompiler.recover import verify as certificate
    title, text = fetch(page, "#getV")
    assert title == f"recovered_{name}.v"
    title, cert = fetch(page, "#getJson")
    cert = json.loads(cert)
    certificate(cert)
    assert cert["chip"]["commit"].startswith("60198ea") and not cert["swap"]["mismatches"] and cert["reference_check"]["equal"]
    todo = [(0, 0)]
    for a, b in todo:
        for bit in (0, 1):
            (p, y), (q, z) = table[a][bit][:2], cert["machine"][b][bit]
            assert y == z, "certificate differs from the device"
            if (p, q) not in todo:
                todo.append((p, q))
    steps = replay(text, f"recovered_{name}", cert["machine"], folder/name)
    page.evaluate("()=>navigator.clipboard.writeText('')")
    page.click("#copy")
    page.wait_for_function("document.querySelector('#copy').textContent==='Copied'")
    assert page.evaluate("()=>navigator.clipboard.readText()").replace("\r\n", "\n") == text
    assert page.inner_text("#code").strip() == text.strip()
    title, wave = fetch(page, "#getVcd")
    edges = waves(wave, folder/f"{name}_{'fault' if cert['fault'] else 'healthy'}")
    rises = [clock for _, v, clock in edges["mismatch"] if v == "1"]
    if cert["fault"]:
        f, w = cert["fault"], int(cert["fault"]["witness"], 16)
        assert rises == [f["clock"]] == [w >> 16] and title.endswith("_fault.vcd")
        assert (w >> 11 & 31, w >> 7 & 1, w >> 6 & 1) == (f["state"], f["expected"], f["observed"])
        assert cert["machine"][f["state"]][f["input"]][1] == f["expected"] == 1-f["observed"]
    else:
        assert not rises and title.endswith("_healthy.vcd")
    return cert, steps


def preset(path, name, folder):
    from playwright.sync_api import sync_playwright
    errors = []
    with sync_playwright() as pw:
        b, page = session(pw, path, dict(width=1440, height=900), errors)
        text = lambda s: page.inner_text(s)
        assert text("#engine") == "Live V2 RTL (60198ea), Verilator in WASM\n60 MHz, 4 lanes, 4 stock SRAMs, 8 KiB"
        # Nothing runs or claims a result before the first click.
        assert text("#status").startswith("Ready") and page.is_hidden("#inject") and page.is_disabled("#getV")
        assert page.locator("#graph circle.node").count() == 0
        inspector(page)
        if name != "switch":
            page.click(f"[data-preset={name}]")
        if name == "mystery":
            assert text("#dutTable").count("???") == 16 and page.is_hidden("#reveal")
            assert not re.search(r"S\d+ / [01]", page.inner_text("body")), "hidden table is visible"
        if name == "custom":
            cell = page.locator("#dutTable input").first
            for bad in ("9/1", "1/2", "", "x"):
                cell.fill(bad)
                assert "error" in page.get_attribute("#deviceStatus", "class") and page.is_disabled("#run")
            cell.fill("S1/1")
            assert text("#status") == "Modified. Click Run Discovery." and page.is_enabled("#run")
        table = page.evaluate("()=>target.table")
        discover(page)
        fold = page.evaluate("()=>Object.fromEntries(['.scenes','#inject','#scope','#witness','#graph','#getV'].map(s=>[s,document.querySelector(s).getBoundingClientRect().bottom]))")
        assert all(0 < y <= 900 for y in fold.values()) and page.evaluate("scrollY") == 0, fold
        steps = files(page, name, table, folder)[1]
        if name == "mystery":
            assert "???" in text("#dutTable")
            page.click("#reveal")
            assert "???" not in text("#dutTable") and text("#caption") == "Same machine"
            assert page.locator("#graph tbody tr").count() == len(table) and "NO" not in text("#graph")
        strike(page)
        cert, _ = files(page, name, table, folder)
        if name == "switch":
            assert cert["fault"]["clock"] == 643 and cert["fault"]["witness"] == "02836f80"
            assert "643" in text("#status") and "0x02836f80" in text("#witness") and len(cert["machine"]) == 14
            assert text("#code").split("module", 1)[1].strip() == Path("docs/v2/recovered_switch.v").read_text().split("module", 1)[1].strip()
        # Every other fault site must be caught too, each on its own clock.
        sites = page.locator("#site option").count()
        for i in range(sites):
            page.select_option("#site", str(i))
            strike(page)
        assert page.locator("#graph path.fault").count() == 1
        for chip in range(page.locator("#chips button").count()):
            page.locator("#chips button").nth(chip).click()
            page.click("#zoomFit")
            page.click("#zoomIn")
        page.focus("#scope")
        for key in ("ArrowLeft", "ArrowRight", "+", "-"):
            page.keyboard.press(key)
        if name == "custom":
            page.locator("#dutTable input").nth(1).fill("0/1")
            assert text("#status") == "Modified. Click Run Discovery." and page.is_disabled("#getV") and page.is_hidden("#inject")
            assert page.locator("#graph circle.node").count() == 0, "stale result after an edit"
            for n in ("1", "8", "3"):
                page.select_option("#count", n)
                page.click("#shuffle")
                table = page.evaluate("()=>target.table")
                discover(page)
                files(page, name, table, folder)
        if name == "mystery":
            for _ in range(4):
                page.click("#redraw")
                table = page.evaluate("()=>target.table")
                assert text("#dutTable").count("???") == 16
                discover(page)
                files(page, name, table, folder)
        b.close()
    assert not errors, errors
    return f"{name}: discovery, {sites} fault sites, {steps} replayed HDL steps, .v .vcd .json downloads PASS"


def evidence(path, size):
    from playwright.sync_api import sync_playwright
    errors = []
    with sync_playwright() as pw:
        b, page = session(pw, path, size, errors)
        narrow = lambda: page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert narrow()
        discover(page)
        strike(page)
        assert narrow()
        page.click("#proofTab")
        for i in range(4):
            page.locator("#sections button").nth(i).click()
            assert narrow(), i
            if i == 0:
                for j in range(page.locator("#matrix tbody tr").count()):
                    page.locator("#matrix tbody tr").nth(j).click()
                title, wave = fetch(page, "#capVcd")
                assert "$enddefinitions" in wave and title.startswith("v2_routed_")
            if i == 1:
                assert "643" in page.locator("#tape option").last.inner_text()
                for key in ("conversion", "read", "write"):
                    page.select_option("#tape", key)
                    assert fetch(page, "#tapeCsv")[1] == Path(f"docs/v2/{key}.csv").read_text()
            if i == 2:
                assert page.locator("#logs details").count() == 12
            if i == 3:
                for name in ("recovered_switch.v", "recovered_switch.sdc", "recovered_switch.json"):
                    assert fetch(page, f"[data-f='{name}']")[1] == Path("docs/v2", name).read_text(encoding="utf8")
                assert "$enddefinitions" in fetch(page, "[data-f=cap]")[1]
        page.click("#liveTab")
        assert narrow() and page.is_enabled("#getV")
        b.close()
    assert not errors, errors
    return f"evidence and layout at {size['width']}x{size['height']} PASS"


FIT = """()=>{
 const wide=[...document.querySelectorAll('body *')].filter(e=>{
  if(!e.checkVisibility()||e.closest('svg')||e.closest((innerWidth>1000?'':'.chips,')+'pre,.grid,.scroll,#words,#graph'))return false;
  const r=e.getBoundingClientRect();return r.width&&(r.right>innerWidth+.5||r.left<-.5)});
 const cut=[...document.querySelectorAll('button,a,h1,h2,h3,p,.status,.chips,.witness,.head,.strip,.engine,.foot,.suite,.banks span')].filter(e=>e.checkVisibility()&&
  (e.scrollWidth>e.clientWidth+1&&getComputedStyle(e).display!=='inline'));
 const boxes=[...document.querySelectorAll('.lower>.card:not(.export),#graph')].filter(e=>e.scrollHeight>e.clientHeight+1);
 const mute=[...document.querySelectorAll('button')].filter(e=>e.checkVisibility()&&!(e.textContent.trim()||e.getAttribute('aria-label')));
 return [document.documentElement.scrollWidth-innerWidth,...[wide,cut,boxes,mute].map(l=>l.map(e=>e.tagName+'#'+e.id+'.'+e.className+' '+e.textContent.slice(0,40)))]}"""
# Count red marker pixels per column, and all lit pixels, of the drawn waveform.
INK = """()=>{const s=document.querySelector('#scope'),c=new OffscreenCanvas(s.width,s.height),g=c.getContext('2d',{willReadFrequently:true});g.drawImage(s,0,0);const d=g.getImageData(0,0,c.width,c.height).data,col=Array(c.width).fill(0);let lit=0;
 for(let i=0;i<d.length;i+=4){if(d[i]+d[i+1]+d[i+2]>330)lit++;if(d[i]>230&&d[i+1]<110&&d[i+2]<120)col[i/4%c.width]++}
 return {lit,full:col.filter(n=>n>c.height*.85).length}}"""


def heroes(path, size, folder, shots=None):
    """One click on each scenario, as a judge would do it, with nothing else touched."""
    from playwright.sync_api import sync_playwright
    errors, desktop = [], size["width"] > 1000
    where = f"{size['width']}x{size['height']}"

    def fits(name):
        found = page.evaluate(FIT)
        assert found == [0, [], [], [], []] or (not desktop and not found[0] and not found[1]), (where, name, found)
        if shots:
            page.screenshot(path=shots/f"{name}_{where}.png", full_page=not desktop)

    def start(scene, kind):
        page.click(f"[data-scene={scene}]")
        page.wait_for_function("document.querySelector('#status').className.match(/done|fault|error/)&&!busy", timeout=30000)
        page.wait_for_function("k=>document.querySelector('#status').classList.contains(k)||document.querySelector('#status').classList.contains('error')", arg=kind, timeout=30000)
        assert kind in page.get_attribute("#status", "class"), page.inner_text("#status")
        assert page.get_attribute(f"[data-scene={scene}]", "aria-pressed") == "true"
        states, words = [int(x) for x in page.locator("#budget .big b").all_inner_texts()]
        assert states and 0 < words <= 512 and int(page.get_attribute("#budget [role=meter]", "aria-valuenow")) == words
        if desktop:
            low = page.evaluate("()=>Math.max(...['.scenes','#scope','#map','#budget','#getV'].map(s=>document.querySelector(s).getBoundingClientRect().bottom))")
            assert low <= size["height"] and page.evaluate("scrollY") == 0, low
        return states, words

    def hdl(tag):
        title, text = fetch(page, "#getV")
        tops = re.findall(r"^module (\w+)", text, re.M)
        assert tops and text.count("endmodule") == len(tops) and page.inner_text("#code").strip() == text.strip()
        own = folder/f"hero_{where}_{tag}"
        own.mkdir(parents=True)
        (own/"dut.v").write_text(text, encoding="utf8")
        for top in tops:
            assert not tool(own, "iverilog", "-g2005", "-Wall", "-s", top, "-o", "dut.vvp", "dut.v").stderr
            tool(own, "yosys", "-q", "-p", f"read_verilog dut.v; synth -top {top}; check -assert; select -assert-none t:$_DLATCH_*")
        return title, text

    with sync_playwright() as pw:
        b = launch(pw)
        context = b.new_context(offline=True, viewport=size, accept_downloads=True, device_scale_factor=2)
        page = context.new_page()
        page.on("console", lambda m: errors.append(m.text))
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(path.resolve().as_uri())
        page.wait_for_selector("#engine.on")
        assert page.evaluate("rtl.segments.length") == 0 and page.inner_text("#status") == "Ready. Pick a demo.", "the page ran itself"
        blank = page.evaluate(INK)["lit"]
        fits("0_first_paint")

        states, words = start("mystery", "done")
        assert words == 3*states and "exact match" in page.inner_text("#status")
        assert page.evaluate("()=>target.table.length") == states == page.locator("#graph circle.node").count()
        assert page.evaluate(INK)["lit"] > 2*blank
        hdl("mystery")
        fits("1_mystery_cloned")
        page.click("#reveal")
        assert page.inner_text("#caption") == "Same machine"
        fits("2_mystery_revealed")

        assert start("fault", "fault") == (14, 28)
        ink = page.evaluate(INK)
        # One full-height red line, on the clock that the chip's own witness names.
        f = page.evaluate("()=>({clock:result.fault.clock,hex:result.fault.hex,trigger:selected.trigger,view:scope.view.map(t=>t-selected.start),kept:result.fault.recorder.map(r=>r[0])})")
        assert 0 < ink["full"] <= 8 and f["trigger"] == f["clock"] == int(f["hex"], 16) >> 16 == 643, (ink, f)
        assert f["view"][0] < 643 < f["view"][1] and len(f["kept"]) == 512 and 643 in f["kept"]
        assert "643" in page.inner_text("#status") and "Wrong reply @ 643" in page.inner_text("#chips [aria-pressed=true]")
        rows = page.evaluate("()=>[642,643].map(k=>rtl.trace.sig[selected.start+k]&8)")
        assert rows == [0, 8], "mismatch pin does not rise on the marked clock"
        assert hdl("fault")[0] == "recovered_switch.v"
        fits("3_wrong_reply_caught")
        inspector(page)
        # The pins fill on the drawer's toggle event, which fires after the click returns.
        page.wait_for_function("document.querySelector('#pins').textContent.includes('ui_in')", timeout=5000)
        assert "643" in page.inner_text("#tapeRaw")
        for lane in "0123":
            page.select_option("#bank", lane)
            assert page.locator("#words tbody tr").count() == [2, 28, 0, 512][int(lane)]
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        if shots:
            page.locator("#inspector").screenshot(path=shots/f"4_inspector_{where}.png")
        page.click("#inspector > summary")
        page.evaluate("scrollTo(0,0)")

        assert start("protocols", "done") == (57, 67)
        assert page.locator("#graph .cells .pass").count() == 192 and page.locator("#graph .fail").count() == 0
        for i in range(page.locator("#chips button").count()):
            chip = page.locator("#chips button").nth(i)
            name = chip.inner_text()
            chip.click()
            assert page.evaluate(INK)["lit"] > blank
            title, text = hdl(f"proto{i}")
            wave = fetch(page, "#getVcd")[1]
            waves(wave, folder/f"hero_{where}_vcd{i}", wave.count("$var"))
            assert page.locator("#budget .big b").nth(1).inner_text() != "0", name
        page.locator("#graph .cells button").nth(0x52).click()
        cert = json.loads(fetch(page, "#getJson")[1]) if page.locator("#getJson").is_visible() else page.evaluate("certify()")
        assert cert["passed"] == len(cert["sessions"]) == 195
        assert [s["address"] for s in cert["sessions"] if s["protocol"] == "i2c"] == list(range(128))
        fits("5_protocols_i2c")
        page.locator("#chips button", has_text="SPI abort").click()
        fits("6_protocols_spi_abort")
        page.locator("#chips button", has_text="UART 1M").click()
        fits("7_protocols_uart")
        b.close()
    assert not errors, errors
    return f"three one-click scenarios at {where}, no overflow, no clipped control, silent console PASS"


def refusal(path):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = launch(pw)
        for script in ("window.WebAssembly=undefined", "WebAssembly.instantiate=async()=>{throw Error('injected failure')}"):
            page = b.new_page(offline=True)
            page.add_init_script(script=script)
            page.goto(path.resolve().as_uri())
            page.wait_for_selector("#engine.off")
            assert "did not load" in page.inner_text("#engine") and page.is_disabled("#run") and page.locator(".scenes button:enabled").count() == 0
        b.close()
    return "No compiled chip, no lab. Broken WASM fails closed PASS"


def browser(path, shots=None):
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(3) as pool:
        tasks = [pool.submit(preset, path, name, Path(tmp)) for name in ("switch", "mystery", "custom")]
        tasks += [pool.submit(evidence, path, dict(width=w, height=h)) for w, h in ((1440, 900), (1280, 800), (390, 844))]
        tasks += [pool.submit(heroes, path, dict(width=w, height=h), Path(tmp), shots) for w, h in ((1440, 900), (1280, 800), (390, 844))]
        tasks.append(pool.submit(refusal, path))
        failed = [e for e in (t.exception() for t in tasks) if e]
        for task in tasks:
            if not task.exception():
                print(task.result(), flush=True)
        if failed:
            raise ExceptionGroup("browser checks", failed)


if __name__ == "__main__":
    for name in ("node", "iverilog", "yosys", "vcd2fst"):
        assert shutil.which(name), name+" is not on PATH"
    p = next((Path(a) for a in sys.argv[1:] if not a.startswith("--")), Path("docs/arena/index.html"))
    if "--browser-only" not in sys.argv:
        verify(p)
    if set(sys.argv) & {"--browser", "--browser-only"}:
        browser(p, next((Path(a[8:]) for a in sys.argv if a.startswith("--shots=")), None))
