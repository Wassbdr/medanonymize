Setup : 20 CR fictifs × 2 variantes (texte, scan 200 dpi), graine 2026, dates en mode `tag`, CPU Intel(R) Xeon(R) Processor (8 vCPU), OCR tesseract 4.1.1.

**Mode `rules`**

| Entité | Rappel texte | Précision texte | Rappel scan | Précision scan |
|---|---:|---:|---:|---:|
| NOM | 100.0 % | 100.0 % | 100.0 % | 95.1 % |
| DATE | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| DATE_NAISSANCE | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| SECU | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| TEL | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| MAIL | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| ADRESSE | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| ZIP | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| VILLE | 50.0 % | 100.0 % | 50.0 % | 100.0 % |
| HOPITAL | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| IBAN | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| **Total** | **93.8 %** | **100.0 %** | **93.6 %** | **98.3 %** |

| | Texte | Scan |
|---|---:|---:|
| Identifiants distincts encore lisibles (en-tête compris) | 21 / 375 | 21 / 375 |
| Termes cliniques sur-masqués | 0 / 160 | 0 / 160 |
| Termes cliniques perdus à l'extraction | 0 | 8 |
| Temps moyen par document | 0.17 s | 1.11 s |
