# Format a README draft

## How the draft uses your wording
Start with platform alternatives such as
`On Windows, open the app. On Linux, run ./start.` Put shared actions in the next step.
Keep setup details with each platform.

The README can shorten an opening input prompt repeated in the steps. The About field stays intact.
Review the overview for repeated ideas. RepoBrief removes matching sentences conservatively and preserves distinct details.
Help about requirements or failures gets a matching heading. Set `"headings": {"help": "Support"}` to choose your own.

## Steps and commands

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

Use one command per line. RepoBrief displays commands after the steps and never runs them. Omit secrets and private paths.
For graphical tools, describe clicks in `steps`. Write Run followed by a backtick-quoted command with arguments. RepoBrief formats that step as a code block.
Keep existing section links with `headings`. Valid keys are `overview`, `start`, `result`, `limits` and `help`.
RepoBrief keeps README headings and their subsections when other Markdown or HTML files link to them using relative links. Review retained text before publishing. Staging still blocks broken incoming links and invalid relative moves.
Check HTML, reference links, complex headings, bookmarks and files over 1 MB yourself.

## Launcher layout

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

List verified launchers only. Use `{}` if there is no launcher or sample. Keep `value`. You may omit `audience` and `problem` together.
Use `help` for documentation. Keep essential commands in the steps. Optional commands appear collapsed. Introduce them with `launcher.note`.
Omit `launcher` to keep the previous layout. Use `--quick` only with short facts.
