"""Screenshots of the real app for the public site: the hero, the scroll story, the gallery and each feature page.

    ./prod.sh start                         # the app must be running
    uv run python tools/site_shots.py       # from backend/; writes site/src/assets/shots/<name>-<light|dark>.png
    cd ../site && npm run build             # Astro turns them into WebP at build time

Signs up a throwaway account, gives it editor access to the GRT research workspace through the
database (the e2e harness does the same), captures every shot in light and dark at 2x, then deletes the
account. Re-run it after changing the app so the site never shows an out-of-date dashboard.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.db import pool, tx  # noqa: E402

BASE = os.environ.get("SHOTS_BASE", "http://localhost:5180")
OUT = Path(__file__).resolve().parents[2] / "site" / "src" / "assets" / "shots"
GRT = "south-india-jewellers"
# The sticky bars would sit over element shots, and motion would catch charts half-drawn.
STILL = """.top, .itoc { position: relative !important; } *, *::before, *::after { animation: none !important; transition: none !important; }
.tip { display: none !important; }"""

# name: (path, what to capture). "page" = the viewport; a selector = that element; a callable = custom.
SHOTS: dict[str, tuple[str, object]] = {
    "app": ("/insights", "page"),
    "learning": ("/insights", ".lc-slide[data-active] .lc-card"),
    "festival": ("/insights", "#calendar .icard"),
    "price": ("/insights", "#timing .icard"),
    "map": ("/insights", "#tone .icard"),
    "messages": ("/insights", "#messages .terrs"),
    "payers": ("/insights", "#payers .icard"),
    "language": ("/insights", "#language .icard"),
    "creators": ("/creators", "#c-play .icard"),
    "kinds": ("/creators", "#c-kinds .kinds"),
    "people": ("/creators", "#c-people .people"),
    "brief": ("/intel", "page"),
    "sov": ("/intel", ".ins-c"),
    "brand": ("/regional/grt/strategy", "page"),
    "meta": ("/regional/grt/insights", "#b-hooks .igrid"),
    "evidence": ("/insights", "evidence"),
}


def capture(page: Page, name: str, path: str, what, theme: str) -> None:
    fn = OUT / f"{name}-{theme}.png"
    if what == "page":
        page.screenshot(path=str(fn))
        return
    page.add_style_tag(content=STILL)
    if what == "evidence":
        page.locator(".lc-slide[data-active] .lc-go").first.click()
        page.wait_for_selector(".evd tbody tr")
        page.wait_for_timeout(400)
        page.locator(".evd").screenshot(path=str(fn))
        page.keyboard.press("Escape")
        return
    el = page.locator(str(what)).first
    el.scroll_into_view_if_needed()
    page.wait_for_timeout(250)
    if name == "people":  # the first two rows of creator cards are enough
        page.add_style_tag(content="#c-people .people { max-height: 640px; overflow: hidden; }")
        page.wait_for_timeout(150)
    el.screenshot(path=str(fn))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    stamp = int(time.time())
    email, pw = f"siteshots{stamp}@example.com", f"site-shots-{stamp}"
    pool.open()
    with tx() as c:
        c.execute("DELETE FROM rate_limits")
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx = b.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            page.goto(f"{BASE}/signup")
            page.get_by_label("Name").fill("Site shots")
            page.get_by_label("Work email").fill(email)
            page.get_by_label("Password").fill(pw)
            page.get_by_role("button", name="Create account").click()
            page.wait_for_url("**/app")
            with tx() as c:
                uid = c.execute("SELECT id FROM users WHERE email = %s", (email,)).fetchone()["id"]
                c.execute("INSERT INTO members (workspace_id, user_id, role) SELECT id, %s, 'editor' FROM workspaces WHERE slug = %s", (uid, GRT))
            state = ctx.storage_state()
            ctx.close()
            for theme in ("light", "dark"):
                ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2, storage_state=state, reduced_motion="reduce")
                ctx.add_init_script(f"try{{localStorage.setItem('theme','{theme}')}}catch(e){{}}")
                page = ctx.new_page()
                for name, (path, what) in SHOTS.items():
                    page.goto(BASE + path)
                    page.wait_for_load_state("networkidle")
                    page.wait_for_timeout(1500)
                    capture(page, name, path, what, theme)
                    print(f"{theme:5} {name}")
                ctx.close()
            b.close()
    finally:
        with tx() as c:
            c.execute("DELETE FROM users WHERE email = %s", (email,))


if __name__ == "__main__":
    main()
