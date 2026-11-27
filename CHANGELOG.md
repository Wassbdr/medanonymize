# Changelog

## 3.0.0

- The CLI and local server default to `auto`: use the local model if available, otherwise warn and use rules. Explicit `model` still requires the model.
- Detected dates, including dates of birth, are tagged by default. Explicit `keep` preserves dates and emits a warning.
- Batch outputs are named `doc_0001.txt`, etc., with a sensitive local `index.csv`. Single-file output names are unchanged, and INFO logs omit source names and paths.
- On POSIX, output files are 0600 and newly created output directories are 0700.
- The local server rejects untrusted Host headers, adds security headers and no longer echoes uploaded filenames.

## 2.1.0

- Process a folder of PDFs and choose which entity types to mask.
- Detect communes in location phrases, signatories, abbreviated dates and more contact formats.
- Compare local rules with French Presidio, spaCy and Philter on text and scanned PDFs.
- Run the rules-only CLI in Docker. No gated weights are included.

## 2.0.0

- Package the CLI and local review interface.
- Add opt-in model downloads and a fictitious PDF benchmark.
