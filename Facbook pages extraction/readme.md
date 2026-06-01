# Facebook Page Insights Extraction Protocol


## 1. Data Extraction
* Utilize the `yt-dlp` python library.
* Extract raw metadata and video performance metrics directly from the designated Facebook pages mentioned in (`facebook pages.xlsx`) file.
* Determine and compute the following key performance indicators (KPIs):
  * **Page Followers:** Retrieve total follower count for each Facebook page.
  * **Video Posts Count:** Count total number of video content published on each page.
  * **Total Page Views:** Calculate the cumulative view count for the entire page by aggregating (summing) the individual view counts of all extracted videos:
  
## 2. Data Compilation and Output
* **Consolidation:** Aggregate all calculated metrics (`Page Followers`, `Video Posts Count`, and `Total Page Views`) into a structured tabular format.
* **Export:** Save the processed dataset into a newly generated output file (e.g., CSV or Excel format) for reporting and downstream analysis.