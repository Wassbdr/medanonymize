# Architecture

`extract` reads each PDF page and invokes Tesseract when the text layer is missing.
`find_all_phi` combines rules with optional local model spans. The pipeline resolves
overlaps and applies the date and age policies before rendering Markdown. The
original PDF, embedded images and metadata are not rewritten.

## Commune names

The bundled list contains official and article-free names from the
[INSEE 2025 Code officiel géographique](https://www.insee.fr/fr/statistiques/8377162),
under [Licence Ouverte 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/).
Source: INSEE, COG 2025, communes, communes associées and communes déléguées.
Download the [CSV](https://www.insee.fr/fr/statistiques/fichier/8377162/v_commune_2025.csv)
and run `python scripts/update_communes.py v_commune_2025.csv`. The script checks
the source digest. Detection uses the local list only in a geographic context.

The legacy benchmark and the side-by-side comparison measure different tasks.
The original benchmark scores the extracted body. The comparison scores
annotations from the whole document, counts unaligned source annotations as
recall misses, and applies the same OCR and extraction to each recognizer.
