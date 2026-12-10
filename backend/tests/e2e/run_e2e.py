"""End-to-end walk-through of the site as it is now (no sign-in since 30 Nov 2026), in headless Chromium.

    ../prod.sh start                               # site + app + API on http://localhost:5180
    uv run python tests/e2e/run_e2e.py             # one line per check, exits 1 on any failure

Covers: the public site, /login and /signup sending to /gaps, the GRT pages, and the Enamor project. On Enamor it taps
EVERY number on the hook-by-stage, scripts-by-cohort, topic and scorecard tables and checks the asset library shows exactly
that many ads, with the matching filters ticked (the user's rule: a number must open the ads behind it, nothing hidden).
The old sign-up / onboarding / sign-out walk-through is in old_signup_flow.py (those screens were removed).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright

BASE = os.environ.get("E2E_BASE", "http://localhost:5180")
RESULTS: list[tuple[bool, str]] = []
CONSOLE: list[str] = []
SHOTS = Path(__file__).resolve().parent / "shots"


def check(ok: bool, what: str):
    RESULTS.append((bool(ok), what))
    print(("PASS " if ok else "FAIL ") + what, flush=True)


def step(what: str, fn):
    try:
        fn()
        check(True, what)
    except Exception as e:  # noqa: BLE001
        check(False, f"{what}: {type(e).__name__}: {str(e).splitlines()[0][:160]}")


def no_hscroll(page: Page, label: str):
    for theme in ("light", "dark"):
        page.evaluate(f"document.documentElement.dataset.theme = '{theme}'")
        page.wait_for_timeout(150)
        sw, iw = page.evaluate("[document.documentElement.scrollWidth, innerWidth]")
        check(sw <= iw, f"{label} fits {iw}px in {theme} (scrollWidth {sw})")


def watch(page: Page):
    page.on("console", lambda m: m.type == "error" and "Failed to load resource" not in m.text
            and CONSOLE.append(f"{page.url}: {m.text[:200]}"))
    page.on("pageerror", lambda e: CONSOLE.append(f"{page.url}: pageerror {e}"))
    page.on("response", lambda r: r.status >= 500 and CONSOLE.append(f"{r.status} {r.url}"))


# Taps every number matching `sel` on Enamor tab `tab` (re-opening the tab each time) and returns the mismatches.
SWEEP = """async ([tab, sel, limit]) => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const open = async () => { const b = [...document.querySelectorAll('.gp-toc button')].find((x) => x.textContent.includes(tab)); b.click(); await wait(400); };
  await open();
  const n = Math.min(document.querySelectorAll(sel).length, limit), bad = [];
  for (let i = 0; i < n; i++) {
    if (!document.querySelector(sel)) await open();
    const b = document.querySelectorAll(sel)[i];
    // a cohort mark shows "in every 100"; its title holds the scripts it opens
    const want = (/^(\d[\d,]*) scripts/.exec(b.title || '')?.[1] || b.textContent).replace(/[^0-9]/g, '');
    b.click(); await wait(350);
    const got = (document.querySelector('.lb-n b')?.textContent || '').replace(/[^0-9]/g, '');
    const ticked = document.querySelectorAll('.lb-dd-b.set').length;
    if (want !== got) bad.push(`${i}: tapped ${want}, library ${got}`);
    else if (!ticked) bad.push(`${i}: ${want} opened with no filter ticked`);
  }
  return { n, bad };
}"""


def main():
    SHOTS.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        watch(page)

        # ---------------- public site
        page.goto(BASE)
        step("landing headline", lambda: expect(page.get_by_role("heading", level=1)).to_be_visible())
        step("hero shows the real dashboard", lambda: expect(page.locator(".shot img").first).to_be_visible())
        page.get_by_role("link", name="Features").first.click()
        step("Features page", lambda: expect(page.get_by_role("heading", level=1)).to_contain_text("Everything your competitors run"))
        page.goto(f"{BASE}/features/meta-ad-library-tracker")
        step("feature page has breadcrumbs", lambda: expect(page.get_by_label("Breadcrumb")).to_contain_text("Features"))

        # ---------------- no sign-in
        for path in ("/login", "/signup"):
            page.goto(BASE + path)
            step(f"{path} goes straight to the dashboard", lambda: page.wait_for_url("**/gaps"))
        step("GRT gaps page loads", lambda: expect(page.get_by_role("heading", level=1)).to_be_visible())

        # ---------------- GRT pages
        for path in ("/gaps", "/insights", "/creators", "/ad-report", "/transcripts"):
            page.goto(BASE + path)
            page.wait_for_load_state("networkidle")
            step(f"{path} renders", lambda: expect(page.locator("main h1, h1").first).to_be_visible())

        # ---------------- Enamor
        page.goto(f"{BASE}/p/enamor/gaps")
        step("Enamor vs competitors loads", lambda: expect(page.get_by_role("heading", level=1)).to_contain_text("Enamor"))
        nav = page.locator(".side")
        step("sidebar lists Asset library under Top Creators",
             lambda: expect(nav.get_by_role("link", name="Asset library")).to_be_visible())
        for tab, sel, label in (
            ("Hook by stage", ".pj-hs button.pj-mk, .pj-hs td button.pj-num:not(.sub)", "hook-by-stage marks"),
            ("Scripts by cohort", ".pj-coh button.pj-mk, .pj-coh td button.pj-num:not(.sub)", "scripts-by-cohort numbers"),
            ("Direct D2C", ".tt td button", "Direct D2C topic counts"),
            ("Direct D2C", ".ct td button", "Direct D2C comparison table counts"),
            ("Lingerie majors", ".ct td button", "Lingerie majors comparison table counts"),
            ("Overview", ".pj-num", "Overview counts"),
            ("New opportunities", ".pj-num", "New opportunities counts"),
            ("Festive and occasions", "table td button", "Festive counts"),
            ("Lingerie majors", ".tt td button", "Lingerie majors topic counts"),
        ):
            page.goto(f"{BASE}/p/enamor/gaps")
            page.wait_for_selector(".gp-toc")
            r = page.evaluate(SWEEP, [tab, sel, 400])
            check(r["n"] > 0 and not r["bad"], f"{label}: {r['n']} tapped, each opens exactly its ads with filters ticked"
                  + ("" if not r["bad"] else " · " + "; ".join(r["bad"][:5])))

        # the dropdowns: multi-select, counts move with the ticks
        page.goto(f"{BASE}/p/enamor/library")
        page.wait_for_selector(".lb-dd-b")
        total = int(page.locator(".lb-n b").inner_text().replace(",", ""))
        page.locator(".lb-row", has_text="Main message").locator(".lb-dd-b").click()
        opts = page.locator(".lb-dd-o:not([disabled])")
        a, b = opts.nth(1), opts.nth(2)
        na, nb = int(a.locator("small").inner_text().replace(",", "")), int(b.locator("small").inner_text().replace(",", ""))
        a.click(); b.click()
        page.keyboard.press("Escape")
        step("two main messages ticked = the sum of their counts",
             lambda: expect(page.locator(".lb-n b")).to_have_text(f"{na + nb:,}".replace(",", ",")))
        page.get_by_role("button", name="Clear filters").click()
        step("Clear filters brings back every creative", lambda: expect(page.locator(".lb-n b")).to_have_text(f"{total:,}"))
        page.locator(".lb-grid img, .lb-grid video").first.click()
        step("ad panel shows the insight it plays on", lambda: expect(page.locator(".ar-dl", has_text="The insight it plays on")).to_be_visible())
        page.keyboard.press("Escape")
        page.screenshot(path=str(SHOTS / "enamor-library.png"))

        for path in ("/p/enamor/creator-list", "/p/enamor/top-creators"):
            page.goto(BASE + path)
            page.wait_for_load_state("networkidle")
            step(f"{path} renders", lambda: expect(page.locator("h1, h2").first).to_be_visible())

        # ---------------- phone width
        m = browser.new_context(viewport={"width": 362, "height": 780})
        mp = m.new_page()
        watch(mp)
        for path in ("/", "/gaps", "/p/enamor/gaps", "/p/enamor/library", "/p/enamor/gaps?c=stages", "/p/enamor/creator-list"):
            mp.goto(BASE + path)
            mp.wait_for_load_state("networkidle")
            no_hscroll(mp, f"{path} at 362")
        mp.goto(f"{BASE}/p/enamor/library")
        mp.screenshot(path=str(SHOTS / "enamor-library-mobile.png"))
        m.close()

        page.goto(f"{BASE}/no/such/page")
        step("404 page", lambda: expect(page.get_by_role("heading", name="Page not found")).to_be_visible())
        browser.close()

    check(not CONSOLE, "no console errors or 5xx responses" + ("" if not CONSOLE else ":\n  " + "\n  ".join(CONSOLE[:10])))
    failed = [w for ok, w in RESULTS if not ok]
    print(f"\n{len(RESULTS) - len(failed)} passed, {len(failed)} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
