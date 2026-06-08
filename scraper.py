"""
Project 03 — Scrape a JavaScript-rendered website with Playwright.

The original project-based-learning entry uses Selenium WebDriver. Selenium
still works fine in 2026 but Playwright has eaten its lunch for new code —
auto-downloads its own browser, single API, much less flaky. The *lesson*
(driving a real browser to scrape pages that need JavaScript to render) is
identical.

We target http://quotes.toscrape.com/js/ — the same site as project 02, but
the JS version. Open it in curl/urllib and you get an empty <div id="quotes">
shell; the actual quote markup is injected by client-side JavaScript on load.
That's exactly the kind of page where project 02's stdlib `html.parser`
breaks down and a real browser becomes necessary.

What this script does:
  1. Launches a headless Chromium via Playwright.
  2. Navigates to /js/, waits for the JS-injected `.quote` nodes to exist.
  3. Extracts (text, author, tags) per quote with a single JS evaluate.
  4. Clicks the "Next" link in-page, waits for the new quotes, repeats.
  5. Saves everything to quotes-js.json.
  6. Optional `screenshot` subcommand renders the rendered DOM to PNG —
     useful proof that JS actually ran.

Run:
    python scraper.py crawl
    python scraper.py crawl --headed             # watch the browser
    python scraper.py screenshot --page 3
    python scraper.py compare                    # JS-rendered vs raw HTML
"""

import argparse
import json
import sys

from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

# UTF-8 stdout for Windows so smart quotes render.
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

BASE = "http://quotes.toscrape.com/js/"
CACHE = "quotes-js.json"


# ---------------------------------------------------------------------------
# DOM extraction — runs *inside* the browser, returns plain JSON.
# ---------------------------------------------------------------------------

EXTRACT_JS = """
() => {
    const nodes = document.querySelectorAll('div.quote');
    return Array.from(nodes).map(n => ({
        text:   n.querySelector('span.text')?.innerText.trim() ?? '',
        author: n.querySelector('small.author')?.innerText.trim() ?? '',
        tags:   Array.from(n.querySelectorAll('a.tag')).map(t => t.innerText.trim())
    }));
}
"""


# ---------------------------------------------------------------------------
# Crawler
# ---------------------------------------------------------------------------

def crawl(headed=False):
    """Drive a real browser across every page and harvest quotes."""
    all_quotes = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=not headed)
        ctx = browser.new_context()
        page = ctx.new_page()

        page.goto(BASE)
        page_num = 0
        while True:
            page_num += 1
            # Wait for the JS to inject at least one quote into the DOM.
            try:
                page.wait_for_selector("div.quote", timeout=10_000)
            except PWTimeout:
                print(f"  page {page_num}: no quotes appeared in time", file=sys.stderr)
                break

            quotes = page.evaluate(EXTRACT_JS)
            print(f"  page {page_num}: extracted {len(quotes)} quote(s)")
            # Clean smart-quote wrapping characters Project 02 also stripped.
            for q in quotes:
                q["text"] = q["text"].strip("\u201c\u201d\"")
            all_quotes.extend(quotes)

            # Look for a "Next" link rendered by the JS. If it isn't there,
            # we've hit the last page.
            next_link = page.query_selector("li.next > a")
            if not next_link:
                break
            next_link.click()
            # New quotes get rendered async — wait until the first old one is gone.
            page.wait_for_load_state("networkidle")

        browser.close()
    return all_quotes


def cmd_crawl(args):
    quotes = crawl(headed=args.headed)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump({"quotes": quotes}, f, indent=2, ensure_ascii=False)
    print(f"saved {len(quotes)} quotes to {args.out}")


def cmd_screenshot(args):
    """Render a single listing page and dump it to PNG."""
    out = args.out or f"page-{args.page}.png"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_context().new_page()
        page.goto(f"{BASE}page/{args.page}/")
        page.wait_for_selector("div.quote", timeout=10_000)
        page.screenshot(path=out, full_page=True)
        browser.close()
    print(f"saved {out}")


def cmd_compare(args):
    """Side-by-side proof of why we need a browser at all.

    Fetches /js/ over plain HTTP and counts quote divs. Then opens it in a
    real browser, waits for JS, and counts again. The mismatch is the lesson.
    """
    import re
    from urllib.request import Request, urlopen

    req = Request(BASE, headers={"User-Agent": "compare/1.0"})
    with urlopen(req, timeout=10) as r:
        raw = r.read().decode("utf-8", errors="replace")
    raw_count = len(re.findall(r'class="quote"', raw))

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_context().new_page()
        page.goto(BASE)
        page.wait_for_selector("div.quote", timeout=10_000)
        rendered_count = page.evaluate("() => document.querySelectorAll('div.quote').length")
        browser.close()

    print(f"raw HTML (urllib)    quote divs: {raw_count}")
    print(f"rendered DOM (browser) quote divs: {rendered_count}")
    if raw_count == 0 and rendered_count > 0:
        print("\n=> the page is empty until JavaScript runs.")
        print("   project 02's stdlib parser would return zero quotes here.")
        print("   that's why we needed a real browser.")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    p = argparse.ArgumentParser(description="Scrape the JS version of quotes.toscrape.com.")
    sub = p.add_subparsers(dest="cmd", required=True)

    pc = sub.add_parser("crawl", help="walk every page and save JSON")
    pc.add_argument("--headed", action="store_true",
                    help="show the browser window instead of running headless")
    pc.add_argument("--out", default=CACHE)
    pc.set_defaults(func=cmd_crawl)

    pss = sub.add_parser("screenshot", help="render a page to PNG")
    pss.add_argument("--page", type=int, default=1)
    pss.add_argument("--out")
    pss.set_defaults(func=cmd_screenshot)

    pcm = sub.add_parser("compare", help="raw HTML vs JS-rendered DOM")
    pcm.set_defaults(func=cmd_compare)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
