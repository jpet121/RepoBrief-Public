# RepoBrief

Turn a project folder into a GitHub README, an About description and suggested topics with the AI assistant of your choice.

## What it does

RepoBrief shows which files support each suggestion and prepares a separate copy for review.

<details>
<summary>Who it helps</summary>

Maintainers who publish more than one project.

When every project page starts differently, readers have to hunt for setup steps and limits.

</details>

## Quick start

Give your preferred LLM access to RepoBrief and select your project folder or file.

1. Ask it to follow the [guide](../../../docs/GUIDE.md), keep your project’s name and show how to get a first result.
2. Review its draft. With a complete folder, [run the preview on Microsoft Windows or Linux](../../../docs/RUNNERS.md).
3. Check the proposed file moves before staging a separate copy.

## Example

See the [AI-Readable Copies example](../../../examples/ai-readable-copies/README.md) for a first PDF conversion on Windows or Debian Linux.

## Limitations

One file supports a draft. The Windows and Linux runners in GitHub Actions test RepoBrief itself. Verify your project separately.

Keep previews private. Follow the [review checklist](../../../docs/REVIEW.md) before publishing.
