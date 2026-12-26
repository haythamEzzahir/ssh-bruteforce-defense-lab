# Final Technical Report (P1 + P2 + P3)

Submission-ready report covering all three roles, the architecture, configurations,
measured results, analysis, reproduction runbook and evidence inventory.

## Deliverables

| File | Format | Use |
|---|---|---|
| `SSH_Defense_Lab_Final_Report.docx` | Microsoft Word | Primary editable submission file |
| `SSH_Defense_Lab_Final_Report.pdf` | PDF (14 pages, A4) | Ready-to-print / send to teacher |
| `final_report.tex` | LaTeX (Overleaf-ready) | Compile with `pdflatex` (2 passes for TOC) |
| `SSH_Defense_Lab_Final_Report.html` | Print HTML | Source used to generate the PDF |
| `architecture.png` | Figure | Architecture diagram embedded in all versions |
| `build_report.py` | Python | Single source of content + generators (`python-docx`, HTML, LaTeX) |

No API keys, passwords for real accounts, or SQLite databases are included.

## Regenerating

```bash
python report/build_report.py
# PDF from the HTML (Chrome/Edge headless):
chrome --headless=new --no-pdf-header-footer \
  --print-to-pdf=report/SSH_Defense_Lab_Final_Report.pdf \
  file:///.../report/SSH_Defense_Lab_Final_Report.html
```
