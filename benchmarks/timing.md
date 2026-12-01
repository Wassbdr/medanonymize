# CPU time per page

12 fictitious family 1 letters (seed 7001), one page each, on Intel(R) Xeon(R) Processor, 8 logical CPUs, 8 torch threads, no GPU. Extraction includes Tesseract tesseract 4.1.1 for scans. Mean over the letters after one warm-up document; model loading is not counted.

Regenerate: `python -m benchmarks.timing`

| Input | Mode | Detection (ms/page) | Slowest page (ms) | Extraction (ms/page) | Total (ms/page) |
| --- | --- | ---: | ---: | ---: | ---: |
| text | rules | 10.8 | 11.9 | 317.8 | 328.6 |
| text | rules+ner | 1566.9 | 1713.0 | 317.8 | 1884.7 |
| text | rules+tagger | 615.7 | 698.8 | 317.8 | 933.5 |
| scan | rules | 14.9 | 21.4 | 2495.0 | 2509.9 |
| scan | rules+ner | 1676.7 | 1974.0 | 2495.0 | 4171.7 |
| scan | rules+tagger | 603.3 | 689.8 | 2495.0 | 3098.3 |
