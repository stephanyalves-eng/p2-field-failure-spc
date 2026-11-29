"""Record GIFs of the Streamlit app in use (headless Chromium through Playwright).

Optional dev tool, not part of requirements.txt:
    pip install playwright && python -m playwright install chromium
    streamlit run app/streamlit_app.py            # in another terminal, port 8501
    python -m src.reports.record_app_gifs

Writes docs/media/app-tour.gif (scroll through one analysis) and
docs/media/app-interaction.gif (switch machine B to A, then drop the specification).
"""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image
from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "media"
URL = "http://localhost:8501"
VIEWPORT = {"width": 1280, "height": 800}
GIF_WIDTH = 1080


class Recorder:
    def __init__(self, page: Page):
        self.page = page
        self.frames: list[tuple[Image.Image, int]] = []

    def shot(self, hold_ms: int = 120) -> None:
        png = self.page.screenshot(type="png")
        img = Image.open(io.BytesIO(png)).convert("RGB")
        img = img.resize((GIF_WIDTH, round(img.height * GIF_WIDTH / img.width)), Image.LANCZOS)
        self.frames.append((img, hold_ms))

    def save(self, path: Path) -> Path:
        palette = [f.quantize(colors=160, method=Image.Quantize.MEDIANCUT) for f, _ in self.frames]
        path.parent.mkdir(parents=True, exist_ok=True)
        palette[0].save(
            path,
            save_all=True,
            append_images=palette[1:],
            duration=[d for _, d in self.frames],
            loop=0,
            optimize=True,
            disposal=1,
        )
        return path


def wait_ready(page: Page, extra_ms: int = 1500) -> None:
    page.wait_for_selector("text=Control charts and capability", timeout=60_000)
    page.wait_for_selector("[data-testid='stImage'], [data-testid='stPyplot'], img", timeout=60_000)
    page.wait_for_function(
        "() => !document.querySelector('[data-testid=\"stStatusWidget\"]')", timeout=60_000
    )
    page.wait_for_timeout(extra_ms)


def choose(page: Page, label: str, option: str) -> None:
    """Pick an option in a Streamlit selectbox identified by its label."""
    box = page.locator("[data-testid='stSelectbox']").filter(has_text=label)
    box.get_by_role("combobox").click()
    target = page.get_by_role("option", name=option, exact=True).first
    target.wait_for(state="visible")
    target.click()


def tour(page: Page) -> Path:
    rec = Recorder(page)
    page.goto(URL)
    wait_ready(page)
    rec.shot(2200)
    main = page.locator("[data-testid='stMain']")
    total = main.evaluate("el => el.scrollHeight - el.clientHeight")
    steps = max(1, round(total / 160))
    for k in range(1, steps + 1):
        # scroll the main area itself, so tables under the cursor do not take the wheel
        main.evaluate("(el, y) => el.scrollTo(0, y)", round(total * k / steps))
        page.wait_for_timeout(120)
        rec.shot(1400 if k in (round(steps * 0.3), round(steps * 0.65)) else 90)
    rec.shot(2200)
    return rec.save(OUT / "app-tour.gif")


def interaction(page: Page) -> Path:
    rec = Recorder(page)
    page.goto(URL)
    wait_ready(page)
    rec.shot(2000)
    box = page.locator("[data-testid='stSelectbox']").filter(has_text="Keep rows where it equals")
    box.get_by_role("combobox").click()
    page.wait_for_timeout(400)
    rec.shot(1300)  # menu open on the row filter
    target = page.get_by_role("option", name="A", exact=True).first
    target.wait_for(state="visible")
    target.click()
    page.wait_for_timeout(300)
    rec.shot(400)
    wait_ready(page, 1200)
    rec.shot(2500)  # machine A: few signals, Cpk 1.38
    page.locator("[data-testid='stCheckbox']").filter(has_text="Use specification limits").click()
    page.wait_for_timeout(300)
    rec.shot(400)
    wait_ready(page, 1200)
    rec.shot(2500)  # no specification: Cpk n/a
    page.locator("[data-testid='stCheckbox']").filter(has_text="Use specification limits").click()
    choose(page, "Keep rows where it equals", "B")
    wait_ready(page, 1200)
    rec.shot(2500)  # back to machine B: 90 signals, Cpk 1.20
    return rec.save(OUT / "app-interaction.gif")


def main() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport=VIEWPORT, device_scale_factor=1)
        for record in (tour, interaction):
            path = record(page)
            print(f"wrote {path.relative_to(ROOT)} ({path.stat().st_size / 1e6:.1f} MB)")
        browser.close()


if __name__ == "__main__":
    main()
