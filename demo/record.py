"""Records the running app with narration. Needs playwright, edge-tts and ffmpeg."""
import html, os, subprocess, sys, time
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app import check, search

URL = os.getenv("DEMO_URL", "http://127.0.0.1:8080")
OUT, PHOTO = "demo/out", "demo/pack.jpg"
os.makedirs(OUT, exist_ok=True)

# NAFDAC Public Alert 023/2026: counterfeit Projeanil carries another product's number.
FAKE_NAME, NRN = "Projeanil", "04-6433"
if check(FAKE_NAME, NRN, "")[0] != "WARNING":
    sys.exit("The live register did not warn on the alert case, so no video was made.")

def clean(r):
    return html.unescape(r.get("product_name") or "").strip(" #*")

# The product the register really lists under that number, only if it passes the check.
real = next((r for r in search(NRN) if r.get("NAFDAC") == NRN and check(clean(r), NRN, "")[0] == "NO MISMATCH FOUND"), None)

scenes = [("intro", "Fake medicine is dangerous. This Christmas, check the pack. Pack Check compares it with the NAFDAC Greenbook.")]
if os.path.exists(PHOTO):
    scenes.append(("photo", "Here is a sample pack, not a real medicine. One photo is enough. It reads the pack, checks it and investigates on its own."))
scenes.append(("fake", "In 2026, NAFDAC alerted the public to counterfeit Projeanil tablets, using registration number 04 6433. "
               "Pack Check warns, and its agent searches the register to investigate."))
if real:
    scenes.append(("real", "This is the product the register lists under that number. The name and number match, "
                   "but that is still not proof that a pack is genuine."))
scenes.append(("cabinet", "Now the family medicine cabinet, with a sample family. Each visit rechecks every medicine and flags what needs attention."))
scenes.append(("ask", "Ask the agent what to check before travelling. It reads your saved medicines and picks the ones to look at first."))
scenes.append(("box", "One tap saves the sample family report to Box, through the Sprite's Box connector. Real family medicines are never sent."))

def length(path):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]))

clips = {}
for key, text in scenes:
    path = f"{OUT}/{key}.mp3"
    subprocess.run(["edge-tts", "--voice", "en-NG-AbeoNeural", "--text", text, "--write-media", path], check=True)
    clips[key] = (path, length(path))

def enter(page, name, nrn):
    for field, value in (("name", name), ("nrn", nrn), ("maker", "")):
        page.fill(f"#{field}", "")
        page.locator(f"#{field}").press_sequentially(value, delay=50)
    page.click("#go")
    page.wait_for_function("!document.querySelector('#out h2')?.textContent.startsWith('Checking')", timeout=60000)
    if page.inner_text("#out h2") == "Not checked":
        sys.exit("The live check failed, so no video was made.")
    page.locator("#out").scroll_into_view_if_needed()

starts = {}
with sync_playwright() as p:
    browser = p.chromium.launch()
    size = {"width": 480, "height": 854}
    context = browser.new_context(viewport=size, record_video_dir=OUT, record_video_size=size)
    began = time.time()
    page = context.new_page()
    page.goto(URL)
    page.add_style_tag(content="#mycode{filter:blur(6px)}")
    for key, _ in scenes:
        starts[key] = time.time() - began
        if key == "photo":
            page.set_input_files("#photo", PHOTO)
            page.wait_for_function("document.querySelector('#out h2')?.textContent.match(/WARNING|NO MISMATCH|CAN'T|Not checked|Could not/)", timeout=90000)
            if page.inner_text("#out h2") in ("Not checked", "Could not read it"):
                sys.exit("The photo check failed, so no video was made.")
            page.wait_for_selector("#out h3:has-text('Next step')", timeout=120000)
            page.locator("#out").scroll_into_view_if_needed()
            page.wait_for_timeout(2000)
            page.mouse.wheel(0, 2000)
        elif key == "fake":
            page.mouse.wheel(0, -4000)
            enter(page, FAKE_NAME, NRN)
            page.wait_for_selector("#out h3:has-text('Next step')", timeout=120000)
            page.wait_for_timeout(3000)
            page.mouse.wheel(0, 2000)
        elif key == "real":
            page.mouse.wheel(0, -2000)
            enter(page, clean(real), NRN)
        elif key == "cabinet":
            page.click("#sample")
            page.wait_for_selector("#list h3", timeout=120000)
            page.locator("#list h3").first.scroll_into_view_if_needed()
            page.wait_for_timeout(2500)
            page.mouse.wheel(0, 500)
        elif key == "ask":
            page.locator("#question").scroll_into_view_if_needed()
            page.locator("#question").press_sequentially("What should I check before we travel?", delay=40)
            page.click("#ask")
            page.wait_for_selector("#answer h3", timeout=120000)
            page.locator("#answer").scroll_into_view_if_needed()
        elif key == "box":
            page.locator("#box").scroll_into_view_if_needed()
            page.click("#box")
            page.wait_for_function("!['', 'Saving to Box…'].includes(document.querySelector('#boxed').textContent)", timeout=120000)
            if not page.inner_text("#boxed").startswith("Saved to Box"):
                sys.exit("Saving to Box failed, so no video was made.")
            page.locator("#boxed").scroll_into_view_if_needed()
        spent = time.time() - began - starts[key]
        page.wait_for_timeout(max(2000, (clips[key][1] - spent + 1) * 1000))
    video = page.video
    context.close()
    raw = video.path()
    browser.close()

inputs, filters = [], []
for i, (key, _) in enumerate(scenes, 1):
    inputs += ["-i", clips[key][0]]
    filters.append(f"[{i}:a]adelay={int(starts[key] * 1000)}:all=1[a{i}]")
mix = "".join(f"[a{i}]" for i in range(1, len(scenes) + 1))
filters.append(f"{mix}amix=inputs={len(scenes)}:normalize=0[a]")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, *inputs, "-filter_complex", ";".join(filters),
                "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                f"{OUT}/packcheck-demo.mp4"], check=True)
