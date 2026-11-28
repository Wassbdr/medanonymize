# Changelog

## 3.0.0

- The CLI and local server default to `auto`: use the local model if available, otherwise warn and use rules. Explicit `model` still requires the model.
- Detected dates, including dates of birth, are tagged by default. Explicit `keep` preserves dates and emits a warning.
- Batch outputs are named `doc_0001.txt`, etc., with a sensitive local `index.csv`. Single-file output names are unchanged, and INFO logs omit source names and paths.
- On POSIX, output files are 0600 and newly created output directories are 0700.
- The local server rejects untrusted Host headers, adds security headers and no longer echoes uploaded filenames.
- Name tags are numbered within a batch by default (for example, `<NOM_1>`); `--tags plain` retains unnumbered tags.
- `--jobs` adds parallel batch processing without changing output names or tag numbers. Subdirectories are included only with `--recursive`.
- `--mode rules+ner` adds opt-in local NER. It does not change the `auto` default.
- Publish the held-out hard-set and existing-set comparisons. On fictitious held-out text letters, rules+NER reached 99.0% identifier recall and fully covered 10/24 letters; it fully covered 0/24 fax scans.
- Extend rules to mixed-case and lowercase title names, numbered streets with trailing street types, communes in prose and facility headers, and accent-free cues.
- Report Family 2 separately as a regression check, not an independent evaluation. Document the native paged banner losses and retain the 85% handwritten result measured before the rule changes. Refresh the showcase from the saved benchmark reports.

## 2.1.0

- Process a folder of PDFs and choose which entity types to mask.
- Detect communes in location phrases, signatories, abbreviated dates and more contact formats.
- Compare local rules with French Presidio, spaCy and Philter on text and scanned PDFs.
- Run the rules-only CLI in Docker. No gated weights are included.

## 2.0.0

- Package the CLI and local review interface.
- Add opt-in model downloads and a fictitious PDF benchmark.
