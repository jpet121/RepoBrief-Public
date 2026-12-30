# AI-Readable Copies

Run document conversion on your computer to turn PDFs and Office files into Markdown.

## What it does

Open a report in a text editor or share its Markdown copy with an AI assistant.

If you work with financial reports, compare the figures with the original first. A total can be correct and still sit under the wrong heading.

## Quick start

Extract [AI-Readable Copies](https://github.com/jpet121/AI-Readable-Copies) to a short local path outside synced folders. Keep the `.tasker` folder. Follow the [setup guide](https://github.com/jpet121/AI-Readable-Copies/blob/main/.tasker/docs/SETUP.md) for Python 3.12, LibreOffice and the local models.

1. Open `Convert.cmd` on Windows or run `./Convert.sh` on Debian Linux. The first run creates `Input` and `Output`.
2. For a first test, pick a PDF with a labeled table and a total. Close the PDF, place a copy directly in `Input` and run the same launcher again.
3. Open `Output/Conversion Summary.md`. Find your PDF and follow its **Read** link.

## Check the result

Compare the total and its column heading with the PDF. If either differs, use the original and check the notes in `Output/Conversion Summary.md`. A match verifies only that cell.

## Limitations

English OCR can miss text in scans. Check chart labels, table columns and sensitive details against the original. Spreadsheet formulas are not recalculated.

## Next steps

Keep the entire export folder. See the [batch guide](https://github.com/jpet121/AI-Readable-Copies/blob/main/START_HERE.md) for updates and recovery. [MIT license](https://github.com/jpet121/AI-Readable-Copies/blob/main/LICENSE)
