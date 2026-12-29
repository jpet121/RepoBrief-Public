# RepoBrief

## What it does

Point your preferred AI assistant at a project folder or file. Use RepoBrief to turn what it finds into a GitHub README, a short About description and suggested topics.

With a project folder, you can also preview a cleaner file layout and build a separate copy for review. Your original stays in place.

## Quick start

Give your LLM access to [RepoBrief’s guide](docs/GUIDE.md) and the project. In a desktop assistant, select the folder or file. In a chat, attach the files you’re comfortable sharing. Then paste this prompt.

> Use RepoBrief on the project I selected. Keep its real name. Explain who needs it, what problem it solves and how to get a first result. Show one concrete example. Check the Windows and Linux instructions against the project files. Flag anything you can’t verify. Show me the README, GitHub About text, topics and proposed file moves. Leave my originals alone and don’t publish.

A single file is enough for a draft. For a verified preview, give an assistant with terminal access the full project folder and RepoBrief.

**Running it yourself?** Use Python 3.10 or later. [Microsoft Windows runner](docs/RUNNERS.md#microsoft-windows-runner) · [Linux runner](docs/RUNNERS.md#linux-runner).

## Example

[AI-Readable Copies](https://github.com/jpet121/AI-Readable-Copies) turns PDFs and Office files into local Markdown. What should a new user do with their first PDF?

[Read the README RepoBrief generated](examples/ai-readable-copies/README.md) or [see the project facts behind it](examples/ai-readable-copies/brief.json). The example covers both launchers and shows where to check the conversion.

## Limitations

RepoBrief can’t infer a whole project from one file. Review suggested moves, public claims and required notices before sharing.

The [GitHub Actions workflow](.github/workflows/verify.yml) tests RepoBrief on a **Microsoft Windows runner** and an **Ubuntu Linux runner**. Your project needs its own tests.

[Review a preview](docs/REVIEW.md) · [See what moves](docs/LAYOUT.md)
