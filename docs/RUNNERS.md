# Generate a draft on Windows or Linux

Extract the whole ZIP before starting. Keep the launchers, `guided.py`, `src` and `examples` together. Python 3.10 or later must be installed. The launcher finds it for you.

## Microsoft Windows runner

Double-click **Run.cmd**. If Python is missing, install Python 3.10 or later from [Python.org](https://www.python.org/downloads/windows/) with the PATH option enabled, then reopen the launcher.

## Linux runner

Choose **Run in Terminal** for **Run.sh** in your file manager. If it opens as text, open a terminal in the extracted RepoBrief folder and run `sh Run.sh`. This also works if extraction removed the executable flag. Install Python 3 through your software manager if prompted.

## Try it first

Press Enter at the project prompt. The launcher creates a **RepoBrief sample** folder beside the application. It generates [sample documentation](../examples/ai-readable-copies/README.md) without running the converter.

## Use your own project

1. Paste the project folder path. Spaces are fine. You can also type `/browse` to use a folder chooser when available. If the chooser is unavailable, paste the path.
2. Confirm the name. Describe what the project does in one short sentence. If the suggested phrase does not fit, choose a phrase from your sentence when asked.
3. Press Enter to accept suggested topics or replace them with a comma-separated list. With no suggestion, enter your own. For example, try `csv, data-tools`.
4. Give one concrete benefit beyond the opening sentence. Describe prerequisites. Enter one instruction per line, then press Enter on a blank line. Describe a successful result and any limitations.
5. Review the draft. Type a number to change an answer. Press Enter to save or type `/quit` to cancel without saving.

## Review the full draft

Both launchers use the same full layout. Check **What it does**, **Quick start**, **What you get** and **Limitations**. Projects with a top-level `Run.cmd` or `Run.sh` get the corresponding launch instructions before the numbered steps. Include only the steps that follow launch. For other projects, give all instructions in the steps.

Choose **8** to edit the benefit. Choose **9** for more options, then select one detail to add or revise.

| Choice | Detail |
| --- | --- |
| 1 | Explain how to try a sample. Skip this if none exists. |
| 2 | Edit or clear the documentation links suggested from the project. |
| 3 | Add optional commands, one per line. Leave an unused platform blank. GitHub hides these under **Advanced command-line usage**. |
| 4 | Remove launchers that are present but meant for a different task. |
| 5 | Rename the section for the steps that follow the sample or launcher. |
| 6 | Explain who uses the project and what problem it solves. |

After each change, review the new preview. The optional sections appear only when you supply relevant details. Use the numbered steps for commands that are essential to getting started.

## Check the result

Find **Your project - RepoBrief** beside your project. The launcher prints the full path and offers to open it. Later runs add a number to the folder name. If you cannot write there, choose another existing folder outside your project and RepoBrief.

- **README.md** contains the draft. Review the title, paths, warnings and instructions.
- **GitHub.txt** contains the About description and topics for copying into GitHub.

The launcher verifies every saved file. Keep the optional comparison report private. Test the instructions separately. Avoid entering secrets or private paths. Nothing is uploaded, staged or published.

Offline suggestions use the local project files. Git checkouts need Git on PATH for discovery. If discovery is unavailable, enter your own wording and topics. Use the [advanced guide](GUIDE.md) for full facts, assisted proposals, keyword evidence, layout planning and staging.

## Keep existing sections

With a nonempty README.md, check omitted text and possible rewrites before saving. Enter **K**, then a listed section key or a line range with a title such as `9-10=Setup help`. Repeat to keep more. **U** removes the last selection. Check the preview for repeated instructions and broken Markdown. Keep the saved comparison in `retention.txt` private. See the [comparison guide](GUIDE.md#compare-and-keep-existing-documentation).
