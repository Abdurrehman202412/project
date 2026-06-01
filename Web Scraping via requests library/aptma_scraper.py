import requests
from bs4 import BeautifulSoup
import pandas as pd

url = "https://aptma.org.pk/directory-2/"

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
}

session = requests.Session()
session.get("https://aptma.org.pk/", headers=headers)  # get cookies first
response = session.get(url, headers=headers)

print("Status:", response.status_code)

soup = BeautifulSoup(response.text, "html")

records = []

for card in soup.find_all("div", class_="wpbdp-listing"):
    company_name = card.find("h3") or card.find("h2")
    member_name  = card.find(class_=lambda c: c and "member" in c.lower())
    phone        = card.find(class_=lambda c: c and "phone" in c.lower())
    website      = card.find("a", href=lambda h: h and h.startswith("http") and "aptma" not in h)

    records.append({
        "company_name": company_name.get_text(strip=True) if company_name else "",
        "member_name":  member_name.get_text(strip=True)  if member_name  else "",
        "Phone":        phone.get_text(strip=True)        if phone        else "",
        "websites":     website["href"]                   if website      else "",
    })

if not records:
    print("\nNo records found. Printing page snippet to debug:")
    print(response.text[:3000])
else:
    df = pd.DataFrame(records)
    df.to_csv("aptma_directory.csv", index=False)
    print(f"Done! {len(df)} records saved to aptma_directory.csv")
    print(df.head())