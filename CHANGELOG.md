# Changelog

## 3.1.0

- Scan pages are read from the embedded page image when there is one, straightened with an estimated skew angle, upscaled, and bilevel fax pages are lightly blurred before Tesseract. All scans now go through the word-box layout; the separate legacy OCR path is removed. Measured on the hard set dev split, frozen, then run once on held-out: see `benchmarks/results.md`.
- A page banner repeated on every page is kept once instead of being removed everywhere, so the identifiers it carries stay in the output and are masked. Repeated lines with no identifier are still removed.
- New independent evaluation set: the annotated templates published by the eds-pseudo authors (BSD-3-Clause, vendored with commit and checksum). It is scored with `python -m benchmarks.independent`, reported as its own held-out column, and was not used to tune anything. No gated weights are involved.
- New `presidio-fr-recognizers` package in its own directory: French recognizers for Presidio (NIR with key check, health identifiers, phone, dates, addresses, names in context, communes), with its own tests. The benchmark's "Presidio + French recognizers" system now uses it.
- Release checks in CI: `python -m build`, `twine check --strict`, wheel install in a clean environment, Docker image build with a no-network run on a text and a scanned PDF, and the Windows installer built from `installer.iss` on pull requests that touch it.
- Tesseract runs with one OpenMP thread per page unless `OMP_THREAD_LIMIT` is set. On an 8-core machine a batch of 12 fictitious letters (6 scans) with `--jobs 4` took 78.6 s with four threads per page and 7.5 s with one; the output files are identical.
- Held-out results after the scan and banner changes, rules mode, before to after. Up: hard-set fax 63.1% to 69.4%, paged text 90.4% to 98.0%, paged noisy scans 87.0% to 94.3%, office scans 95.2% to 95.7%, Family 2 paged text 70.0% to 100.0%. Down: hard-set noisy letter scans 90.2% to 89.3%, existing-set held-out scans 97.2% to 95.9%, Family 2 fax 93.3% to 91.7%, Family 2 paged noisy scans 99.8% to 99.0%. The choice was made on dev (fax 63.1% to 69.5%, noisy 89.8% to 91.8%, existing-set scans 96.7% to 96.9%) and was not revisited after held-out.
- Tried on dev and not kept: OCR on the page raster without the embedded image (56.5% on fax), 4x upscale (61.2%), Lanczos resampling alone (62.6%), stronger blur (64.6% against 64.9%).
- Pillow is a core dependency (scan preparation).
- README rewritten; hero GIF, demo and explainer videos, poster and diagram are rebuilt with `showcase/make_showcase.sh --video`.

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
