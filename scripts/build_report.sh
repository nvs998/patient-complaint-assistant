#!/usr/bin/env bash
# Build docs/report.docx (editable) and docs/report.pdf from docs/report.md + transcripts.
# Needs pandoc; PDF also needs LibreOffice. Run from the repo root: bash scripts/build_report.sh
set -euo pipefail
cd "$(dirname "$0")/.."
python scripts/run_scenarios.py >/dev/null || true
tmp=$(mktemp -d)
cp docs/report.md "$tmp/full.md"
for f in transcripts/rules/UC*.md; do
  echo -e "\n" >> "$tmp/full.md"
  # demote headings so each transcript is a sub-section of the appendix
  sed -e 's/^# /## /' -e 's/<sub>/*Actions: /' -e 's#</sub>#*#' "$f" >> "$tmp/full.md"
done
pandoc "$tmp/full.md" --resource-path=docs -o docs/report.docx --toc
if command -v soffice >/dev/null; then
  soffice --headless --convert-to pdf --outdir docs docs/report.docx >/dev/null
fi
echo "Built docs/report.docx $( [ -f docs/report.pdf ] && echo and docs/report.pdf )"
