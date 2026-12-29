# Run RepoBrief on Microsoft Windows or Linux

Use Python 3.10 or later. No extra packages or model credentials are required.
Open a terminal in the RepoBrief folder. Use a new output folder for each preview.

## Microsoft Windows runner

In PowerShell, run the following commands. Check that `python --version` shows Python 3.10 or later.

```powershell
python -B brief.py examples/repobrief/brief.json --repo . --out ../repobrief-preview
python -B brief.py examples/repobrief/brief.json --repo . --check ../repobrief-preview
```

## Linux runner

```sh
python3 -B brief.py examples/repobrief/brief.json --repo . --out ../repobrief-preview
python3 -B brief.py examples/repobrief/brief.json --repo . --check ../repobrief-preview
```

## Check the result

These commands use RepoBrief itself as the example. Look for `Verified` and four filenames.
Open `../repobrief-preview/README.md`. The About text and topics are in `about.json`.
Keep `keywords.json` and `layout.json` private. They contain evidence and project paths.

## Use your own project

Ask your assistant to follow the [guide](GUIDE.md) and save your verified facts as `project.json` outside the project.
Replace the sample JSON path in both commands with that file. Replace the dot after `--repo` with your project folder.
Quote paths that contain spaces. Pick a new preview folder outside the project.

The `--repo` option takes a directory. If you only have a file, use the [manual preview](GUIDE.md#keep-your-own-keywords) with confirmed facts.
To organize a separate copy, follow [the staging steps](GUIDE.md#prepare-the-public-folder). No command here publishes anything.
