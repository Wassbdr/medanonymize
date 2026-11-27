Setup : 20 CR fictifs × 2 variantes (texte, scan 200 dpi), graine 2026, dates en mode `tag`, CPU Intel(R) Xeon(R) Processor (8 vCPU), Tesseract tesseract 4.1.1.

**Mode `rules`**

| Entité | Rappel texte | Précision texte | Rappel scan | Précision scan |
|---|---:|---:|---:|---:|
| NOM | 100.0 % | 85.8 % | 100.0 % | 81.4 % |
| DATE | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| DATE_NAISSANCE | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| SECU | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| TEL | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| MAIL | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| ADRESSE | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| ZIP | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| VILLE | 50.0 % | 100.0 % | 50.0 % | 100.0 % |
| HOPITAL | 95.0 % | 95.0 % | 95.0 % | 95.0 % |
| IBAN | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| **Total** | **93.5 %** | **94.8 %** | **93.3 %** | **93.4 %** |

| | Texte | Scan |
|---|---:|---:|
| Identifiants distincts encore lisibles (en-tête compris) | 21 / 375 | 21 / 375 |
| Termes cliniques sur-masqués | 0 / 160 | 0 / 160 |
| Termes cliniques perdus à l'extraction | 0 | 8 |
| Temps moyen par document | 0.18 s | 1.19 s |
