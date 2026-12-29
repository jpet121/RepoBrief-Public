# AI-Readable Copies

Use local document conversion to turn PDFs and Office files into Markdown you can check against the originals before sharing with an AI assistant.

## What it does

AI-Readable Copies exports text, images and conversion notes. A summary links each source file to its output.

<details>
<summary>Who it helps</summary>

People who want to give an AI assistant the contents of a report, spreadsheet or presentation.

A copy can miss a chart label or change the meaning of a table. You need a way to check it.

</details>

## Quick start

Download [AI-Readable Copies](https://github.com/jpet121/AI-Readable-Copies). Extract it to a short, local path outside synced folders. Keep `.tasker` and follow the [setup guide](https://github.com/jpet121/AI-Readable-Copies/blob/main/.tasker/docs/SETUP.md) for Python 3.12, LibreOffice and the local models.

1. On Windows, open `Convert.cmd`. On Debian Linux, run `./Convert.sh`. The first run creates `Input` and `Output`.
2. Put a copy of one PDF directly in `Input`. Close it and run the same launcher again.
3. Open `Output/Conversion Summary.md` and follow the **Read** link for your PDF.

## Example

Try a two-page report with a table. Compare a total in the Markdown copy with the same cell in the PDF. Check the conversion notes for missing content.

## Limitations

English OCR and automated checks can miss details in scans, charts and tables. Check sensitive information against the original. Spreadsheet formulas are not recalculated.

Keep the entire export folder. See the [batch guide](https://github.com/jpet121/AI-Readable-Copies/blob/main/START_HERE.md) for updates and recovery. [MIT license](https://github.com/jpet121/AI-Readable-Copies/blob/main/LICENSE)
