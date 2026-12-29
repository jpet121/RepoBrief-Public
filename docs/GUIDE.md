# Generate and check a preview

Use Python 3.10 or later. Generate a GitHub README, About description and topics from verified facts. Run the Python CLI to find keywords in code and documentation. Review the Markdown before publishing.

Keep paths, facts, overrides and previews private. Work outside the source folder. Get owner approval before publishing to GitHub.

## Discover keywords

1. Inventory reader-facing files and messages. Exclude vendor files. Locate the source of generated text.
2. Test the first task safely. Record the input, result, limits and untested claims.
3. Copy [brief.json](../examples/repobrief/brief.json) to `project.json`. Replace the sample facts. Remove `keyword` and `topics`.
4. Write one benefit sentence. Use `{keyword}` once in `about`.
5. Create a fresh preview outside the repository.

```sh
python3 -B brief.py project.json --repo /path/to/project --out preview
python3 -B brief.py project.json --repo /path/to/project --check preview
```

Expect Verified and four filenames. Match the first README sentence to About before editing.

## Keep your own keywords

Keep `keyword` and `topics`. Put the phrase once in `about`. Omit `--repo` for text only.

```sh
python3 -B brief.py project.json --out manual
python3 -B brief.py project.json --check manual
```

To stage saved terms, add `--manual` to both repository commands. Expect three files.

## Recover from an error

Exit code 2 means invalid input, a file error or a changed preview.
Check the named field or file. If the preview exists, choose a new folder for `--out`.
If `--check` reports a difference, compare a fresh preview with the original before merging.

Merge into a separate copy. Retain warnings, attribution, support, licensing, accessibility and security information. Check final links and return a diff for owner review.

## Describe the platform and benefit

Use Linux, Windows or macOS in the README and About when applicable. Name a distribution, desktop environment or version only when the task requires it.

Show the general command first. Link to setup details for packages, launchers and fixes. List required versions beside the steps. Mark only tested systems as verified.

Lead with the action, its target and a result readers can verify. Explain the cost of the problem and how the project helps its audience.

| Weak copy | Useful copy |
| --- | --- |
| A powerful file management solution. | Find duplicate files before they fill your backup drive. |
| Improved reliability. | The export now keeps the old file if the new write fails. |
| Invalid input. | The file has no Date column. Add Date and try again. |

Support examples with facts. For savings, show the baseline, conditions and evidence.

## Help people find it

1. Put one primary phrase in About and repeat that sentence at the start of the README. Stay within 160 characters.
2. Use 3 to 5 supporting phrases naturally in the README. Explain actual work, outcomes and constraints. Avoid keyword lists.
3. Aim for 8 to 15 relevant [GitHub topics](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/classifying-your-repository-with-topics). Cover capabilities, industry terms, professional skills and useful technology.
4. Check every phrase against cited evidence. Keep fewer topics when necessary. Never pad, repeat, expose private terms or invent demand.

RepoBrief reads files up to 1 MB. It skips READMEs and never runs target code.
Workflow signals must share one instruction file within its first 160 lines.
Prefer shallow paths, then opening tasks within five lines. Resolve ties manually.
Related topics need their own citations. Discovery uses the planned files. Check for misleading comments, examples and incidental imports.

Fallbacks include documented code actions, title pairs, operations with formats and objects, then supported labels.
Literal scores use three files per group at most. Code earns four points, tests two and guides one.
Evidence cannot establish search traffic. Review each line in context. Use manual mode for gaps.

Follow [GitHub README guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes). Use one title, sentence case headings, descriptive links and image alt text.

## Review the language

Never use em dashes in the README, About, topics or other reader-facing text. Use a period, comma or line break. Check merged text. Fix rejected fields in the brief. Preserve command flags and exact technical names.

Aim for about 80% ASD-STE100 style. Use 75% as the minimum editorial target. Read each document in context. Record “meets”, “revise” or “uncertain” with a passage and reason. Revise unclear passages. Keep uncertain cases open. These judgments do not establish a numerical score or certification.

- Use common words and active verbs. Give one idea per short sentence.
- Explain each necessary technical term on first use. Drop unused acronyms. Use each term consistently.
- Put steps in the order people perform them. Show what works, what fails and what to do next.
- Separate facts, assumptions, decisions, risks and actions when they apply.
- Cut praise and filler. Keep details needed for accuracy.
- Preserve code, commands, interface names, exact definitions, standards and required legal text.

## Match the format to the task

| Surface | Order |
| --- | --- |
| README | Name, outcome, audience, problem, gain, first task, expected result, limits, help |
| About | Task and gain in one sentence, then relevant topics in the topic field |
| Guide | Goal, prerequisites, warning, numbered steps, success check, recovery |
| Release notes | Version and date, user impact, breaking changes, required action, known limits |
| Help or error | What happened, affected item, next action, success signal |
| Contribution or issue form | Purpose, required evidence, steps, expected result, review path |
| Decision or risk report | Facts, assumptions, decision, risks, owner and next action |

Skip fields that do not apply. Keep dates, units, versions and product names consistent. Reserve tables for comparisons. Use code blocks for multiline commands.

Run the [preview checks](REVIEW.md) before merging.
Ask a new reader to explain the benefit, run the first task and show the result. Record where they stopped. Fix the first unclear step. Repeat the test. Keep review notes out of public copy.

## Prepare the public folder

Prepare a **separate source copy** for every GitHub publication. Preserve the working folder, archives and private reports. RepoBrief never pushes to GitHub.

1. Use the Git root. RepoBrief copies current contents of tracked files. Review untracked files separately. For plain folders, include only public material.
2. Generate a fresh preview with `--repo`. Replace older previews to include permissions. Inspect paths, destinations, SHA-256 hashes, permissions and exclusions in `layout.json`. Exclusions can miss private files.
3. Keep the README, license, configuration, entry points and runtime files at the root. Check ambiguous helpers and framework paths. RepoBrief moves supporting files into `docs/`, `tests/`, `scripts/` and `examples/`. Existing directories stay intact.
4. For custom moves, use `--moves moves.json` on both commands. Try `{"stress.py":"tests/stress.py","build.cmd":"build.cmd"}`. Resolve collisions and regenerate after changes.
5. Verify and stage in a new folder. Repeat any `--manual` and `--moves` options.

```sh
python3 -B brief.py project.json --repo /path/to/project --check preview --stage ready
```

6. Merge the reviewed README into `ready`. Staging preserves source bytes and executable permissions. Repair links, imports, package discovery, build paths, workflows and commands. Verify test counts. Run builds and tests on supported systems. Fix failures.
7. Inspect the tree and diff for secrets, diagnostics, caches, generated files, local paths and unrelated material. Put binaries in releases. Publish only approved files from `ready`. Check the remote tree.
