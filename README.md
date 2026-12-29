# RepoBrief

## What it does

Turn project facts into a GitHub README, an About description and suggested topics. RepoBrief cites the files behind its suggestions and previews how to organize a public copy.

## Quick start

With Python 3.10 or later, run this from the RepoBrief folder.

```sh
python3 -B brief.py examples/repobrief/brief.json --repo . --out ../repobrief-preview
```

Open `../repobrief-preview/README.md` to see the result. Use a new folder for each run.

## Example

See the [README for RowCheck](examples/rowcheck/README.md), a fictional CSV checker, and the [facts behind it](examples/rowcheck/brief.json).

## Limitations

Review suggested terms and file moves before sharing. Keep the preview private. RepoBrief never pushes to GitHub.

[Use your own project](docs/GUIDE.md) · [Check a preview](docs/REVIEW.md)
