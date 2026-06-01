"""
CIDB Registered Stakeholders Scraper - Professional single-file version

Run:
    python cidb_pro_scraper.py

Install:
    python -m pip install --upgrade selenium pandas beautifulsoup4 lxml openpyxl
"""

import json
import re
import time
import traceback
from datetime import datetime
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

from selenium import webdriver
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.edge.options import Options as EdgeOptions
from selenium.webdriver.common.by import By
from selenium.common.exceptions import (
    StaleElementReferenceException,
    NoSuchElementException,
)
from selenium.webdriver.support.ui import WebDriverWait


URL = "https://cidbregistration.govmu.org/cidbfront/pages/listOfValidCertificates.xhtml"

TABS_TO_SCRAPE = [
    "Contractor",
    "Consultant",
    "Supplier",
    "Tradesman",
    "CAD Operator",
]

OUTPUT_DIR = Path("cidb_output")
OUTPUT_CSV = OUTPUT_DIR / "cidb_registered_stakeholders.csv"
OUTPUT_XLSX = OUTPUT_DIR / "cidb_registered_stakeholders.xlsx"
STATE_FILE = OUTPUT_DIR / "scraper_state.json"

WAIT_SECONDS = 40
SLEEP_AFTER_CLICK = 1.0

# None = all pages. Testing ke liye 2 kar do.
MAX_PAGES_PER_TAB = None

# True = browser hide. False = browser show.
HEADLESS = False


