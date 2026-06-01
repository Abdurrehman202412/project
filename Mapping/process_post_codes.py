import re
from pathlib import Path

import pandas as pd
import pdfplumber


# ==========================
# INPUT / OUTPUT FILES
# ==========================

PDF_FILE = Path("national post code directory.pdf")
DERIVATION_CSV = Path("Pakistan_Post Code Derivation.csv")

OUTPUT_FOLDER = Path("output")
OUTPUT_FOLDER.mkdir(exist_ok=True)

EXTRACTED_CSV = OUTPUT_FOLDER / "extracted_post_codes_from_pdf.csv"
FILTERED_GPO_CSV = OUTPUT_FOLDER / "filtered_gpo_post_codes.csv"
FINAL_OUTPUT_CSV = OUTPUT_FOLDER / "new_Pakistan_Post Code Derivation.csv"
UNMATCHED_CSV = OUTPUT_FOLDER / "unmatched_missing_post_codes.csv"


# ==========================
# CLEANING FUNCTIONS
# ==========================

def clean_text(value):
    """Clean normal text values."""
    if pd.isna(value):
        return ""

    value = str(value)
    value = value.replace("\xa0", " ")
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def clean_post_code(value):
    """Keep postal code as clean string."""
    value = clean_text(value)

    if value.endswith(".0"):
        value = value[:-2]

    value = re.sub(r"[^0-9]", "", value)
    return value


def normalize_key(value):
    """
    Normalize city/district/state/GPO names for matching.
    Example:
    'Abbottabad GPO' -> 'ABBOTTABAD'
    '  Abbottabad  ' -> 'ABBOTTABAD'
    """
    value = clean_text(value).upper()

    # Remove GPO only from the end
    value = re.sub(r"\s+GPO$", "", value)

    # Remove punctuation noise
    value = value.replace(".", " ")
    value = value.replace(",", " ")
    value = value.replace("-", " ")

    value = re.sub(r"\s+", " ", value)
    return value.strip()


def is_missing(value):
    """Check blank/NaN values."""
    if pd.isna(value):
        return True

    value = str(value).strip()

    if value == "":
        return True

    if value.lower() in ["nan", "none", "null", "na", "n/a"]:
        return True

    return False


# ==========================
# STEP 1: EXTRACT PDF DATA
# ==========================

def extract_pdf_post_codes(pdf_path):
    """
    Extract postal code table data from PDF.
    The PDF table has these columns:
    NAME OF DELIVERY POST OFFICE
    POST CODE
    ACCOUNT OFFICE
    PROVINCE
    POST CODE OF ATTACHED BRANCH OFFICES
    """

    fixed_columns = [
        "NAME OF DELIVERY POST OFFICE",
        "POST CODE",
        "ACCOUNT OFFICE",
        "PROVINCE",
        "POST CODE OF ATTACHED BRANCH OFFICES"
    ]

    all_records = []

    print("Reading PDF:", pdf_path)

    with pdfplumber.open(pdf_path) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):
            print(f"Extracting page {page_number} of {len(pdf.pages)}")

            tables = page.extract_tables()

            for table in tables:
                if not table:
                    continue

                for row in table:
                    if not row:
                        continue

                    # Normalize row length to 5 columns
                    row = row[:5]
                    row = row + [""] * (5 - len(row))

                    row = [clean_text(cell) for cell in row]

                    # Skip header row
                    if row[0].upper() == "NAME OF DELIVERY POST OFFICE":
                        continue

                    # Skip empty rows
                    if all(cell == "" for cell in row):
                        continue

                    record = dict(zip(fixed_columns, row))
                    record["page_number"] = page_number

                    all_records.append(record)

    df = pd.DataFrame(all_records)

    # Clean important columns
    df["NAME OF DELIVERY POST OFFICE"] = df["NAME OF DELIVERY POST OFFICE"].apply(clean_text)
    df["POST CODE"] = df["POST CODE"].apply(clean_post_code)
    df["ACCOUNT OFFICE"] = df["ACCOUNT OFFICE"].apply(clean_text)
    df["PROVINCE"] = df["PROVINCE"].apply(clean_text)
    df["POST CODE OF ATTACHED BRANCH OFFICES"] = df[
        "POST CODE OF ATTACHED BRANCH OFFICES"
    ].apply(clean_post_code)

    # Remove rows where postal code is missing
    df = df[df["POST CODE"] != ""]

    df.to_csv(EXTRACTED_CSV, index=False, encoding="utf-8-sig")

    print("Extracted PDF data saved:", EXTRACTED_CSV)
    print("Total extracted records:", len(df))

    return df


# ==========================
# STEP 2: FILTER GPO RECORDS
# ==========================

