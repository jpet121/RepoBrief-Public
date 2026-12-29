# Run RepoBrief on Microsoft Windows or Linux

Use Python 3.10 or later. No extra packages or model credentials are required.
Open a terminal in the RepoBrief folder. Use a new output folder for each preview.

## Microsoft Windows runner

In PowerShell, run the following commands. Check that `python --version` shows Python 3.10 or later.

```powershell
python -B brief.py examples/ai-readable-copies/brief.json --out ../repobrief-preview
python -B brief.py examples/ai-readable-copies/brief.json --check ../repobrief-preview
```

## Linux runner

```sh
python3 -B brief.py examples/ai-readable-copies/brief.json --out ../repobrief-preview
python3 -B brief.py examples/ai-readable-copies/brief.json --check ../repobrief-preview
```

## Check the result

These commands use the [AI-Readable Copies brief](../examples/ai-readable-copies/brief.json). No second download is needed. Look for `Verified` and two filenames.
Open `../repobrief-preview/README.md`. The About text and topics are in `about.json`.
Compare the result with the [saved README](../examples/ai-readable-copies/README.md).

## Use your own project

Ask your assistant to follow the [guide](GUIDE.md) and save your verified facts as `project.json` outside the project.
Replace the sample JSON path in both commands with that file. Add `--repo "/path/to/project"` to both commands to discover terms and plan file moves.
Quote paths that contain spaces. Pick a new preview folder outside the project.

Keep `keywords.json` and `layout.json` private. The `--repo` option takes a directory. If you only have a file, use the [manual preview](GUIDE.md#keep-your-own-keywords) with confirmed facts.
To organize a separate copy, follow [the staging steps](GUIDE.md#prepare-the-public-folder). No command here publishes anything.
