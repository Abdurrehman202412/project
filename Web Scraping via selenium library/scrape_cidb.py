import time
import csv
import logging
from pathlib import Path

import pandas as pd

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium import webdriver

def create_driver(headless=False):
    options = webdriver.ChromeOptions()

    if headless:
        options.add_argument("--headless=new")

    options.add_argument("--start-maximized")
    options.add_argument("--disable-notifications")
    options.add_argument("--disable-popup-blocking")
    options.add_argument("--disable-blink-features=AutomationControlled")

    # Selenium Manager will automatically find/download correct ChromeDriver
    driver = webdriver.Chrome(options=options)

    return driver
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    StaleElementReferenceException,
    NoSuchElementException,
    ElementClickInterceptedException,
)

from webdriver_manager.chrome import ChromeDriverManager


URL = "https://cidbregistration.govmu.org/cidbfront/pages/listOfValidCertificates.xhtml"

OUTPUT_FILE = "cidb_contractor_627_pages.csv"

# Your sir asked for 627 pages
MAX_PAGES = 627

# Use this for Contractor only
TARGET_TAB = "Contractor"

WAIT_TIME = 30
SLEEP_AFTER_CLICK = 1.2


logging.basicConfig(
    filename="cidb_scraper.log",
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)


def create_driver(headless=False):
    options = webdriver.ChromeOptions()

    if headless:
        options.add_argument("--headless=new")

    options.add_argument("--start-maximized")
    options.add_argument("--disable-notifications")
    options.add_argument("--disable-popup-blocking")
    options.add_argument("--disable-blink-features=AutomationControlled")

    driver = webdriver.Chrome(
        driver = webdriver.Chrome(options=options)
        options=options
    )

    return driver


def wait_page_ready(driver):
    WebDriverWait(driver, WAIT_TIME).until(
        lambda d: d.execute_script("return document.readyState") == "complete"
    )


def safe_click(driver, element):
    try:
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
        time.sleep(0.3)
        element.click()
    except (ElementClickInterceptedException, StaleElementReferenceException):
        driver.execute_script("arguments[0].click();", element)


def click_tab(driver, tab_name):
    """
    Clicks Contractor / Consultant / Supplier / Tradesman / CAD Operator tab.
    """
    wait = WebDriverWait(driver, WAIT_TIME)

    xpath = f"//*[normalize-space(text())='{tab_name}']"
    tab = wait.until(EC.element_to_be_clickable((By.XPATH, xpath)))
    safe_click(driver, tab)

    time.sleep(SLEEP_AFTER_CLICK)
    wait_page_ready(driver)

    logging.info(f"Clicked tab: {tab_name}")


def get_visible_tables(driver):
    """
    Finds visible data tables.
    PrimeFaces usually uses .ui-datatable.
    """
    tables = driver.find_elements(By.CSS_SELECTOR, "div.ui-datatable table")

    visible_tables = []
    for table in tables:
        try:
            if table.is_displayed():
                visible_tables.append(table)
        except StaleElementReferenceException:
            continue

    return visible_tables


def get_active_table(driver):
    """
    Returns the currently visible table.
    """
    wait = WebDriverWait(driver, WAIT_TIME)

    wait.until(
        EC.presence_of_element_located((By.CSS_SELECTOR, "div.ui-datatable table"))
    )

    tables = get_visible_tables(driver)

    if not tables:
        raise Exception("No visible table found.")

    # usually first visible table is the active tab table
    return tables[0]


def extract_headers(table):
    headers = []

    ths = table.find_elements(By.CSS_SELECTOR, "thead th")

    for th in ths:
        text = th.text.strip()

        # Remove filter text if present
        text = text.replace("\n", " ").strip()

        if text:
            headers.append(text)

    return headers


