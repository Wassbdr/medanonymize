# presidio-fr-recognizers

French identifier recognizers for [Microsoft Presidio](https://github.com/microsoft/presidio).
presidio-analyzer 2.2.365 has country-specific recognizers for 18 countries and none for
France; this pack adds the formats found in French administrative and medical text.

It is a separate package inside the MedAnonymize repository. It does not import
`medanonymize` and was written from the public format definitions, not from the
MedAnonymize rules. It is the `Presidio + French recognizers` system of the
[MedAnonymize comparison](../benchmarks/hard/results.md).

## Install

```sh
python -m pip install ./presidio-fr-recognizers
```

## Use

```python
from presidio_analyzer import AnalyzerEngine, RecognizerRegistry
from presidio_analyzer.nlp_engine import NlpEngineProvider
from presidio_fr_recognizers import add_french_recognizers

nlp = NlpEngineProvider(nlp_configuration={
    "nlp_engine_name": "spacy",
    "models": [{"lang_code": "fr", "model_name": "fr_core_news_lg"}],
}).create_engine()
registry = RecognizerRegistry(supported_languages=["fr"])
registry.add_nlp_recognizer(nlp)
add_french_recognizers(registry)

engine = AnalyzerEngine(registry=registry, nlp_engine=nlp, supported_languages=["fr"])
for hit in engine.analyze("Mme L. Morel, IPP 1234567890, née le 3 mars 1958 à Quimper.", language="fr"):
    print(hit.entity_type, hit.start, hit.end, hit.score)
```

Each recognizer can also be added on its own, for example
`registry.add_recognizer(FrNirRecognizer())`. `french_spans(text)` returns the same
matches as `(entity, start, end)` triples without Presidio installed.

## Recognizers

| Class | Entities | What it matches |
| --- | --- | --- |
| `FrNirRecognizer` | `FR_NIR` | Social security number, kept only if the control key is valid (Corsica `2A`/`2B` included) |
| `FrHealthIdRecognizer` | `FR_IPP`, `FR_NDA`, `FR_RPPS`, `FR_ADELI`, `FR_FINESS`, `FR_ID`, `FR_ROOM` | Patient, stay, practitioner, facility, reference and room numbers after their cue word |
| `FrPhoneRecognizer` | `FR_PHONE`, `FR_SHORT_PHONE` | `0X XX XX XX XX`, `+33`, `0033`, optional extension; short numbers after a phone cue |
| `FrDateRecognizer` | `FR_DATE_NUM`, `FR_DATE_TEXT`, `FR_DATE_ISO` | `14.05`, `3/3/25`, `lundi 3 mars 2025`, `du 18 au 19 août`, `2025-03-07` |
| `FrContactRecognizer` | `FR_EMAIL`, `FR_URL`, `FR_PLATE` | E-mail with `[at]`/`[dot]` spellings, URLs, SIV and FNI number plates |
| `FrAddressRecognizer` | `FR_ADDRESS`, `FR_POSTCODE`, `LOCATION` | Numbered streets, postcodes, commune names after a postcode or a location cue |
| `FrPersonRecognizer` | `FR_CIVILITY`, `FR_PERSON` | Names after a civility (`Mme`, `Dr`, `Pr`) or a form label (`Nom`, `Patient`) |

`FrenchRecognizer` reports all of them from one instance. Every result has score 0.85
unless `score=` is passed.

## Limits

- Names are found only after a civility or a form label. Add Presidio's spaCy recognizer for names in running text.
- Dates directly after `TA`, `EVA`, `score`, `Glasgow` and similar cues, or before `mmHg`, `mg`, `mmol`, `g/L`, are skipped. Other fractions such as `3/4` can still be read as a date.
- Commune names are matched only after a postcode, after a cue such as `vit à` or `né à`, or before `, le` or `cedex`. A bare commune name in a sentence is not reported.
- IPP, NDA and the other health numbers have no public checksum; they need their cue word.

## Data

`communes.txt.gz` lists the commune names of the INSEE Code officiel géographique 2025
(Licence Ouverte 2.0), built by `scripts/update_communes.py` in the parent repository.

## Tests

```sh
python -m pip install './presidio-fr-recognizers[test]'
python -m pytest presidio-fr-recognizers/tests
```

## Licence

MIT.
