
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
import os
import shutil
import time 
time = 2
url = "https://cidbregistration.govmu.org/cidbfront/pages/listOfValidCertificates.xhtml"

options = Options()
options.add_argument("--start-maximized")

def get_service():
    """Try to get a ChromeDriver Service.

    1. Prefer webdriver-manager (may fail on some Windows setups).
    2. On PermissionError, fall back to CHROMEDRIVER_PATH env var or to a chromedriver on PATH.
    """
    try:
        return Service(ChromeDriverManager().install())
    except PermissionError as e:
        print("webdriver-manager failed with PermissionError:", e)
        # Check CHROMEDRIVER_PATH env var
        env_path = os.getenv("CHROMEDRIVER_PATH")
        if env_path and os.path.exists(env_path):
            print("Using chromedriver from CHROMEDRIVER_PATH:", env_path)
            return Service(env_path)
        # Check PATH for chromedriver
        found = shutil.which("chromedriver")
        if found:
            print("Using chromedriver from PATH:", found)
            return Service(found)
        # Check for chromedriver.exe in the same directory as this script
        script_dir = os.path.dirname(os.path.abspath(__file__))
        local_driver = os.path.join(script_dir, "chromedriver.exe")
        if os.path.exists(local_driver):
            print("Using local chromedriver:", local_driver)
            return Service(local_driver)
        raise RuntimeError(
            "chromedriver not found. Download chromedriver and either add it to PATH or set CHROMEDRIVER_PATH environment variable."
        )

service = get_service()

# Pass the service and options to the driver
driver = webdriver.Chrome(service=service, options=options)

try:
    driver.get(url)
    print(driver.title)
finally:
    driver.quit()
