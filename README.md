# RepoBrief

Create a GitHub README, About description and topics on Windows or Linux. RepoBrief checks code, README.md and AGENTS.md for relevant keywords.

## What it does

Choose a project folder and answer a few questions in plain language. Review suggested topics and edit the draft before saving. RepoBrief filters out sections marked as obsolete or planned. Check suggestions against current behavior, especially when documentation may be out of date.

Already have a README? RepoBrief saves each draft in a new folder beside your project, leaving the original intact.

## Quick start

Install Python 3.10 or later. On GitHub, choose **Code → Download ZIP**. Extract the entire ZIP and open the folder containing both launchers. No AI account, extra Python packages or configuration files are required.

- **Windows** · Double-click `Run.cmd`.
- **Linux** · Choose **Run in Terminal** for `Run.sh` or run `sh Run.sh` from the folder containing `Run.sh`.

## Try the sample

Press **Enter** at the project prompt. Open **RepoBrief sample** beside the app to see [the example](examples/document-demo/README.md). Launch again to work on your own project.

## Use your project

1. Paste your project folder path or type `/browse` to choose one.
2. Describe the project, review the suggested topics and explain the first task a new user can try.
3. Enter a number to revise an answer or choose **9** for optional details.
4. If a README exists, check the comparison for missing instructions. Type **K** to keep a section or line range in a collapsible block. Use **U** to undo the last selection.
5. Press **Enter** to save the draft.

## What you get

Open the new folder beside your project. Keep `retention.txt` private if present. It can contain sensitive text from the original.
Review `README.md` and copy the About description and topics from `GitHub.txt` into GitHub.

## Limitations

RepoBrief checks the saved files against your answers. Test the instructions before sharing them. RepoBrief never uploads or publishes your files.

<details>
<summary>Advanced command-line usage</summary>

Run both commands from the RepoBrief folder. Choose an unused preview path and use it on both lines. The command line writes `README.md` and `about.json`. See the [project guide](docs/GUIDE.md) for offline fallback and staging.

**Windows PowerShell**

```powershell
python -B brief.py examples/document-demo/brief.json --out ../repobrief-preview
python -B brief.py examples/document-demo/brief.json --check ../repobrief-preview
```

**Linux**

```sh
python3 -B brief.py examples/document-demo/brief.json --out ../repobrief-preview
python3 -B brief.py examples/document-demo/brief.json --check ../repobrief-preview
```

</details>

## Documentation

[Launcher help](docs/RUNNERS.md) · [Project guide](docs/GUIDE.md) · [Review before sharing](docs/REVIEW.md)
