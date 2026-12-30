# Review a draft before sharing it

## Check the preview

1. [Verify the preview](GUIDE.md) using the same inputs. Open the README and About side by side. Check the title, first sentence and topics for accuracy and private names.
2. If you have `keywords.json`, follow the citations. Replace suggestions that describe a dependency or a secondary task.
3. Give the instructions to a new reader. Ask them to try the first task in a safe copy and show you the result. Fix the first unclear step and try again.

## Before every GitHub publication

- Compare the [staged copy](GUIDE.md#prepare-the-public-folder) with the original. Restore warnings, license terms, attribution, accessibility instructions and security contacts.
- Check links, moved paths, imports and workflows. Run the project’s own builds and tests on supported platforms. Compare test counts.
- Inspect the final file list and diff for credentials, diagnostics, personal paths, proposals and private reports. Share only approved files.

## Test RepoBrief itself

GitHub’s ZIP omits the test suite. Clone the repository to run it. Check that the `tests` folder exists first.

- Linux uses `python3 -B -m unittest discover -v`.
- Windows uses `python -B -m unittest discover -v`.

Confirm that tests actually ran. These checks cover RepoBrief. Verify each project’s claims separately.
