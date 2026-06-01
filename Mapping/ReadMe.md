*Automated Data Processing Requirements*

1. Develop a Python script to extract postal codes from the PDF file and save the output to a CSV file.
2. Filter the extracted CSV to retain only records where the `NAME OF DELIVERY POST OFFICE` column ends with "GPO". For example: ABBOTTABAD GPO, ATTOCK GPO, BAGH GPO.
3. Remove the "GPO" suffix from each value in the filtered dataset. Then merge this dataset with `Pakistan_Post Code Derivation.csv`.
4. Save new file of `new_Pakistan_Post Code Derivation.csv` by filling missing values in the `Post_Code_dg` column. Use the following logic:

   - If the city value is missing, match using the district.
   - If both city and district are missing, use the state column.

*Note:*  
The entire process must be fully automated using Python. Ensure the code is logically structured, well-commented, and handles each step programmatically without manual intervention.