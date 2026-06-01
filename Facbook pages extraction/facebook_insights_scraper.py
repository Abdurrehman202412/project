import re
import time
from pathlib import Path

import pandas as pd
import yt_dlp


# ==========================
# FILE SETTINGS
# ==========================


BASE_DIR = Path(__file__).resolve().parent

INPUT_EXCEL = BASE_DIR / "facebook pages.xlsx"

OUTPUT_CSV = BASE_DIR / "facebook_page_insights_output.csv"
OUTPUT_EXCEL = BASE_DIR / "facebook_page_insights_output.xlsx"
RAW_VIDEO_CSV = BASE_DIR / "raw_facebook_video_details.csv"
COOKIES_FILE = BASE_DIR / "cookies.txt"

SLEEP_BETWEEN_PAGES = 3


# ==========================
# CLEANING FUNCTIONS
# ==========================

def clean_text(value):
    if pd.isna(value):
        return ""

    value = str(value)
    value = value.replace("\xa0", " ")
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def safe_int(value):
    if value is None:
        return 0

    try:
        return int(value)
    except Exception:
        pass

    try:
        return int(float(value))
    except Exception:
        return 0


def normalize_facebook_url(url):
    """
    Facebook page URL ko videos section URL me convert karta hai.
    Example:
    https://www.facebook.com/profile.php?id=1040451862493310
    """

    url = clean_text(url)

    if not url:
        return ""

    url = url.split("?")[0].rstrip("/")

    # Agar URL profile.php?id= format me hai, query remove nahi karni chahiye.
    # Isliye profile.php URLs ko original use karenge.
    if "profile.php" in clean_text(url).lower():
        return clean_text(url)

    if url.lower().endswith("/videos"):
        return url

    return url + "/videos"


# ==========================
# YT-DLP OPTIONS
# ==========================

def build_yt_dlp_options():
    options = {
        "quiet": True,
        "no_warnings": True,
        "ignoreerrors": True,
        "skip_download": True,
        "extract_flat": False,
        "socket_timeout": 30,
        "retries": 3,
        "extractor_retries": 3,
    }

    if COOKIES_FILE.exists():
        options["cookiefile"] = str(COOKIES_FILE)
        print("Using cookies.txt")

    return options


# ==========================
# METADATA HELPERS
# ==========================

def get_view_count(video_info):
    """
    yt-dlp different websites par different keys de sakta hai.
    Hum possible keys check kar rahe hain.
    """

    possible_keys = [
        "view_count",
        "views",
        "play_count",
        "video_view_count",
    ]

    for key in possible_keys:
        value = video_info.get(key)

        if value not in [None, "", "N/A"]:
            return safe_int(value)

    return 0


def get_follower_count(page_info):
    """
    Facebook follower count yt-dlp metadata me hamesha available nahi hota.
    Agar available hua to yahan se mil jayega.
    """

    possible_keys = [
        "channel_follower_count",
        "uploader_follower_count",
        "follower_count",
        "followers_count",
        "subscriber_count",
        "channel_subscriber_count",
    ]

    for key in possible_keys:
        value = page_info.get(key)

        if value not in [None, "", "N/A"]:
            return safe_int(value)

    return ""


# ==========================
# EXTRACT ONE PAGE
# ==========================

def extract_facebook_page(page_link, page_id="", page_name=""):
    result = {
        "page_link": page_link,
        "PAGE_ID": page_id,
        "Page_name": page_name,
        "page followers": "",
        "video posts_count": 0,
        "page_views": 0,
        "status": "failed",
        "error": "",
    }

    raw_video_rows = []

    try:
        target_url = normalize_facebook_url(page_link)

        if not target_url:
            result["error"] = "Empty page_link"
            return result, raw_video_rows

        ydl_options = build_yt_dlp_options()

        with yt_dlp.YoutubeDL(ydl_options) as ydl:
            info = ydl.extract_info(target_url, download=False)

            if not info:
                result["error"] = "yt-dlp returned no data"
                return result, raw_video_rows

            info = ydl.sanitize_info(info)

        followers = get_follower_count(info)
        result["page followers"] = followers

        entries = info.get("entries") or []

        video_count = 0
        total_views = 0

        for entry in entries:
            if not entry:
                continue

            video_id = clean_text(entry.get("id", ""))
            video_title = clean_text(entry.get("title", ""))
            video_url = clean_text(entry.get("webpage_url") or entry.get("url") or "")

            if not video_id and not video_title and not video_url:
                continue

            views = get_view_count(entry)

            video_count += 1
            total_views += views

            raw_video_rows.append({
                "page_link": page_link,
                "PAGE_ID": page_id,
                "Page_name": page_name,
                "video_id": video_id,
                "video_title": video_title,
                "video_url": video_url,
                "view_count": views,
                "upload_date": clean_text(entry.get("upload_date", "")),
                "duration": safe_int(entry.get("duration")),
                "like_count": safe_int(entry.get("like_count")),
                "comment_count": safe_int(entry.get("comment_count")),
            })

        result["video posts_count"] = video_count
        result["page_views"] = total_views

        if followers == "":
            result["status"] = "success_followers_not_available"
        else:
            result["status"] = "success"

        return result, raw_video_rows

    except Exception as e:
        result["error"] = str(e)
        return result, raw_video_rows


# ==========================
# MAIN
# ==========================

def main():
    if not INPUT_EXCEL.exists():
        raise FileNotFoundError(f"Input Excel file not found: {INPUT_EXCEL}")

    # Excel sirf read ho rahi hai. Isme kuch save nahi hoga.
    df = pd.read_excel(INPUT_EXCEL, sheet_name="Sheet2", dtype=str).fillna("")

    required_columns = ["page_link", "PAGE_ID", "Page_name"]

    for col in required_columns:
        if col not in df.columns:
            raise ValueError(f"Required column missing in Excel: {col}")

    final_rows = []
    all_raw_video_rows = []

    total_pages = len(df)

    for index, row in df.iterrows():
        page_link = clean_text(row["page_link"])
        page_id = clean_text(row["PAGE_ID"])
        page_name = clean_text(row["Page_name"])

        if not page_link:
            continue

        print(f"\nProcessing {index + 1}/{total_pages}: {page_name}")
        print(page_link)

        result, raw_videos = extract_facebook_page(
            page_link=page_link,
            page_id=page_id,
            page_name=page_name
        )

        final_rows.append(result)
        all_raw_video_rows.extend(raw_videos)

        # Progress save after every page
        pd.DataFrame(final_rows).to_csv(
            OUTPUT_CSV,
            index=False,
            encoding="utf-8-sig"
        )

        pd.DataFrame(final_rows).to_excel(
            OUTPUT_EXCEL,
            index=False
        )

        if all_raw_video_rows:
            pd.DataFrame(all_raw_video_rows).to_csv(
                RAW_VIDEO_CSV,
                index=False,
                encoding="utf-8-sig"
            )

        print("Status:", result["status"])
        print("Followers:", result["page followers"])
        print("Videos:", result["video posts_count"])
        print("Total Views:", result["page_views"])

        time.sleep(SLEEP_BETWEEN_PAGES)

    print("\nDONE")
    print("Original Excel file was not modified.")
    print("Output CSV saved:", OUTPUT_CSV)
    print("Output Excel saved:", OUTPUT_EXCEL)
    print("Raw video details saved:", RAW_VIDEO_CSV)


if __name__ == "__main__":
    main()