# Write for someone deciding whether to use the project

Generate a GitHub README, About description and topics from project facts. The Python CLI finds keywords in code and documentation. Review the Markdown before publishing.

Use verified facts to explain the task, audience and benefit. Leave GitHub unchanged until the owner approves publication.

## Discover keywords

1. Inventory reader-facing files and messages. Exclude vendor files. Locate the source of generated text.
2. Test the first task safely. Record the input, result, limits and untested claims.
3. Copy [brief.json](brief.json) to `project.json`. Replace the sample facts. Remove `keyword` and `topics`.
4. Write one benefit sentence. Use `{keyword}` once in `about`.
5. Create a fresh preview outside the repository.

```sh
python3 -B brief.py project.json --repo /path/to/project --out preview
```

Check all three files before editing.

```sh
python3 -B brief.py project.json --repo /path/to/project --check preview
```

Keep `keywords.json` and local paths private. Compare the README with About.

## Keep your own keywords

Keep `keyword` and `topics` in the brief. Use the actual phrase once in `about`. Omit `--repo` to preserve these choices.

```sh
python3 -B brief.py project.json --out manual
python3 -B brief.py project.json --check manual
```

Exit code 2 signals invalid input, a file error or a difference. Keep the original preview. Merge into a separate copy. Retain warnings, attribution, support, licensing, accessibility and security information. Check final links and return a diff for owner review.

## Name the platform

Use Linux, Windows or macOS in the README and About when applicable. Name a distribution, desktop environment or version only when the task requires it.

Show the general command first. Link to setup details for packages, launchers and fixes. List required versions beside the steps. Mark only tested systems as verified.

## Show the business value

Lead with the action, its target and a result readers can verify. State what the problem costs. Explain how the build changes that outcome.

| Weak copy | Useful copy |
| --- | --- |
| A powerful file management solution. | Find duplicate files before they fill your backup drive. |
| Improved reliability. | The export now keeps the old file if the new write fails. |
| Invalid input. | The file has no Date column. Add Date and try again. |

Support examples with facts. For savings, show the baseline, conditions and evidence.

## Help people find it

Use `--repo` by default. It replaces saved terms. Check these rules before publishing.

1. Put one primary phrase in About and repeat that sentence at the start of the README. Stay within 160 characters.
2. Use 3 to 5 supporting phrases naturally in the README. Explain actual work, outcomes and constraints. Avoid keyword lists.
3. Aim for 8 to 15 relevant [GitHub topics](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/classifying-your-repository-with-topics). Cover capabilities, industry terms, professional skills and useful technology.
4. Check every phrase against cited evidence. Keep fewer topics when necessary. Never pad, repeat, expose private terms or invent demand.

RepoBrief reads files up to 1 MB. It skips READMEs and never runs target code.
Workflow signals must share one instruction file within its first 160 lines.
Prefer shallow paths, then opening tasks within five lines. Resolve ties manually.
Related topics need their own citations. Check for misleading comments, examples and incidental imports.

Fallbacks include documented code actions, title pairs, operations with formats and objects, then supported labels.
Literal scores use three files per group at most. Code earns four points, tests two and guides one.
Evidence cannot establish search traffic. Review each line in context. Use manual mode for gaps.

Follow [GitHub README guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes). Use one title, sentence case headings, descriptive links and image alt text.

## Verify a preview

Check the generated text against the project. Use clear language and keep technical names and commands exact. RepoBrief rejects em dashes in reader-facing copy.

- Confirm that the first command works and the expected result is accurate.
- Compare the README introduction with the About description.
- Check the evidence for each suggested keyword and remove unsupported terms.
- Keep private evidence and local paths out of the published files.

Run `python3 -B -m unittest discover -v` to verify the saved examples, keyword selection and output checks.
