"""Records the running app with narration. Needs playwright, edge-tts and ffmpeg."""
import html, os, subprocess, sys, time
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app import check, search

URL = os.getenv("DEMO_URL", "http://127.0.0.1:8080")
OUT, PHOTO = "demo/out", "demo/pack.jpg"
os.makedirs(OUT, exist_ok=True)

# A live register entry that passes the check, so the demo product is real.
real = next((r for r in search("paracetamol") if r.get("NAFDAC") and r.get("product_name")
             and check(html.unescape(r["product_name"]), r["NAFDAC"], "")[0] == "NO MISMATCH FOUND"), None)
if not real:
    sys.exit("No usable register entry was returned, so no video was made.")

scenes = [("intro", "Fake medicine is dangerous. Pack Check compares a pack with the NAFDAC Greenbook.")]
if os.path.exists(PHOTO) and os.getenv("OPENROUTER_API_KEY"):
    scenes.append(("photo", "Here is a sample pack, not a real medicine. An A I model reads it, and you confirm the details."))
scenes += [("real", "Here is a product taken from the register. The name and number match, but that is still not proof that a pack is genuine."),
           ("fake", "Now a made up number, used only for this test. Pack Check warns you.")]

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
    for key, _ in scenes:
        starts[key] = time.time() - began
        if key == "photo":
            page.set_input_files("#photo", PHOTO)
            page.wait_for_function("document.querySelector('#out h2')?.textContent.startsWith('Confirm')", timeout=90000)
        elif key == "real":
            enter(page, html.unescape(real["product_name"]).strip(" #*"), real["NAFDAC"])
        elif key == "fake":
            enter(page, "Test product", "ZZ-000000")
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
