# AFRA Publication Production Report

INTERNAL REVIEW DRAFT - RIGHTS NOT CLEARED FOR PUBLICATION

## Outputs

- [AFRA_BIBLE_PUBLICATION.pdf](AFRA_BIBLE_PUBLICATION.pdf): 34 pages; 216 source blocks/cells checked; 0 missing; 0 blank pages; 0 text-bound violations.
- [AFRA_ATLAS_PUBLICATION.pdf](AFRA_ATLAS_PUBLICATION.pdf): 196 pages; 2962 source blocks/cells checked; 0 missing; 0 blank pages; 0 text-bound violations.

## Visual Proofing

Representative PyMuPDF raster proofs and contact sheets are under previews/. Raster generation and automated bounds tests do not alone constitute human visual approval.

### Agent Visual Inspection Completed

The final exported pages below were opened with `view_image` after PyMuPDF rasterisation, not inferred from page counts. This records an agent visual inspection, not Owner, legal or printer approval.

| Final PDF | Pages inspected at reading size | Specific checks |
|---|---|---|
| Bible | 10, 13, 26, 31 | Capital/yield separation, duty arrows, digital/non-digital access paths, inherited safeguards; labels readable, captions fit, no observed overlap or cropping |
| Atlas | 11 | Signed inflation values, negative copper bars, hatched absent Eritrea observation, exact-value column and provenance footer |
| Atlas | 42 | Population heading repair explicitly labelled; eight country-table columns align and remain within the page |
| Atlas | 55 | Long exact-decimal labels, observation years and TWN as NO OBSERVATION, not zero |
| Atlas | 186 | Long poverty-series title, mixed years, recorded zero values distinguished from hatched missing observations, source vintage and rights footer |

Contact sheets were also inspected for covers, contents, all regional openers and Bible book openers. An initial white-on-white conceptual-figure bug and an extra Atlas page break were found, fixed and re-rendered. The corrected long FUTURE GENERATIONS opener was inspected at reading size before the four principle spreads were inserted; only its page position changed.

No full manual inspection of every Atlas page or formal accessibility assessment is claimed. Automated full-source content checks, figure-canvas text bounds and all-page PDF text bounds complement the representative visual checks.

## Editorial Findings

- SOURCE STATUS CONFLICT: Charter Article 3.5 still records E6 as OPEN, while the licensed store and subsequent Atlas register record ingested series. This export does not amend the Charter or close E6.
- RIGHTS: 34_Data/SOURCE_LICENSING.md section 5 and the Atlas licence register leave O-6 ratification outstanding; BIBLE_PRODUCTION_SPEC.md leaves actual-use print clearance outstanding. Internal review only.
- FACT CHECK: Bible prose, historical statements and institutional claims remain subject to its required White Paper fact-check. Conceptual illustrations do not verify or strengthen those claims.
- SOURCE DIVERGENCE: the Africa manuscript's Stats SA comparison is preserved as source text, not plotted. It uses different reference periods and unresolved terms; causation cannot be inferred from it.
- EXPORT-ONLY HEADING REPAIR: missing population column headings in AFRICA, ASIA, EUROPE, AMERICAS, OCEANIA, MIDDLE_EAST are labelled in the export. Source cells, source files and masters are unchanged.

## Remaining Limitations

- Internal review only; O-6 ratification, actual-use rights, Owner and fact-check approval outstanding.
- No cartographic geometry ingested or used; no maps or inferred territorial claims.
- sRGB screen PDF, not CMYK/PDF-X-4; no bleed, crop marks, imposition or press output intent.
- No tagged PDF/UA or embedded alt-text structure. Exact-value and description JSON companions provided.
- SVG text depends on installed fonts; font embedding/subsetting and redistribution rights need prepress review.
- Stock, wet colour proof, binding dummy and final pagination/signature must be agreed with printer.
- Latest non-null values may be old; mixed observation years are not harmonised or causal evidence.
- Source precision is retained in labels and JSON; plot geometry uses floating-point coordinates only.

## Reproduction

Run `_tooling/export_publication.py` with ReportLab, matplotlib, PyMuPDF and Pillow installed. No network access is used. Source snapshots and exact-value graphic records are in publication_manifest.json and chart_data.json. Country rosters come from each manuscript, not guessed region membership.

### Verified Local Runtime

The actual build and twelve passing regression tests used Python 3.13 at `C:/Python313/python.exe`, with ReportLab 4.4.10, matplotlib 3.11.1, PyMuPDF 1.28.2 and Pillow 12.2.0. The shared editor interpreter remains Python 3.15 alpha and reports missing rendering-library imports; no shared interpreter settings were changed.

```powershell
& 'C:/Python313/python.exe' -B C:/Code/korenetnew/AFRA_GLOBAL/_tooling/export_publication.py
& 'C:/Python313/python.exe' -B -m unittest discover -s C:/Code/korenetnew/AFRA_GLOBAL/_tooling -p test_export_publication.py -v
```

Final artifact verification: 140 empirical figures, 16 conceptual figures, 156 SVG companions and 156 300-dpi PNG companions; 50 representative PDF raster proofs. The country-series companion contains 2,180 entries, including explicitly missing observations. Source hashes matched before and after the build. The seven source volumes and complete Bible yielded 2,962 and 216 checked text blocks/table cells respectively, with none missing.

Rebuilding replaces this generated report and its previews. Any subsequent build requires fresh visual review; this inspection record must not be treated as approval of changed output.
