#!/bin/zsh
# Twice-daily forecast refresh from a Mac (run by launchd, see scripts/mv.hulhumale.update.plist).
# Downloads the latest forecasts, commits data.json, mv.json and storm.json to main and pushes;
# the push makes GitHub Actions publish the site without downloading again ([data] in the message).
export PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin
REPO="${REPO:-$HOME/.hulhumale-storm-sim}"
cd "$REPO" || exit 1
echo "=== $(date '+%Y-%m-%d %H:%M %Z') start"
git checkout -q main && git pull -q --rebase origin main || { echo "pull failed"; exit 1; }
python3 model/update.py || echo "update.py failed part way; publishing whatever was refreshed"
git add data.json mv.json storm.json
if git diff --cached --quiet; then echo "no new data"; exit 0; fi
git commit -qm "Forecast update $(date '+%Y-%m-%d %H:%M') Maldives time [data]" && git push -q origin main && echo "pushed"
