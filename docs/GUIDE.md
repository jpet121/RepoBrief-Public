# Generate and check a preview

Generate a GitHub README, About description and topics from verified facts. Check the suggested keywords against the code and documentation.

[Run the sample first](RUNNERS.md#try-it-first) if you have never used RepoBrief. Use Python 3.10 or later in the RepoBrief folder. In PowerShell use `python` wherever this guide uses `python3`.

Prefer prompts? [Use the Windows or Linux launcher](RUNNERS.md) to make a short draft without preparing a facts file. The rest of this guide covers the optional command line.

## Prepare the facts

Put `RepoBrief`, your project folder and a private file named `project.json` side by side. Replace `My Project` in the commands with your folder name. Keep the quotes around paths with spaces.

For copyable commands and links to existing sections, see [how to document a first task](#keep-the-first-task-in-the-readme).

Choose one route. The first command creates a new preview. The second checks it with the same inputs. Keep facts, proposals and previews outside the project.

- [Five facts](#quick-preview) for a short README.
- [Full draft](#discover-keywords) for an overview and next steps.
- [Your own terms](#keep-your-own-keywords) for exact wording or a single file.
- [Assistant proposal](#use-the-assistant-with-offline-fallback) for suggestions backed by two sources.

## Quick preview

Save this example as `../project.json`. Replace the example text with your own tested instructions. Keep `{keyword}` exactly once in `about` for automatic suggestions.

```json
{
  "about": "Use {keyword} to turn a PDF into Markdown.",
  "needs": "Complete the Windows setup and open Convert.cmd once to create Input and Output.",
  "steps": ["Copy a closed PDF with a labeled table and a total into Input.", "Run Convert.cmd again.", "Follow the Read link in Output/Conversion Summary.md."],
  "result": "Compare the total and its column heading with the original PDF.",
  "limits": "Check chart labels manually. OCR can miss small text."
}
```

```sh
python3 -B brief.py ../project.json --repo "../My Project" --quick --out ../short-preview
python3 -B brief.py ../project.json --repo "../My Project" --quick --check ../short-preview
```

Expect `Verified` and four files. Check the title in `README.md`. It defaults to the folder name, which might be private. Set `name` to override it. You can add `help` for support and notices. [Review the suggestion](#check-a-suggested-task) before using it.

## Discover keywords

For a full draft, copy [the complete example](../examples/ai-readable-copies/brief.json) to `../project.json`. Replace all sample text and links. Remove `keyword` and `topics`. Write one sentence in `about` containing `{keyword}` once.

```sh
python3 -B brief.py ../project.json --repo "../My Project" --out ../preview
python3 -B brief.py ../project.json --repo "../My Project" --check ../preview
```

## Keep your own keywords

Start with your existing facts or copy the [complete template](../examples/ai-readable-copies/brief.json) to `../project.json`. Replace all sample facts and links.

Set `keyword` to the phrase you want. Replace `{keyword}` in `about` with that exact phrase. Add `topics`, for example `["document-conversion", "pdf"]`. Use terms supported by the project.

For a single source file, fill in the [complete facts](../examples/ai-readable-copies/brief.json) yourself. The command takes JSON, never the source file. It creates only `README.md` and `about.json`.

```sh
python3 -B brief.py ../project.json --out ../manual
python3 -B brief.py ../project.json --check ../manual
```

For a project folder, include `--manual` to keep your terms and produce three files (`README.md`, `about.json` and `layout.json`). These commands use full facts. If you started with five facts, add `--quick` to both lines.

```sh
python3 -B brief.py ../project.json --repo "../My Project" --manual --out ../reviewed
python3 -B brief.py ../project.json --repo "../My Project" --manual --check ../reviewed
```

## Use the assistant with offline fallback

Prepare the [full discovery facts](#discover-keywords). Give your assistant the [bundled skill](../skills/repobrief-keywords/SKILL.md) and this request, adjusting the paths first.

> Identify the main task in My Project. Save a private proposal at ../proposal.json only if two separate files support it. Show the supporting lines and any uncertainty. Keep ../project.json unchanged. Do not publish anything.

Use a new proposal path each time. Only accept proposals from an assistant you trust. Source quotes may contain sensitive information.

```sh
python3 -B brief.py ../project.json --repo "../My Project" --skill ../proposal.json --out ../ai-preview
python3 -B brief.py ../project.json --repo "../My Project" --skill ../proposal.json --check ../ai-preview
```

Add `--quick` to both lines for five facts. A valid proposal supplies the keyword, About and topics. If it fails, RepoBrief prints a warning and tries local discovery using your original facts. Look in `keywords.json` for `method` set to `skill` or `engine` set to `offline`. If the method changes, review the new evidence and generate a fresh preview.

## Recover from an error

A failed command exits with code 2. Preserve your existing files while you investigate.

| Symptom | What to do |
| --- | --- |
| File missing | Run from the folder containing `brief.py`. Check the filename and quote paths with spaces. |
| Invalid JSON | Check the reported line and the preceding comma. Save as UTF-8. Use a single value per key. |
| Missing or extra fields | Check whether both commands use the same format. Five facts need `--quick --repo "../My Project"`. |
| No supported task or unclear terms | [Supply your own phrase and topics](#keep-your-own-keywords). Keep your original facts. |
| Destination exists | Choose an unused name in an existing parent folder. Update both commands. |
| Verification fails | Keep the old preview. Compare a fresh one made with the same facts, folder and options. Check the source and file permissions if `layout.json` changed. |
| Paths collide | Review the [move rules](LAYOUT.md). Check case and punctuation even on Linux. |

## Check a suggested task

Read `source`, each entry in `signals` and the topic references in `keywords.json`. Follow every `review` flag. Confirm the main workflow in context. A matching word, dependency or test can be incidental. A successful check proves reproducibility only.

Offline discovery reads planned files up to 1 MB, skips READMEs and never runs project code. It uses English phrases from descriptions, instructions and implementation clues. Evidence cannot establish search demand. When in doubt, [keep your own terms](#keep-your-own-keywords).

## Review the language

Write one sentence per field where practical. Use each step for one action and give the reader a way to spot a mistake.

| Field | What to write |
| --- | --- |
| `about` | Name the task and its result. Use plain text within 160 characters. The same line opens the README. |
| `value` | Show a concrete use that the opening sentence leaves out. |
| `audience` and `problem` | Read these together as one paragraph. Identify who encounters the problem and what can go wrong. |
| `needs` and `steps` | Name the tested platform, versions, input and exact commands. Put each step in its own array entry. |
| `result` | Name the output and a specific value, label or message to check. Explain what to do if it differs. |
| `limits` and `help` | Preserve known failures, untested conditions, recovery instructions and required notices. |

Keep each value on one line. Replace em dashes with a comma or period. Preserve exact names, commands, attribution and legal text when merging. Check [GitHub’s README guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes) and [topic guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/classifying-your-repository-with-topics).

## Keep the first task in the README

Start `about` with the action, its input and the result readers can use. For example, “Compare two CSV files and save changed rows to a report.” Use `value` for a second detail, such as how you match records. Explain the problem once. RepoBrief removes repeated overview lines and flags some generic or overlapping copy for review. It keeps the supplied About sentence.

For both short and full drafts, add any of the following fields to your facts. Replace these examples with instructions and capabilities you have checked. Keep the original `steps` for setup and tell readers when to run the commands.

```json
{
  "features": ["Match records by customer ID.", "Write a separate report without editing either CSV."],
  "headings": {"start": "Try the sample"},
  "commands": [
    {"label": "Windows PowerShell", "language": "powershell", "lines": ["python compare.py old.csv new.csv"]},
    {"label": "Linux", "language": "sh", "lines": ["python3 compare.py old.csv new.csv"]}
  ]
}
```

Use one command per line. A step consisting only of Run followed by a backtick-quoted command with arguments also becomes a code block. RepoBrief prints the blocks after the numbered steps. It never executes or invents commands. For a graphical tool, describe the clicks in `steps` and omit `commands`. Describe visible capabilities in `features`. Never include credentials or private paths.

Use `headings` to retain section names linked from other files. The keys are `overview`, `start`, `result`, `limits` and `help`. With `--repo`, review warnings for incoming links to the root README. Staging stops if an existing section target disappears or a moved document would point to the wrong folder. Restore the heading or fix the link and generate a fresh preview.

This check covers ordinary inline links in planned Markdown files up to 1 MB and common Markdown headings. Check custom HTML, reference links, complex heading markup and external bookmarks separately. After staging, run the documented commands in a safe copy and compare the result with the draft.

## Match the guided layout

Both [launchers](RUNNERS.md#review-the-full-draft) produce a full README by default. For the same layout with full command-line facts, add a `launcher` object. The following example assumes both files exist and the project includes a sample.

```json
{
  "launcher": {
    "files": ["Run.cmd", "Run.sh"],
    "sample": "Open the bundled example to see a completed report.",
    "task": "Create your report"
  }
}
```

List only launchers you have verified. Use an empty object for a project with neither launcher nor sample. Keep a concrete benefit in `value`. You can omit `audience` and `problem` together. Use `help` for documentation. Keep required commands in the steps. Optional `commands` blocks appear under a collapsed heading after the limitations. To introduce those commands, include `note` in `launcher`.

Without `launcher`, existing facts keep their previous layout. The short command-line format still uses `--quick`.

## Prepare the public folder

Staging is optional. It installs the verified README in a **new copy** and can move files. Review [the layout](LAYOUT.md) and compare the original README first.

1. For Git, use the repository root. RepoBrief reads tracked files with their current working contents. Check untracked files separately. Plain folders can include private material.
2. Inspect the file list, exclusions, moves, hashes and permissions in `layout.json`. Exclusions can miss secrets. Use the same options as your preview, including any `--moves`, `--skill`, `--quick` or `--manual` flags.
3. Add `--stage` to your verification command. This example follows the full discovery route.

```sh
python3 -B brief.py ../project.json --repo "../My Project" --check ../preview --stage ../ready
```

[Review the staged copy](REVIEW.md) and restore required notices before sharing it. RepoBrief never pushes to GitHub.
