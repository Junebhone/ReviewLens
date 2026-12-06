#!/bin/sh
# Build report/ReviewLens_Final_Report.pdf from final_report.md (needs pandoc and Google Chrome).
cd "$(dirname "$0")" || exit 1
pandoc final_report.md -s --css report.css --metadata lang=en -o final_report.html &&
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --disable-gpu --no-pdf-header-footer --virtual-time-budget=5000 \
  --print-to-pdf=ReviewLens_Final_Report.pdf "file://$PWD/final_report.html" 2>/dev/null
