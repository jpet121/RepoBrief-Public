# Verify a preview

Run `python3 -B -m unittest -v` in the RepoBrief folder.

- Check both saved examples. Check that the large CSV example identifies the actual tool and shows the expected output.
- Check that manual output preserves the selected phrase and topics.
- Test unsupported terms, source changes, ranking, comments and test fixtures.
- Verify one primary phrase, 3 to 5 natural supporting phrases and 8 to 15 evidence-backed topics. Explain any shortfall.
- Check the merged copy for em dashes. Verify each inferred term’s citations.
- Compare files after edits. Use a new folder if a preview exists.

Read [the guide](GUIDE.md) before merging. Keep private evidence outside public copy.

## Before every GitHub publication

Use the [public folder workflow](GUIDE.md#prepare-the-public-folder). Stage a clean copy with `--check` and `--stage`. Inspect remaining root files, repair moved references, verify links and rerun applicable builds and tests. Publish only the reviewed staging tree. Keep the preview, hashes, evidence and private reports outside it.
