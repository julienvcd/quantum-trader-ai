#!/usr/bin/env bash
# Publie l'application « Mon robot crypto » sur un dépôt PUBLIC servi par GitHub Pages.
# Ne publie QUE : les fichiers de app/ et etat_app.json (chiffres de SIMULATION, aucun secret).
# Le jeton (APP_TOKEN) doit être un jeton fin limité à ce seul dépôt, permission Contents: read and write.
set -euo pipefail
: "${APP_REPO:?APP_REPO manquant}"
if [ -z "${APP_TOKEN:-}" ]; then
  echo "Secret APP_PUBLIE_TOKEN absent : publication de l'app ignorée."; exit 0
fi
STATE_DIR="${1:-state}"
[ -f "$STATE_DIR/etat_app.json" ] || { echo "etat_app.json absent : rien à publier."; exit 0; }
TMP="$(mktemp -d)"
REMOTE="${APP_REMOTE_URL:-https://x-access-token:${APP_TOKEN}@github.com/${APP_REPO}.git}"  # APP_REMOTE_URL : tests locaux
git clone -q --depth 1 "$REMOTE" "$TMP/site" 2>/dev/null
cd "$TMP/site"
git checkout -q -B main
find . -mindepth 1 -maxdepth 1 ! -name .git -exec rm -rf {} +
cp -r "$GITHUB_WORKSPACE/app/." .
cp "$GITHUB_WORKSPACE/$STATE_DIR/etat_app.json" etat.json
touch .nojekyll
git add -A
git -c user.name="qtai-paper" -c user.email="qtai-paper@users.noreply.github.com" \
  commit -qm "app $(date -u +%FT%TZ)" || { echo "Rien de nouveau."; exit 0; }
git push -q origin HEAD:refs/heads/main
echo "App publiée sur https://${APP_REPO%%/*}.github.io/${APP_REPO#*/}/"
