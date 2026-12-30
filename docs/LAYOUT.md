# Review automatic staging

RepoBrief writes to a new folder. It leaves the working project unchanged.

1. Generate a preview as described in the [guide](GUIDE.md).
2. Check the preview README against your facts, especially the first task and its expected result.
3. Review file moves and changed imports in the private layout report.
4. Run the verification command with the staging option.

The staged README comes from the preview. It replaces any root README.md in the copy.
Compare both versions before publishing. Restore required warnings, license terms, attribution and accessibility instructions.

## Where files go

| Destination | Contents |
| --- | --- |
| Root | README, launchers, licenses, build configuration and unclassified files |
| src/ | Imported Python helpers in supported flat projects |
| docs/ | Recognized guides, reviews, tutorials and reference documents |
| examples/ | Sample data, brief.json and about.json |
| tests/ | Recognized test files and a Python discovery marker when needed |
| scripts/ | Recognized build, package and verification scripts |

Existing directories stay in place. RepoBrief creates folders only when needed.
It updates ordinary relative Markdown links in the generated README, including filenames with balanced parentheses.
Check links inside moved files separately.

## Python imports

For flat Python apps, RepoBrief recognizes main.py, app.py, cli.py, run.py, main guards and executable script headers.
It moves imported root helpers and updates standard Python imports in the staged copy.
It skips automatic helper moves for packaged projects, existing src trees and unreadable Python syntax.
RepoBrief keeps imported root modules such as `test.py` in place, even when their names suggest tests. Explicit moves take priority. This check covers Python files RepoBrief can parse as UTF-8 within the 1,000,000-byte limit.
Helpers using the module file path stay in place. Check dynamic imports, assets and framework conventions yourself.
Other languages retain their existing source layout. Test each staged build before publishing.

## Keep a file in place

Use a moves file with the same source and destination, for example `{"helpers.py":"helpers.py"}`.
Keep that file outside the project. Pass `--moves ../moves.json` during both generation and verification.
Custom moves require manual review of imports and paths.

Use a new preview after any change. Verify the test count and compare the final tree with the original.
