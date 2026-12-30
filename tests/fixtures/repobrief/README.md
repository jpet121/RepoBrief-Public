# RepoBrief

Turn project facts into a GitHub README, an About description and suggested topics with a guided Windows or Linux launcher.

## What it does

Choose a project folder and answer a few questions in plain language. RepoBrief suggests topics from local files and lets you edit the draft before saving.

Already have a README? RepoBrief saves each draft in a new folder beside your project, leaving the original intact.

## Quick start

Extract the whole RepoBrief folder. You need Python 3.10 or later installed. No AI account, extra Python packages or configuration files are required.

- **Windows** · Double-click `Run.cmd`.
- **Linux** · Choose **Run in Terminal** for `Run.sh` or run `sh Run.sh` from the project folder.

## Try the sample

Press **Enter** at the project prompt. Open **RepoBrief sample** beside the app to see [the example](../../../examples/ai-readable-copies/README.md). Launch again to work on your own project.

## Use your project

1. Paste your project folder path or type `/browse` to choose one.
2. Describe the project, review the suggested topics and explain the first task a new user can try.
3. Review the draft. Enter a number to edit an answer or choose **9** to add optional details. Press **Enter** to save.

## What you get

Open the new folder beside your project. Read `README.md` and copy the About description and topics from `GitHub.txt` into GitHub.

## Limitations

RepoBrief checks the saved files against your answers. Test the instructions before sharing them. Nothing is uploaded or published.

<details>
<summary>Advanced command-line usage</summary>

For a reproducible preview, run both lines for your platform from the RepoBrief folder. Use a new output folder each time. The command line writes `README.md` and `about.json`. The [project guide](../../../docs/GUIDE.md) covers AI proposals with offline fallback and staging a separate copy.

**Windows PowerShell**

```powershell
python -B brief.py examples/ai-readable-copies/brief.json --out ../repobrief-preview
python -B brief.py examples/ai-readable-copies/brief.json --check ../repobrief-preview
```

**Linux**

```sh
python3 -B brief.py examples/ai-readable-copies/brief.json --out ../repobrief-preview
python3 -B brief.py examples/ai-readable-copies/brief.json --check ../repobrief-preview
```

</details>

## Documentation

[Launcher help](../../../docs/RUNNERS.md) · [Project guide](../../../docs/GUIDE.md) · [Review before sharing](../../../docs/REVIEW.md)