def extract_rows_from_current_page(driver, category, page_number):
    """
    Extract all rows from current visible table page.
    """
    table = get_active_table(driver)

    headers = extract_headers(table)

    rows_data = []

    rows = table.find_elements(By.CSS_SELECTOR, "tbody tr")

    for row in rows:
        try:
            cells = row.find_elements(By.CSS_SELECTOR, "td")
            values = [cell.text.strip() for cell in cells]

            if not values or all(v == "" for v in values):
                continue

            record = {
                "category": category,
                "page_number": page_number
            }

            for i, value in enumerate(values):
                if i < len(headers):
                    col_name = headers[i]
                else:
                    col_name = f"column_{i + 1}"

                record[col_name] = value

            rows_data.append(record)

        except StaleElementReferenceException:
            continue

    return rows_data


def find_next_button(driver):
    """
    Finds PrimeFaces next pagination button.
    """
    selectors = [
        ".ui-paginator-next",
        "a[aria-label='Next Page']",
        "span.ui-paginator-next",
        "a.ui-paginator-next"
    ]

    for selector in selectors:
        buttons = driver.find_elements(By.CSS_SELECTOR, selector)
        for btn in buttons:
            try:
                if btn.is_displayed():
                    return btn
            except StaleElementReferenceException:
                continue

    return None


def is_button_disabled(button):
    class_attr = button.get_attribute("class") or ""
    aria_disabled = button.get_attribute("aria-disabled") or ""

    if "ui-state-disabled" in class_attr:
        return True

    if aria_disabled.lower() == "true":
        return True

    return False


def save_progress(records, output_file):
    """
    Saves data safely after every page.
    """
    if not records:
        return

    df = pd.DataFrame(records)

    file_exists = Path(output_file).exists()

    df.to_csv(
        output_file,
        mode="a",
        index=False,
        header=not file_exists,
        encoding="utf-8-sig"
    )


def scrape_contractor_627_pages():
    driver = create_driver(headless=False)

    all_count = 0

    try:
        driver.get(URL)
        wait_page_ready(driver)

        wait = WebDriverWait(driver, WAIT_TIME)

        # Wait until the page/table appears
        wait.until(
            EC.presence_of_element_located((By.XPATH, "//*[contains(text(), 'List of Registered Stakeholders')]"))
        )

        click_tab(driver, TARGET_TAB)

        for page_number in range(1, MAX_PAGES + 1):
            try:
                logging.info(f"Scraping {TARGET_TAB} page {page_number}")

                records = extract_rows_from_current_page(
                    driver=driver,
                    category=TARGET_TAB,
                    page_number=page_number
                )

                save_progress(records, OUTPUT_FILE)

                all_count += len(records)

                print(f"Saved page {page_number}/{MAX_PAGES} | Rows: {len(records)} | Total: {all_count}")

                if page_number == MAX_PAGES:
                    break

                next_button = find_next_button(driver)

                if not next_button:
                    print("Next button not found. Stopping.")
                    logging.warning("Next button not found.")
                    break

                if is_button_disabled(next_button):
                    print("Next button is disabled. Last page reached.")
                    logging.info("Next button disabled. Last page reached.")
                    break

                # Store old table text to wait for page change
                old_table_text = get_active_table(driver).text

                safe_click(driver, next_button)

                # Wait until table changes
                WebDriverWait(driver, WAIT_TIME).until(
                    lambda d: get_active_table(d).text != old_table_text
                )

                time.sleep(SLEEP_AFTER_CLICK)

            except TimeoutException:
                logging.error(f"Timeout on page {page_number}. Retrying once.")

                time.sleep(3)

                try:
                    records = extract_rows_from_current_page(
                        driver=driver,
                        category=TARGET_TAB,
                        page_number=page_number
                    )

                    save_progress(records, OUTPUT_FILE)

                    all_count += len(records)

                    print(f"Retry saved page {page_number} | Rows: {len(records)} | Total: {all_count}")

                except Exception as e:
                    logging.exception(f"Failed after retry on page {page_number}: {e}")
                    print(f"Failed page {page_number}. Check log file.")
                    break

            except Exception as e:
                logging.exception(f"Error on page {page_number}: {e}")
                print(f"Error on page {page_number}: {e}")
                break

    finally:
        driver.quit()

    print(f"\nDone. Total rows saved: {all_count}")
    print(f"CSV file saved as: {OUTPUT_FILE}")


if __name__ == "__main__":
    scrape_contractor_627_pages()