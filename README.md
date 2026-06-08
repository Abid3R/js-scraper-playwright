# JavaScript-Rendered Site Scraper (Playwright)

A scraper I built that drives a real browser to extract data from pages
that need JavaScript to render. Standard HTTP requests return an empty shell
on these sites — only a real browser executing the JS reveals the actual content.

## Why Playwright instead of Selenium

[Playwright](https://playwright.dev/python/) is the modern choice for browser
automation:

| | Selenium | Playwright |
|---|---|---|
| install browser | install ChromeDriver yourself, match Chrome version | `python -m playwright install chromium` once |
| flakiness | many `time.sleep(2)` band-aids | built-in auto-wait |
| async support | bolt-on | first-class sync + async API |
| selectors | one CSS engine | CSS + text + role + XPath |

The *lesson* (drive a real browser to scrape pages whose markup is rendered
by client-side JavaScript) is the same. The code is shorter.

## What you'll learn

- Why a stdlib HTTP fetch fails on a JS-rendered page (the project's
  `compare` subcommand proves this in two lines of output)
- The Playwright sync API: `launch` → `new_page` → `goto` → `wait_for_selector`
- Running JavaScript inside the page (`page.evaluate(...)`) to extract
  structured data in one round-trip instead of N
- Clicking through pagination in a browser and waiting for the new DOM
- Headless vs headed mode (watch the browser actually click)
- Full-page screenshots as proof the page rendered

## Target site

We scrape <http://quotes.toscrape.com/js/> — the same site Project 02 hit,
but the **JS twin**. Open it in `curl` and you get an empty
`<div id="quotes">`; the actual quote markup is injected by a script tag
at load time. Exactly the kind of page that defeats Project 02's
`urllib + html.parser` approach.

## Setup

```cmd
pip install playwright
python -m playwright install chromium
```

The second command downloads a private copy of Chromium (~150 MB) into
`%LOCALAPPDATA%\ms-playwright`. It does not touch any browser you already
have installed.

## Run it

```cmd
:: prove the lesson — 0 quotes raw vs 10 quotes rendered
python scraper.py compare

:: pull every quote across all paginated pages (~10 pages, 100 quotes)
python scraper.py crawl

:: same crawl, but watch the browser do it
python scraper.py crawl --headed

:: render a single page to PNG
python scraper.py screenshot --page 1
```

## Example output

`compare` makes the JS-rendering problem visible without any words:

```
raw HTML (urllib)    quote divs: 0
rendered DOM (browser) quote divs: 10

=> the page is empty until JavaScript runs.
   project 02's stdlib parser would return zero quotes here.
   that's why we needed a real browser.
```

`crawl` walks every page:

```
  page 1: extracted 10 quote(s)
  page 2: extracted 10 quote(s)
  ...
  page 10: extracted 10 quote(s)
saved 100 quotes to quotes-js.json
```

A record in `quotes-js.json`:

```json
{
  "text": "The world as we have created it is a process of our thinking. ...",
  "author": "Albert Einstein",
  "tags": ["change", "deep-thoughts", "thinking", "world"]
}
```

## Why `page.evaluate` instead of locators

You can extract data with Playwright two ways:

```python
# A) one locator call per field, per quote — N round-trips per page
texts = page.locator("div.quote span.text").all_inner_texts()
authors = page.locator("div.quote small.author").all_inner_texts()
# ...then zip them together

# B) one round-trip, returning a JSON-ready list
quotes = page.evaluate("""
    () => Array.from(document.querySelectorAll('div.quote')).map(n => ({
        text:   n.querySelector('span.text')?.innerText,
        author: n.querySelector('small.author')?.innerText,
        tags:   Array.from(n.querySelectorAll('a.tag')).map(t => t.innerText)
    }))
""")
```

This project picks (B). It's faster, keeps the per-quote relationships
explicit (text/author/tags belong together), and is easier to debug —
you can paste the same expression into the browser's devtools console.

## Try this next

- Add an `--async` mode using `playwright.async_api` and `asyncio.gather`
  to crawl multiple pages in parallel.
- Use `page.route()` to block image/font/CSS requests and watch the crawl
  speed up noticeably.
- Swap the target for a site with infinite scroll
  ([infinite-scroll demo](http://quotes.toscrape.com/scroll)) and replace
  the pagination click with a `page.evaluate("window.scrollTo(...)")` loop.
- Add a login flow — `/login` on the same site has a fake credential field
  to practice cookie/session handling.