def clean_text(text: str) -> str:
    text = text.replace("\xa0", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def load_state() -> dict:
    if not STATE_FILE.exists():
        return {}
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_state(state: dict) -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def append_records(records: list[dict]) -> None:
    if not records:
        return

    OUTPUT_DIR.mkdir(exist_ok=True)
    df = pd.DataFrame(records)
    file_exists = OUTPUT_CSV.exists()

    df.to_csv(
        OUTPUT_CSV,
        mode="a",
        index=False,
        header=not file_exists,
        encoding="utf-8-sig",
    )


def finalize_output() -> None:
    if not OUTPUT_CSV.exists():
        print("No CSV created.")
        return

    df = pd.read_csv(OUTPUT_CSV, dtype=str).fillna("")
    before = len(df)

    df = df.drop_duplicates()
    after = len(df)

    df.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")
    df.to_excel(OUTPUT_XLSX, index=False)

    print("\nDONE")
    print(f"CSV saved:   {OUTPUT_CSV.resolve()}")
    print(f"Excel saved: {OUTPUT_XLSX.resolve()}")
    print(f"Rows before duplicate cleanup: {before}")
    print(f"Rows after duplicate cleanup:  {after}")


def start_browser() -> webdriver.Remote:
    """
    No webdriver_manager. No Service.
    Selenium Manager will handle the driver automatically.
    Chrome try karega, agar fail ho to Edge try karega.
    """
    chrome_error = None
    edge_error = None

    try:
        options = ChromeOptions()
        if HEADLESS:
            options.add_argument("--headless=new")
        options.add_argument("--start-maximized")
        options.add_argument("--disable-notifications")
        options.add_argument("--disable-popup-blocking")
        options.add_argument("--ignore-certificate-errors")
        options.add_argument("--ignore-ssl-errors=yes")
        options.add_argument("--disable-blink-features=AutomationControlled")

        driver = webdriver.Chrome(options=options)
        driver.set_page_load_timeout(120)
        print("Chrome driver started.")
        return driver

    except Exception:
        chrome_error = traceback.format_exc()
        print("\nChrome driver failed. Trying Edge now...")

    try:
        options = EdgeOptions()
        if HEADLESS:
            options.add_argument("--headless=new")
        options.add_argument("--start-maximized")
        options.add_argument("--disable-notifications")
        options.add_argument("--disable-popup-blocking")
        options.add_argument("--ignore-certificate-errors")
        options.add_argument("--ignore-ssl-errors=yes")

        driver = webdriver.Edge(options=options)
        driver.set_page_load_timeout(120)
        print("Edge driver started.")
        return driver

    except Exception:
        edge_error = traceback.format_exc()

    raise RuntimeError(
        "Browser driver start nahi hua.\n\n"
        "Chrome error:\n"
        f"{chrome_error}\n\n"
        "Edge error:\n"
        f"{edge_error}\n\n"
        "Solution:\n"
        "1) Chrome ya Edge browser update karo.\n"
        "2) Terminal me run karo: python -m pip install --upgrade selenium\n"
        "3) Jupyter ke bajaye .py file terminal se run karo.\n"
    )


def wait_ready(driver) -> None:
    WebDriverWait(driver, WAIT_SECONDS).until(
        lambda d: d.execute_script("return document.readyState") == "complete"
    )
    wait_ajax(driver)


def wait_ajax(driver) -> None:
    end = time.time() + WAIT_SECONDS

    while time.time() < end:
        try:
            jquery_done = driver.execute_script(
                "return (window.jQuery === undefined) || (jQuery.active === 0);"
            )

            primefaces_done = driver.execute_script(
                """
                if (window.PrimeFaces && PrimeFaces.ajax && PrimeFaces.ajax.Queue) {
                    return PrimeFaces.ajax.Queue.isEmpty();
                }
                return true;
                """
            )

            overlays = driver.find_elements(
                By.CSS_SELECTOR,
                ".ui-blockui, .ui-widget-overlay, .ui-dialog-mask, .ui-progressbar"
            )
            overlay_visible = any(x.is_displayed() for x in overlays)

            if jquery_done and primefaces_done and not overlay_visible:
                return

        except Exception:
            return

        time.sleep(0.25)


def js_click(driver, element) -> None:
    driver.execute_script(
        "arguments[0].scrollIntoView({block:'center', inline:'center'});",
        element,
    )
    time.sleep(0.2)
    driver.execute_script("arguments[0].click();", element)
    wait_ajax(driver)
    time.sleep(SLEEP_AFTER_CLICK)


def open_site(driver) -> None:
    print("Opening website...")
    driver.get(URL)
    wait_ready(driver)
    time.sleep(2)

    body_text = clean_text(driver.find_element(By.TAG_NAME, "body").text)
    if "List of Registered Stakeholders" not in body_text:
        print("Warning: page loaded but expected heading not found.")
    else:
        print("Website loaded successfully.")


def click_tab(driver, tab_name: str) -> bool:
    print(f"\nOpening tab: {tab_name}")
    wait_ajax(driver)

    xpaths = [
        f"//a[normalize-space()='{tab_name}']",
        f"//span[normalize-space()='{tab_name}']",
        f"//*[self::a or self::span][contains(normalize-space(), '{tab_name}')]",
    ]

    for xp in xpaths:
        elements = driver.find_elements(By.XPATH, xp)
        for el in elements:
            try:
                if el.is_displayed():
                    js_click(driver, el)
                    return True
            except StaleElementReferenceException:
                continue

    print(f"Tab not found: {tab_name}")
    return False


def active_panel(driver):
    panels = driver.find_elements(By.CSS_SELECTOR, ".ui-tabs-panel")

    visible = []
    for p in panels:
        try:
            txt = clean_text(p.text)
            style = (p.get_attribute("style") or "").lower()
            aria_hidden = (p.get_attribute("aria-hidden") or "").lower()

            if p.is_displayed() and txt and "display: none" not in style and aria_hidden != "true":
                visible.append(p)
        except StaleElementReferenceException:
            continue

    if visible:
        return visible[0]

    return driver.find_element(By.TAG_NAME, "body")


def visible_table_holder(driver):
    panel = active_panel(driver)

    candidates = panel.find_elements(By.CSS_SELECTOR, "div.ui-datatable, table")

    visible = []
    for c in candidates:
        try:
            if c.is_displayed() and clean_text(c.text):
                visible.append(c)
        except StaleElementReferenceException:
            continue

    if not visible:
        raise NoSuchElementException("No visible table found.")

    for c in visible:
        cls = c.get_attribute("class") or ""
        if "ui-datatable" in cls:
            return c

    return visible[0]


def extract_headers(table) -> list[str]:
    headers = []
    thead = table.find("thead")

    if not thead:
        return headers

    for th in thead.find_all("th"):
        h = clean_text(th.get_text(" "))
        h = re.sub(r"Filter by .*", "", h).strip()
        if h:
            headers.append(h)

    final = []
    seen = {}

    for h in headers:
        if h not in seen:
            seen[h] = 1
            final.append(h)
        else:
            seen[h] += 1
            final.append(f"{h}_{seen[h]}")

    return final


def extract_current_page(driver, category: str, page_number: int) -> list[dict]:
    wait_ajax(driver)

    holder = visible_table_holder(driver)
    html = holder.get_attribute("outerHTML")
    soup = BeautifulSoup(html, "lxml")

    table = soup.find("table")
    if table is None:
        return []

    headers = extract_headers(table)
    tbody = table.find("tbody")

    if not tbody:
        return []

    records = []

    for tr in tbody.find_all("tr", recursive=False):
        cells = [clean_text(td.get_text(" ")) for td in tr.find_all("td", recursive=False)]

        if not cells or all(c == "" for c in cells):
            continue

        if headers and len(headers) == len(cells):
            rec = dict(zip(headers, cells))
        else:
            rec = {f"col_{i + 1}": val for i, val in enumerate(cells)}

        rec["category"] = category
        rec["page_number"] = page_number
        rec["source_url"] = URL
        rec["scraped_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        records.append(rec)

    return records


def page_status(driver) -> str:
    try:
        text = clean_text(active_panel(driver).text)
        m = re.search(r"\(\s*\d+\s+of\s+\d+\s*\)", text, re.I)
        if m:
            return m.group(0)
    except Exception:
        pass
    return ""


def current_total_pages(driver):
    status = page_status(driver)
    m = re.search(r"\(\s*(\d+)\s+of\s+(\d+)\s*\)", status, re.I)

    if not m:
        return None, None

    return int(m.group(1)), int(m.group(2))


def next_button(driver):
    panel = active_panel(driver)

    selectors = [
        ".ui-paginator-next",
        "a[aria-label='Next Page']",
        "button[aria-label='Next Page']",
    ]

    for sel in selectors:
        for btn in panel.find_elements(By.CSS_SELECTOR, sel):
            try:
                if btn.is_displayed():
                    return btn
            except StaleElementReferenceException:
                continue

    # Website text sometimes shows next as NE.
    xpaths = [
        ".//*[normalize-space()='NE']",
        ".//*[normalize-space()='Next']",
        ".//*[contains(normalize-space(), 'Next')]",
    ]

    for xp in xpaths:
        for btn in panel.find_elements(By.XPATH, xp):
            try:
                if btn.is_displayed():
                    return btn
            except StaleElementReferenceException:
                continue

    return None


def is_disabled(element) -> bool:
    cls = (element.get_attribute("class") or "").lower()
    aria = (element.get_attribute("aria-disabled") or "").lower()
    disabled = element.get_attribute("disabled")

    return (
        "disabled" in cls
        or "ui-state-disabled" in cls
        or aria == "true"
        or disabled is not None
    )


def go_next(driver) -> bool:
    btn = next_button(driver)

    if btn is None:
        return False

    if is_disabled(btn):
        return False

    js_click(driver, btn)
    return True


def skip_to_page(driver, target_page: int) -> None:
    if target_page <= 1:
        return

    print(f"Resume: skipping to page {target_page}")

    while True:
        current, total = current_total_pages(driver)

        if current is None:
            return

        if current >= target_page:
            return

        if not go_next(driver):
            return


def scrape_tab(driver, tab_name: str, state: dict) -> int:
    if not click_tab(driver, tab_name):
        return 0

    completed = int(state.get(tab_name, {}).get("completed_page", 0))
    start_page = completed + 1

    skip_to_page(driver, start_page)

    total_rows = 0
    pages_done_in_this_run = 0

    while True:
        if MAX_PAGES_PER_TAB is not None and pages_done_in_this_run >= MAX_PAGES_PER_TAB:
            print(f"Testing limit reached for {tab_name}: {MAX_PAGES_PER_TAB} pages")
            break

        wait_ajax(driver)
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(0.25)

        current_page, total_pages = current_total_pages(driver)
        if current_page is None:
            current_page = start_page + pages_done_in_this_run

        status = page_status(driver)

        try:
            records = extract_current_page(driver, tab_name, current_page)
        except Exception as e:
            print(f"Extract failed on {tab_name} page {current_page}: {e}")
            records = []

        append_records(records)
        total_rows += len(records)
        pages_done_in_this_run += 1

        state[tab_name] = {
            "completed_page": current_page,
            "total_pages_seen": total_pages,
            "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        save_state(state)

        print(
            f"{tab_name} | page {current_page} {status} | "
            f"rows: {len(records)} | total rows this tab: {total_rows}"
        )

        if total_pages is not None and current_page >= total_pages:
            print(f"Last page reached for {tab_name}")
            break

        if not go_next(driver):
            print(f"No enabled Next button. Stopping {tab_name}")
            break

    return total_rows


def main():
    OUTPUT_DIR.mkdir(exist_ok=True)

    print("CIDB professional scraper started.")
    print("Output folder:", OUTPUT_DIR.resolve())

    state = load_state()
    driver = None

    try:
        driver = start_browser()
        open_site(driver)

        grand_total = 0

        for tab in TABS_TO_SCRAPE:
            rows = scrape_tab(driver, tab, state)
            grand_total += rows

        finalize_output()
        print(f"\nGrand total rows scraped in this run: {grand_total}")

    finally:
        if driver is not None:
            driver.quit()
            print("Browser closed.")


if __name__ == "__main__":
    main()
