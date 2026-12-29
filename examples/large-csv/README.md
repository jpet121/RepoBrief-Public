# Export one month of orders from a large CSV

Filter large CSV files on Windows or Linux and export just the orders you need, even when the full file exceeds available memory.

**Who it helps**

Analysts who need a small part of a large export.

## Why it matters

Opening a full year of orders can freeze a spreadsheet.

File Whittle reads one row at a time. Filter by date and keep only the columns you want to share.

## Quick start

Download the [Windows or Linux build](https://github.com/jpet121/File-Whittle/releases). Extract the entire archive and keep the supporting files together.

1. Open File Whittle. Select a UTF-8 CSV with headers and dates in YYYY-MM-DD format.
2. Choose the date column. Enter `2026-03` in **Contains**. Leave **Rows per file** blank for one output file.
3. Choose **Save in**, then **Check & export**. Review the counts and open the new output folder.

**Expected result**

With orders dated 2026-02-28, 2026-03-01 and 2026-04-01, only the March 1 order should appear in the export.

## Limits

The filter matches text. Adjust the search for other date formats. Keep the original unchanged during both scans.

## Help

The Windows executable is unsigned. Import fields as text to prevent spreadsheet formulas. See the [project instructions](https://github.com/jpet121/File-Whittle).
