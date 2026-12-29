# RepoBrief

Generate a GitHub README, About description and topics that help readers decide whether to try your project.

**Who it helps**

Maintainers who publish more than one project.

## Why it matters

When every project page starts differently, readers have to hunt for setup steps and limits.

RepoBrief puts the benefit and first task up front and shows which files support each suggested keyword.

## Quick start

Python 3.10 or later. Run the commands from the RepoBrief folder.

1. Run `python3 -B brief.py examples/repobrief/brief.json --repo . --out ../repobrief-preview` to generate this page and its keyword evidence.
2. Copy `examples/repobrief/brief.json` to `project.json`. Replace the sample facts with verified details.
3. Remove `keyword` and `topics`. Put `{keyword}` once in the About sentence.
4. Run `python3 -B brief.py project.json --repo /path/to/project --out preview`. Use your local project path.
5. Check the evidence in `preview/keywords.json`. Confirm the suggested terms describe the same task.
6. Review the file moves in `preview/layout.json`. Follow the [staging instructions](../../docs/GUIDE.md#prepare-the-public-folder) before publishing.

**Expected result**

Open `preview/README.md`. The first line below the title should match the description in `preview/about.json`.

## Limits

Review each keyword against the cited workflow or code. RepoBrief cannot measure search traffic or publish changes.

## Help

Use a new folder for each preview. See the [guide](../../docs/GUIDE.md), [example](../rowcheck/README.md) and [review checklist](../../docs/REVIEW.md).
