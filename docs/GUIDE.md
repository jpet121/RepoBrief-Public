# Generate and check a preview

Generate a GitHub README, About description and topics from verified facts. Check the suggested keywords against the code and documentation. Keep preview files private until reviewed.

[Try the launcher](RUNNERS.md#try-it-first) for a full draft without JSON. Use the commands below for a reproducible preview.
## Prepare the facts
Run commands from RepoBrief with Python 3.10 or later. In PowerShell replace `python3` with `python`.
Keep `project.json`, RepoBrief and your project side by side. Replace `My Project` with the folder name. Quote paths containing spaces.
Keep proposals and previews outside the project. Each pair of commands creates a preview and checks it with identical inputs.

- [Five facts](#quick-preview) for a short README.
- [Full draft](#discover-keywords) with local suggestions.
- [Your own terms](#keep-your-own-keywords) for exact wording or a single file.
- [Assistant proposal](#use-the-assistant-with-offline-fallback) backed by two sources.

See [formatting](FORMATTING.md#how-the-draft-uses-your-wording) for platform instructions, repeated prompts and help headings.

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
Expect `Verified` and four files. A nonempty README adds `retention.txt`. Check the title in `README.md`. It defaults to the folder name, which might be private. Set `name` to override it. You can add `help` for support and notices. [Review the suggestion](#check-a-suggested-task) before using it.
## Discover keywords
For a full draft, copy [the complete example](../examples/document-demo/brief.json) to `../project.json`. Replace all sample text and links. Remove `keyword` and `topics`. Write one sentence in `about` containing `{keyword}` once.
```sh
python3 -B brief.py ../project.json --repo "../My Project" --out ../preview
python3 -B brief.py ../project.json --repo "../My Project" --check ../preview
```

## Keep your own keywords
Use existing facts or copy the [complete template](../examples/document-demo/brief.json) to `../project.json`. Replace all sample facts and links.

Set `keyword` to the phrase you want. Replace `{keyword}` in `about` with that exact phrase. Add `topics`, for example `["document-conversion", "pdf"]`. Use terms supported by the project.

For a single source file, fill in the [complete facts](../examples/document-demo/brief.json) yourself. The command reads JSON. Keep the source file separate. RepoBrief creates only `README.md` and `about.json`.
```sh
python3 -B brief.py ../project.json --out ../manual
python3 -B brief.py ../project.json --check ../manual
```

For folders, `--manual` keeps your terms and adds `layout.json`. With five facts add `--quick` to both commands.
```sh
python3 -B brief.py ../project.json --repo "../My Project" --manual --out ../reviewed
python3 -B brief.py ../project.json --repo "../My Project" --manual --check ../reviewed
```

## Use the assistant with offline fallback
Use [full discovery facts](#discover-keywords). Give a trusted assistant the [bundled skill](../skills/repobrief-keywords/SKILL.md) and this request. Adjust paths first.

> Identify the main task in My Project. Save a private proposal at ../proposal.json only if two separate files support it. Show the supporting lines and any uncertainty. Keep ../project.json unchanged. Do not publish anything.

Choose a fresh proposal path. Source quotes may contain sensitive information.
```sh
python3 -B brief.py ../project.json --repo "../My Project" --skill ../proposal.json --out ../ai-preview
python3 -B brief.py ../project.json --repo "../My Project" --skill ../proposal.json --check ../ai-preview
```

For five facts, add `--quick` to each command. A valid proposal supplies the keyword, About and topics.
If the proposal fails, RepoBrief warns you and tries local discovery with your original facts.
Check `keywords.json` for `method` set to `skill` or `engine` set to `offline`. Review changed evidence and regenerate the preview.
## Recover from an error
Exit code 2 means the command failed. Preserve your files while investigating.

| Symptom | What to do |
| --- | --- |
| Missing file | Run from the folder containing `brief.py`. Check the filename and quotes. |
| Invalid JSON | Check the reported line and preceding comma. Save as UTF-8 with unique keys. |
| Missing or extra fields | Use matching options. Five facts require `--quick --repo "../My Project"`. |
| Unclear task | [Supply your own terms](#keep-your-own-keywords). Keep your original facts. |
| Destination exists | Choose an unused name under an existing folder. Update both commands. |
| Verification fails | Compare a fresh preview with the same inputs. Check files and permissions if `layout.json` changed. |
| Paths collide | Check case and punctuation against the [move rules](LAYOUT.md), even on Linux. |
## Check a suggested task
Check `source`, `signals`, topic references and each `review` flag in `keywords.json`. Verify the main workflow independently.
Offline discovery reads planned files up to 1 MB. It never runs project code. It checks the first 160 lines of root README.md and AGENTS.md for supporting evidence. It filters marked legacy sections, roadmap items, examples and negated claims. Review documentation citations against current behavior because unmarked stale text can still match.
English descriptions and implementation clues can describe incidental dependencies. Verification proves reproducibility. It cannot establish search demand.
## Review the language
Use one line per value. Preserve names, commands, attribution and legal text. Replace em dashes in draft prose.
Keep `about` within 160 plain-text characters. Name the action, input and result. Use `value` for a distinct benefit.
Pair `audience` with `problem`. Use `needs` for platforms, versions and input. Give one action per step.
Describe an observable check in `result`. Preserve warnings, recovery steps and notices in `limits` and `help`.
Check [GitHub’s README guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes) and [topic guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/classifying-your-repository-with-topics).
## Keep the first task in the README
Use [steps and commands](FORMATTING.md#steps-and-commands) to show tested examples and preserve existing heading links.
## Match the guided layout
Add the [launcher layout](FORMATTING.md#launcher-layout) to full facts for a sample, platform instructions and optional commands.
## Prepare the public folder
Staging is optional. It installs the verified README in a **new copy** and can move files. Review [the layout](LAYOUT.md) and compare the original README first.

1. For Git, use the repository root. RepoBrief reads tracked files with their current working contents. Check untracked files separately. Plain folders can include private material.
2. Inspect the file list, exclusions, moves, hashes and permissions in `layout.json`. Exclusions can miss secrets. Repeat your preview options. Include any `--moves`, `--skill`, `--quick` or `--manual` flags.
3. Add `--stage` to your verification command. This example follows the full discovery route.
```sh
python3 -B brief.py ../project.json --repo "../My Project" --check ../preview --stage ../ready
```

[Review the staged copy](REVIEW.md) and restore required notices before sharing it. RepoBrief never pushes to GitHub.
## Compare and keep existing documentation
With `--repo` and a nonempty root README.md, RepoBrief compares the draft before saving. Run without `--out` or `--check` to review without saving. The preview includes private `retention.txt`. Keep it out of the public repository. It can contain sensitive text from the original.

Read the omitted lines first. Retained means matching text after removing list markers and splitting prose into sentences. Rewritten pairs share at least three distinct words and score at least 60%. Divide twice the shared count by the sum of both distinct word counts. Added and omitted mean unmatched. These are wording hints. Verify meaning, changed numbers, commands and links yourself.

Append `--keep check-the-scores --keep "9-10=Installation help"`. This keeps a listed section and an inclusive line range in separate collapsible panels. Use the actual keys and line numbers from your report. Repeat the same options with `--check`. The summary replaces the heading. Nested headings stay in the panel. Choose complete Markdown blocks without overlapping ranges or existing details tags. Review the result after any source edits. Only the draft goes into the staged README.

### Avoid repeated guidance and personal identifiers
Both interfaces compare kept instructions against the draft and earlier selections. Matching sentences are left in their first location. Empty panels disappear. RepoBrief preserves the section anchor for links. Code fences, changed values and different commands are preserved. Review paraphrases, conditional steps and formatting yourself. Select entire code blocks.

Use the repeatable CLI option `--private-term TEXT` with `--repo` for a literal, case-insensitive check. Repeat it on verification. The option masks matches in the comparison and stops generation if another preview file contains the term. It does not scan source copies, detect other identifiers or make the whole report public. Avoid entering secrets as command arguments. Review the original project separately before sharing.