def filter_gpo_records(post_code_df):
    """
    Keep only rows where NAME OF DELIVERY POST OFFICE ends with GPO.
    Then remove GPO suffix.
    """

    df = post_code_df.copy()

    df["delivery_office_clean"] = df["NAME OF DELIVERY POST OFFICE"].apply(clean_text)

    gpo_df = df[
        df["delivery_office_clean"].str.upper().str.endswith("GPO", na=False)
    ].copy()

    gpo_df["GPO_NAME_WITHOUT_SUFFIX"] = gpo_df["delivery_office_clean"].apply(
        lambda x: re.sub(r"\s+GPO$", "", x, flags=re.IGNORECASE).strip()
    )

    gpo_df["match_key"] = gpo_df["GPO_NAME_WITHOUT_SUFFIX"].apply(normalize_key)

    gpo_df.to_csv(FILTERED_GPO_CSV, index=False, encoding="utf-8-sig")

    print("Filtered GPO data saved:", FILTERED_GPO_CSV)
    print("Total GPO records:", len(gpo_df))

    return gpo_df


# ==========================
# STEP 3: LOAD DERIVATION CSV
# ==========================

def find_column(df, required_name):
    """
    Find column case-insensitively.
    Example: Post_Code_dg, post_code_dg, POST_CODE_DG
    """

    required_clean = required_name.strip().lower()

    for col in df.columns:
        if col.strip().lower() == required_clean:
            return col

    raise Exception(f"Required column not found: {required_name}")


def load_derivation_csv(csv_path):
    df = pd.read_csv(csv_path, dtype=str).fillna("")

    post_code_col = find_column(df, "Post_Code_dg")
    city_col = find_column(df, "city")
    district_col = find_column(df, "district")
    state_col = find_column(df, "state")

    return df, post_code_col, city_col, district_col, state_col


# ==========================
# STEP 4: FILL MISSING POST CODES
# ==========================

def fill_missing_post_codes(derivation_df, gpo_df, post_code_col, city_col, district_col, state_col):
    """
    Logic:
    1. If Post_Code_dg is already filled, keep it.
    2. If Post_Code_dg is missing and city exists, match using city.
    3. If city is missing, match using district.
    4. If both city and district are missing, match using state.
    """

    df = derivation_df.copy()

    # Mapping:
    # GPO_NAME_WITHOUT_SUFFIX -> POST CODE
    gpo_mapping = dict(zip(gpo_df["match_key"], gpo_df["POST CODE"]))

    filled_count = 0
    unmatched_rows = []

    filled_values = []
    match_used_values = []
    match_key_values = []

    for index, row in df.iterrows():
        current_post_code = row.get(post_code_col, "")

        city_value = row.get(city_col, "")
        district_value = row.get(district_col, "")
        state_value = row.get(state_col, "")

        match_used = ""
        match_key = ""

        # Keep existing post code
        if not is_missing(current_post_code):
            filled_values.append(clean_post_code(current_post_code))
            match_used_values.append("existing")
            match_key_values.append("")
            continue

        # Priority 1: city
        if not is_missing(city_value):
            match_used = "city"
            match_key = normalize_key(city_value)

        # Priority 2: district
        elif not is_missing(district_value):
            match_used = "district"
            match_key = normalize_key(district_value)

        # Priority 3: state
        elif not is_missing(state_value):
            match_used = "state"
            match_key = normalize_key(state_value)

        # No usable value
        else:
            filled_values.append("")
            match_used_values.append("no city/district/state")
            match_key_values.append("")
            unmatched_rows.append(row.to_dict())
            continue

        new_post_code = gpo_mapping.get(match_key, "")

        if new_post_code:
            filled_count += 1
            filled_values.append(new_post_code)
            match_used_values.append(match_used)
            match_key_values.append(match_key)
        else:
            filled_values.append("")
            match_used_values.append(f"unmatched by {match_used}")
            match_key_values.append(match_key)
            unmatched_rows.append(row.to_dict())

    df[post_code_col] = filled_values
    df["post_code_match_used"] = match_used_values
    df["post_code_match_key"] = match_key_values

    unmatched_df = pd.DataFrame(unmatched_rows)

    if not unmatched_df.empty:
        unmatched_df.to_csv(UNMATCHED_CSV, index=False, encoding="utf-8-sig")
        print("Unmatched missing records saved:", UNMATCHED_CSV)

    print("Missing Post_Code_dg filled:", filled_count)

    return df


# ==========================
# MAIN PROCESS
# ==========================

def main():
    if not PDF_FILE.exists():
        raise FileNotFoundError(f"PDF file not found: {PDF_FILE}")

    if not DERIVATION_CSV.exists():
        raise FileNotFoundError(f"CSV file not found: {DERIVATION_CSV}")

    # Step 1
    post_code_df = extract_pdf_post_codes(PDF_FILE)

    # Step 2
    gpo_df = filter_gpo_records(post_code_df)

    # Step 3
    derivation_df, post_code_col, city_col, district_col, state_col = load_derivation_csv(
        DERIVATION_CSV
    )

    # Step 4
    final_df = fill_missing_post_codes(
        derivation_df=derivation_df,
        gpo_df=gpo_df,
        post_code_col=post_code_col,
        city_col=city_col,
        district_col=district_col,
        state_col=state_col
    )

    # Step 5
    final_df.to_csv(FINAL_OUTPUT_CSV, index=False, encoding="utf-8-sig")

    print("\nPROCESS COMPLETED")
    print("Final file saved:", FINAL_OUTPUT_CSV)


if __name__ == "__main__":
    main()