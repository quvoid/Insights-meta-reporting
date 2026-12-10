"""End-to-end walk-through as a real user, in headless Chromium, against the production-style server.

    ../prod.sh start                               # public site + app + API + worker on http://localhost:5180
    uv run python tests/e2e/run_e2e.py             # prints one line per check, exits 1 on any failure

Creates a fresh account each run. Gives it editor access to the imported GRT workspace and viewer
access to a Snitch workspace through the database (the harness, not the UI, sets that up).
Only the Google source is selected in the new workspace so the run never scrapes Facebook.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from app.db import pool, tx  # noqa: E402

BASE = os.environ.get("E2E_BASE", "http://localhost:5180")
GRT = "south-india-jewellers"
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
    except Exception as e:  # noqa: BLE001  (a failed step is recorded, then the walk continues)
        check(False, f"{what}: {type(e).__name__}: {str(e).splitlines()[0][:160]}")


def no_hscroll(page: Page, label: str):
    for theme in ("light", "dark"):
        page.evaluate(f"document.documentElement.dataset.theme = '{theme}'")
        page.wait_for_timeout(150)
        sw, iw = page.evaluate("[document.documentElement.scrollWidth, innerWidth]")
        check(sw <= iw, f"{label} fits {iw}px in {theme} (scrollWidth {sw})")


def watch(page: Page):
    # Chrome logs every 4xx response as a console error; those are expected answers (validation, 404s),
    # so only other console errors count. 5xx responses are recorded separately below.
    page.on("console", lambda m: m.type == "error" and "Failed to load resource" not in m.text
            and CONSOLE.append(f"{page.url}: {m.text[:200]}"))
    page.on("pageerror", lambda e: CONSOLE.append(f"{page.url}: pageerror {e}"))
    page.on("response", lambda r: r.status >= 500 and CONSOLE.append(f"{r.status} {r.url}"))


def main():
    stamp = int(time.time())
    email = f"e2e{stamp}@example.com"
    pool.open()
    with tx() as c:
        c.execute("DELETE FROM rate_limits")
    SHOTS.mkdir(exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        watch(page)

        # ---------------- landing
        page.goto(BASE)
        step("landing has a sign-in link", lambda: expect(page.get_by_role("link", name="Sign in").first).to_be_visible())
        step("landing headline", lambda: expect(page.get_by_role("heading", level=1)).to_contain_text("competitors’ ads"))
        step("hero shows the real dashboard", lambda: expect(page.locator(".shot img")).to_be_visible())
        step("gallery shows real views", lambda: expect(page.locator(".gal-t img")).to_have_count(6))
        page.get_by_role("link", name="Features").first.click()
        step("Features page", lambda: expect(page.get_by_role("heading", level=1)).to_contain_text("Everything your competitors run"))
        page.get_by_role("link", name="Meta ads").first.click()
        step("feature page has breadcrumbs", lambda: expect(page.get_by_label("Breadcrumb")).to_contain_text("Features"))
        page.get_by_role("button", name="Is this data public?").click()
        step("FAQ opens", lambda: expect(page.get_by_text("Every ad comes from Meta")).to_be_visible())
        page.get_by_role("link", name="Start free").first.click()
        step("Start free goes to sign-up", lambda: expect(page).to_have_url(f"{BASE}/signup"))
        step("sign-up page has no app sidebar", lambda: expect(page.locator(".side")).to_have_count(0))

        # ---------------- sign-up
        page.get_by_role("button", name="Create account").click()
        step("empty sign-up shows an error", lambda: expect(page.get_by_role("alert")).to_be_visible())
        page.get_by_label("Name").fill("E2E Tester")
        page.get_by_label("Work email").fill("not-an-email")
        page.get_by_label("Password").fill("short")
        page.get_by_role("button", name="Create account").click()
        step("bad email and short password explained", lambda: expect(page.get_by_role("alert")).to_have_text(
            "Enter a valid email address. Use a password of at least 10 characters"))
        page.get_by_label("Work email").fill(email)
        page.get_by_label("Password").fill(f"e2e-pass-{stamp}")
        page.get_by_role("button", name="Create account").click()
        step("sign-up lands on the client picker", lambda: expect(page).to_have_url(f"{BASE}/app"))
        step("picker asks to pick a client", lambda: expect(page.get_by_role("heading", name="Pick a client")).to_be_visible())
        step("picker doesn't jump into one client", lambda: expect(page.locator(".csw-btn")).to_contain_text("Pick a client"))

        # ---------------- onboarding
        page.get_by_role("link", name="New client").first.click()
        page.wait_for_url("**/new")
        page.get_by_label("New workspace").fill("E2E Fashion")
        page.get_by_role("button", name="Create").click()
        step("new workspace opens setup", lambda: expect(page).to_have_url(lambda u: "/setup/brand" in u) if False else
             page.wait_for_url("**/setup/brand"))
        step("step heading has focus", lambda: expect(page.get_by_role("heading", level=1)).to_be_focused())
        page.get_by_role("button", name="Continue").click()
        step("can't continue without a brand", lambda: expect(page.get_by_role("alert")).to_contain_text("Add your brand"))
        page.get_by_label("Website").fill("snitch.co.in")
        page.get_by_role("button", name="Find details").click()
        step("detection fills the brand name", lambda: expect(page.get_by_label("Brand name")).not_to_have_value("", timeout=25000))
        page.get_by_role("button", name="Continue").click()
        page.wait_for_url("**/setup/competitors")

        page.get_by_label("Competitor 1").fill("first-to-remove.example")
        page.get_by_role("button", name="Add another competitor").click()
        page.get_by_label("Competitor 2").fill("bewakoof.com")
        page.get_by_role("button", name="Remove this competitor").first.click()
        step("removing a row keeps the other row's value", lambda: expect(page.get_by_label("Competitor 1")).to_have_value("bewakoof.com"))
        page.get_by_role("button", name="Continue").click()
        step("competitor needs details before continuing", lambda: expect(page.get_by_role("alert")).to_contain_text("at least one competitor"))
        page.get_by_role("button", name="Find details").click()
        expect(page.get_by_label("Brand name")).not_to_have_value("", timeout=25000)
        page.get_by_role("button", name="Continue").click()
        page.wait_for_url("**/setup/market")

        page.get_by_label("Fashion and apparel").check()
        page.get_by_label("Hindi").check()
        rows_before = page.locator("table.cal tbody tr").count()
        page.locator("table.cal tbody tr").first.get_by_role("button").click()
        page.get_by_role("button", name="Add a date").click()
        step("calendar rows can be removed and added", lambda: expect(page.locator("table.cal tbody tr")).to_have_count(rows_before))
        no_hscroll(page, "setup/market at 1440")
        page.get_by_role("button", name="Continue").click()
        page.wait_for_url("**/setup/sources")
        for label in ("Meta Ad Library", "Instagram creators", "YouTube channel", "Transcripts and image text"):
            page.get_by_label(label).uncheck()
        page.get_by_label("Google Ads Transparency").uncheck()
        page.get_by_role("button", name="Continue").click()
        step("at least one source required", lambda: expect(page.get_by_role("alert")).to_contain_text("at least one source"))
        page.get_by_label("Google Ads Transparency").check()
        page.get_by_role("button", name="Continue").click()
        page.wait_for_url("**/setup/review")
        step("review lists the competitor", lambda: expect(page.locator(".review")).to_contain_text("Bewakoof"))
        step("review drops the blank calendar row", lambda: expect(page.locator(".review")).to_contain_text(f"{rows_before - 1} dates"))
        page.get_by_role("link", name="Back").click()
        step("Back returns to the previous step", lambda: page.wait_for_url("**/setup/sources"))
        page.get_by_role("button", name="Continue").click()
        page.get_by_role("button", name="Start collecting").click()
        step("build screen opens", lambda: page.wait_for_url("**/building"))
        step("build screen shows both brands", lambda: expect(page.locator("tbody tr")).to_have_count(2))
        step("build screen hides unselected sources", lambda: expect(page.get_by_role("columnheader", name="Meta")).to_have_count(0))
        page.goto(f"{BASE}/app")
        step("picker shows the new client collecting", lambda: expect(page.locator(".pick", has_text="E2E Fashion")).to_contain_text("Collecting data"))

        # ---------------- access set-up by the harness
        with tx() as c:
            uid = c.execute("SELECT id FROM users WHERE email = %s", (email,)).fetchone()["id"]
            c.execute("INSERT INTO members (workspace_id, user_id, role) SELECT id, %s, 'editor' FROM workspaces WHERE slug = %s", (uid, GRT))
            c.execute("INSERT INTO members (workspace_id, user_id, role) SELECT id, %s, 'viewer' FROM workspaces WHERE slug = 'snitch-cc49'", (uid,))

        # ---------------- picker → GRT, one client in the sidebar
        page.goto(f"{BASE}/app")
        page.locator(".pick", has_text="South India jewellers").click()
        step("picking GRT opens Insights", lambda: page.wait_for_url("**/insights"))
        step("no weekly brief in GRT's sidebar", lambda: expect(page.locator(".side").get_by_role("link", name="Weekly brief")).to_have_count(0))
        step("sidebar shows GRT's pages", lambda: expect(page.locator(".side")).to_contain_text("Cross-brand data"))
        step("sidebar hides other clients' brands", lambda: expect(page.locator(".side")).not_to_contain_text("Palmonas"))
        step("every GRT brand has a logo", lambda: expect(page.locator(".side .navlist .ph:not(.dot)")).to_have_count(0))
        page.locator(".csw-btn").click()
        page.locator(".csw-menu").get_by_role("menuitem", name="D2C creator brands").click()
        step("switcher changes client", lambda: expect(page.locator(".side")).to_contain_text("Palmonas"))
        step("every D2C brand has a logo", lambda: expect(page.locator(".side .navlist .ph:not(.dot)")).to_have_count(0))
        page.goto(f"{BASE}/insights")
        step("Insights page shows key learnings", lambda: expect(page.locator(".lc-card").first).to_be_visible())
        step("Insights covers hooks, search, creators and mix", lambda: [expect(page.locator(f"#{i}")).to_be_visible() for i in ("youtube", "meta", "search", "creators", "mix")])
        step("Insights sidebar entry", lambda: expect(page.locator(".side").get_by_role("link", name="Insights")).to_be_visible())
        page.get_by_role("button", name="Next learning").first.click()
        step("carousel moves to the next learning", lambda: expect(page.locator(".lc-slide[data-active] .lc-n").first).to_contain_text("02"))
        page.locator(".lc-slide[data-active] .lc-go").first.click()
        step("a learning opens its evidence", lambda: expect(page.locator(".evd tbody tr").first).to_be_visible())
        step("evidence rows link to the source", lambda: expect(page.locator(".evd tbody a.lnk").first).to_have_attribute("href", lambda: None) if False else
             check(page.locator(".evd tbody a.lnk").first.get_attribute("href").startswith("http"), "evidence link is a URL"))
        page.keyboard.press("Escape")
        step("Escape closes the evidence", lambda: expect(page.locator(".evd")).to_have_count(0))
        step("What the ads say section", lambda: expect(page.locator("#say .heat-r").first).to_be_visible())
        page.locator("#say .heat-r span.clk").first.click()
        step("an offer cell opens transcripts", lambda: expect(page.locator(".evd tbody tr").first).to_be_visible())
        page.keyboard.press("Escape")
        page.locator("#search .heat-r span.clk").first.click()
        step("a grid cell opens its rows", lambda: expect(page.locator(".evd-h h2")).to_contain_text("search ads"))
        page.keyboard.press("Escape")
        page.goto(f"{BASE}/transcripts")
        step("Transcripts page loads", lambda: expect(page.locator(".tkpis")).to_be_visible())
        page.get_by_role("tab", name="YouTube").click()
        step("platform tab filters the library", lambda: expect(page.locator("#library tbody tr").first).to_contain_text("YouTube"))
        page.fill("#library input[type=search]", "making")
        step("library search works", lambda: expect(page.locator("#library tbody tr").first).to_contain_text("making", ignore_case=True))
        page.goto(f"{BASE}/regional/khazana/insights")
        step("brand Insights tab shows what sets it apart", lambda: expect(page.locator("#b-apart .lc-card").first).to_be_visible(timeout=20000))
        page.locator("#b-creators tbody tr").first.click()
        step("a creator row opens their posts", lambda: expect(page.locator(".evd tbody tr").first).to_be_visible())
        page.keyboard.press("Escape")
        page.goto(f"{BASE}/regional/grt/strategy")
        step("Strategy now holds the old Summary playbook", lambda: expect(page.get_by_role("heading", name="Playbook")).to_be_visible())
        page.goto(f"{BASE}/regional/grt/summary")
        step("old Summary link redirects to Strategy", lambda: page.wait_for_url("**/regional/grt/strategy"))
        page.goto(f"{BASE}/regional")
        step("old Regional overview redirects to the brief", lambda: page.wait_for_url("**/intel"))
        step("takeaway is not a black slab", lambda: expect(page.locator(".callout").first).not_to_have_css("background-color", "rgb(17, 17, 19)"))
        page.goto(f"{BASE}/regional/data")
        page.wait_for_load_state("networkidle")
        mark = page.locator(".page [title], .page [data-tip]").first
        mark.click()
        step("tapping a chart mark shows its tooltip", lambda: expect(page.locator(".tip")).to_be_visible())

        # ---------------- GRT brief
        page.goto(f"{BASE}/w/{GRT}")
        page.locator(".dl summary").click()
        step("Download menu offers CSV", lambda: expect(page.locator(".dl-menu").get_by_role("link", name="CSV")).to_be_visible())
        with page.expect_download() as deck:
            page.locator(".dl-menu").get_by_role("link", name="Slides").click()
        step("brief downloads as slides", lambda: check(deck.value.suggested_filename == f"{GRT}-brief.pptx"
                                                        and Path(deck.value.path()).read_bytes()[:2] == b"PK", deck.value.suggested_filename))
        step("GRT brief loads findings", lambda: expect(page.locator("article.fd").first).to_be_visible())
        n = page.locator("article.fd").count()
        check(n >= 10, f"GRT brief has {n} findings")
        step("summary is the hand-written one", lambda: expect(page.locator(".takeaway")).to_contain_text("two-speed market"))
        step("origin line names the import", lambda: expect(page.get_by_text("Imported from the Schbang dashboard")).to_be_visible())
        step("editor can't approve (owner only)", lambda: expect(page.get_by_role("button", name="Approve")).to_have_count(0))
        page.locator(".toc a").nth(2).click()
        step("findings index jumps to the finding", lambda: expect(page.locator("article.fd").nth(2)).to_be_in_viewport())
        box = page.locator("article.fd").first.locator("textarea")
        box.fill("Benchmark on reach, not ad count.")
        box.locator("xpath=../..").get_by_role("button", name="Save").click()
        step("recommendation saves", lambda: expect(page.get_by_role("status").first).to_contain_text("Saved"))
        page.reload()
        step("recommendation persists after reload", lambda: expect(page.locator("article.fd").first.locator("textarea")).to_have_value("Benchmark on reach, not ad count."))
        page.locator("article.fd").first.locator("textarea").fill("")
        page.locator("article.fd").first.get_by_role("button", name="Save").click()
        page.screenshot(path=str(SHOTS / "grt-brief.png"), full_page=False)

        # ---------------- brand page
        page.locator(".brand-strip").get_by_role("link", name="GRT").click()
        step("brand page header", lambda: expect(page.get_by_role("heading", level=1)).to_contain_text("GRT"))
        step("GRT KPIs match the dashboard", lambda: expect(page.locator(".kpis")).to_contain_text("1,828"))
        step("hand-written strategy line", lambda: expect(page.locator(".brand-take")).to_contain_text("Tamil-first"))
        page.screenshot(path=str(SHOTS / "grt-strategy.png"))
        page.get_by_role("tab", name="Strategy").focus()
        page.keyboard.press("ArrowRight")
        step("ArrowRight moves to the Meta ads tab", lambda: page.wait_for_url("**/b/grt/meta"))
        step("focus follows the tab", lambda: expect(page.get_by_role("tab", name="Meta ads")).to_be_focused())
        step("Meta table loads", lambda: expect(page.locator("table.data tbody tr").first).to_be_visible())
        with page.expect_download() as dl:
            page.get_by_role("link", name="Download CSV").click()
        step("table downloads as CSV", lambda: check(dl.value.suggested_filename.endswith("-grt-meta.csv"), dl.value.suggested_filename))
        total = page.locator(".tbar [aria-live]").inner_text()
        page.get_by_label("Search").fill("Diwali")
        step("search narrows the table", lambda: expect(page.locator(".tbar [aria-live]")).not_to_have_text(total, timeout=5000))
        page.get_by_label("Search").fill("zzzz-no-match")
        step("no-match empty state", lambda: expect(page.get_by_text("Nothing matches that search")).to_be_visible())
        page.get_by_label("Search").fill("")
        page.get_by_label("Live only").check()
        step("live-only filter applies", lambda: expect(page.locator("tbody")).not_to_contain_text("Ended"))
        page.get_by_label("Live only").uncheck()
        page.get_by_role("button", name="Next").click()
        step("pagination moves to page 2", lambda: expect(page.locator(".pager")).to_contain_text("51–100"))
        page.keyboard.press("End") if False else None
        page.get_by_role("tab", name="Creators").click()
        step("creators table loads", lambda: expect(page.locator("table.data tbody tr").first).to_be_visible())
        page.get_by_role("tab", name="Google & YouTube").click()
        step("Google table loads", lambda: expect(page.locator("table.data tbody tr").first).to_be_visible())
        step("sticky table header", lambda: expect(page.locator("table.data thead th").first).to_have_css("position", "sticky"))

        page.locator(".brand-strip").get_by_role("link", name="Lalitha").click()
        step("switching brand keeps the tab", lambda: page.wait_for_url("**/b/lalitha/google"))
        page.get_by_role("tab", name="Strategy").click()
        page.get_by_role("button", name="Edit How to beat them").click()
        page.get_by_label("How to beat them, one point per line").fill("Out-post them in Tamil\nUse micro creators")
        page.get_by_role("button", name="Save").click()
        step("profile edit saves", lambda: expect(page.locator(".pane").nth(1)).to_contain_text("Use micro creators"))
        page.get_by_role("button", name="Edit How to beat them").click()
        page.get_by_label("How to beat them, one point per line").fill("")
        page.get_by_role("button", name="Save").click()
        step("clearing restores the empty prompt", lambda: expect(page.locator(".pane").nth(1)).to_contain_text("We don’t generate this part"))
        page.goto(f"{BASE}/w/{GRT}/b/nobody")
        step("unknown brand shows a clear message", lambda: expect(page.get_by_text("Can’t open this brand")).to_be_visible())

        # ---------------- viewer
        page.goto(f"{BASE}/w/snitch-cc49")
        step("viewer sees no edit controls", lambda: (expect(page.get_by_role("button", name="Refresh data")).to_have_count(0),
                                                    expect(page.locator("textarea")).to_have_count(0)))
        step("viewer isn't sent to setup", lambda: expect(page.get_by_role("link", name="Go to setup")).to_have_count(0))
        step("viewer told the brief isn't shared yet", lambda: expect(page.get_by_text("Not shared yet")).to_be_visible())
        page.goto(f"{BASE}/w/snitch-cc49/b/snitch")
        step("viewer brand page has no Edit", lambda: expect(page.get_by_role("button", name="Edit", exact=False)).to_have_count(0))

        # ---------------- mobile
        m = browser.new_context(viewport={"width": 362, "height": 780}, storage_state=ctx.storage_state())
        mp = m.new_page()
        watch(mp)
        for path in ("/", "/app", f"/w/{GRT}", f"/w/{GRT}/b/grt", f"/w/{GRT}/b/grt/meta", f"/w/{GRT}/b/malabar/google",
                     f"/w/{GRT}/b/thangamayil/instagram", "/w/snitch-cc49", "/login", "/features/", "/regional/grt/strategy", "/intel", "/insights", "/transcripts", "/regional/grt/insights"):
            mp.goto(BASE + path)
            mp.wait_for_load_state("networkidle")
            no_hscroll(mp, f"{path} at 362")
        mp.goto(f"{BASE}/w/{GRT}/b/grt")
        mp.screenshot(path=str(SHOTS / "grt-mobile.png"), full_page=True)
        m.close()

        # ---------------- sign out, guards, 404
        page.goto(f"{BASE}/app")
        page.get_by_role("button", name="Sign out").click()
        step("sign out goes to sign-in", lambda: page.wait_for_url("**/login"))
        page.goto(f"{BASE}/w/{GRT}")
        step("signed-out deep link goes to sign-in with next", lambda: page.wait_for_url("**/login?next=*"))
        page.get_by_label("Work email").fill(email)
        page.get_by_label("Password").fill(f"e2e-pass-{stamp}")
        page.get_by_role("button", name="Sign in").click()
        step("sign-in returns to the deep link", lambda: page.wait_for_url(f"**/w/{GRT}"))
        page.goto(f"{BASE}/no/such/page")
        step("404 page", lambda: expect(page.get_by_role("heading", name="Page not found")).to_be_visible())
        browser.close()

    check(not CONSOLE, "no console errors or 5xx responses" + ("" if not CONSOLE else ":\n  " + "\n  ".join(CONSOLE[:10])))
    failed = [w for ok, w in RESULTS if not ok]
    print(f"\n{len(RESULTS) - len(failed)} passed, {len(failed)} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
