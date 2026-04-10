"""
Gilbut 도서 검색 목록(https://www.gilbut.co.kr/search/search_book_list) 크롤링 → CSV
Playwright 사용 (Cursor의 Playwright MCP와 동일한 브라우저 자동화 스택).

다음 페이지는 하단 `.paging`의 페이지 번호 링크를 클릭해 이동한다.

사용:
  python gilbut_crawl.py
  python gilbut_crawl.py --max-pages 3 --out books.csv
"""
from __future__ import annotations

import argparse
import csv
import re
from urllib.parse import urljoin

from playwright.sync_api import sync_playwright

BASE = "https://www.gilbut.co.kr"
LIST_URL = f"{BASE}/search/search_book_list"

DATE_RE = re.compile(r"^\d{4}\.\d{2}\.\d{2}$")


def parse_detail(text: str) -> tuple[str, str, str, str]:
    """span.detail 본문 → price, pages, authors, pub_date (날짜 뒤 난이도 태그는 제외)."""
    lines = [ln.strip() for ln in text.replace("\r", "").split("\n") if ln.strip()]
    price_i = pages_i = date_i = -1
    for i, ln in enumerate(lines):
        if price_i < 0 and (ln.startswith("￦") or (ln.endswith("원") and "," in ln)):
            price_i = i
        if pages_i < 0 and "쪽" in ln and re.search(r"\d", ln):
            pages_i = i
        if DATE_RE.match(ln):
            date_i = i
            break
    price = lines[price_i] if price_i >= 0 else ""
    pages = lines[pages_i] if pages_i >= 0 else ""
    pub_date = lines[date_i] if date_i >= 0 else ""
    # 저자: '쪽' 다음 줄 ~ 출간일 직전 (여러 줄이면 이어붙임)
    if date_i >= 0:
        after_pages = pages_i + 1 if pages_i >= 0 else (price_i + 1 if price_i >= 0 else 0)
        authors = ", ".join(lines[after_pages:date_i]) if after_pages < date_i else ""
    else:
        authors = ""
    return price, pages, authors, pub_date


def click_paging_page(page, page_num: int) -> None:
    """하단 `.paging`에서 해당 페이지 번호를 클릭해 목록을 전환한다."""
    btn = page.locator(".paging a.btn_page").filter(
        has_text=re.compile(rf"^\s*{page_num}\s*$")
    )
    btn.first.click()
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(1500)


def scrape_page(page) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    main = page.locator("#book_list .book_list_main").first
    items = main.locator("li.list_el")
    n = items.count()
    for i in range(n):
        li = items.nth(i)
        info = li.locator("div.info").first
        title_el = info.locator("span.title").first
        desc_el = info.locator("span.desc").first
        detail_el = info.locator("span.detail").first
        link_el = info.locator("a[href*='/book/view']").first
        img_el = li.locator("a.link_book img").first

        title = title_el.inner_text().strip()
        desc = desc_el.inner_text().strip() if desc_el.count() else ""
        detail_raw = detail_el.inner_text().strip() if detail_el.count() else ""
        href = link_el.get_attribute("href") or ""
        url = urljoin(BASE, href) if href else ""
        bookcode = ""
        if "bookcode=" in href:
            bookcode = href.split("bookcode=", 1)[-1].split("&")[0]
        img_src = img_el.get_attribute("src") or ""

        price, pages, authors, pub_date = parse_detail(detail_raw)
        rows.append(
            {
                "bookcode": bookcode,
                "title": title,
                "description": desc,
                "price": price,
                "pages": pages,
                "authors": authors,
                "pub_date": pub_date,
                "detail_raw": detail_raw.replace("\n", " | "),
                "url": url,
                "image_url": img_src,
            }
        )
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description="Gilbut search_book_list → CSV")
    ap.add_argument("--out", default="gilbut_books.csv", help="출력 CSV 경로")
    ap.add_argument("--max-pages", type=int, default=1, help="가져올 페이지 수 (기본 1)")
    ap.add_argument("--headless", action="store_true", default=True)
    ap.add_argument("--no-headless", action="store_false", dest="headless")
    args = ap.parse_args()

    all_rows: list[dict[str, str]] = []
    fieldnames = [
        "bookcode",
        "title",
        "description",
        "price",
        "pages",
        "authors",
        "pub_date",
        "detail_raw",
        "url",
        "image_url",
    ]

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=args.headless)
        page = browser.new_page()
        page.goto(LIST_URL, wait_until="networkidle", timeout=90_000)
        page.wait_for_timeout(1500)

        for pg in range(1, args.max_pages + 1):
            if pg > 1:
                click_paging_page(page, pg)
            batch = scrape_page(page)
            if not batch:
                break
            all_rows.extend(batch)

        browser.close()

    with open(args.out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        w.writerows(all_rows)

    print(f"Saved {len(all_rows)} rows to {args.out}")


if __name__ == "__main__":
    main()
