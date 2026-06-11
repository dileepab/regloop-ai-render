#!/usr/bin/env bash
# Build the final submission ZIP with build artifacts and secrets excluded,
# then verify the archive is safe (no .env, no API keys, no databases) and
# that lockfiles / reproducibility files are still present.
#
# Usage (from the project root):
#   bash scripts/package_submission.sh [output.zip]
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${1:-$ROOT/regloop-ai-submission.zip}"

cd "$ROOT"
rm -f "$OUT"

zip -r "$OUT" . \
  -x "*.DS_Store" \
  -x ".git/*" \
  -x ".claude/*" \
  -x "challenge-notes/*" \
  -x "amended-policies/*" \
  -x ".env" \
  -x "backend/.env" \
  -x "backend/.venv/*" \
  -x "backend/storage/*" \
  -x "backend/*.db" \
  -x "backend/.pytest_cache/*" \
  -x "*__pycache__*" \
  -x "*.pyc" \
  -x "frontend/node_modules/*" \
  -x "frontend/.next/*" \
  -x "frontend/tsconfig.tsbuildinfo" \
  -x "frontend/.env.local" \
  -x "sample-inputs.zip" \
  -x "regloop-ai-submission.zip" \
  -x "regloop_*" \
  -x "*.mp4" \
  > /dev/null

echo "Created $OUT"
echo

fail=0

# 1. No secrets or local artifacts may ship.
for forbidden in ".env" "backend/.env" "backend/regloop.db"; do
  if unzip -l "$OUT" | awk '{print $4}' | grep -qx "$forbidden"; then
    echo "FAIL: $forbidden is inside the archive"
    fail=1
  fi
done
if unzip -l "$OUT" | grep -qE "node_modules/|\.venv/|\.next/|__pycache__"; then
  echo "FAIL: build artifacts (node_modules/.venv/.next/__pycache__) inside the archive"
  fail=1
fi

# 2. No API key material anywhere in the packaged text files.
# (Matches real keys like sk-ant-api03-<long-suffix>; placeholders such as
# the README's "sk-ant-..." are fine.)
tmp="$(mktemp -d)"
unzip -q "$OUT" -d "$tmp"
key_pattern='sk-ant-[A-Za-z0-9_-]{20,}'
if grep -rIE --exclude-dir=node_modules -l "$key_pattern" "$tmp" >/dev/null 2>&1; then
  echo "FAIL: API key material was found in the archive:"
  grep -rIE --exclude-dir=node_modules -l "$key_pattern" "$tmp" | sed "s|$tmp/|  |"
  fail=1
fi

# 3. Reproducibility files must be present (reviewer build path).
for required in \
  "README.md" \
  "docker-compose.yml" \
  "backend/requirements.txt" \
  "backend/.env.example" \
  "frontend/package-lock.json" \
  "frontend/package.json" \
  "docs/architecture.md" \
  "sample-inputs/responsibility_matrix.csv"; do
  if [ ! -e "$tmp/$required" ]; then
    echo "FAIL: required file missing from archive: $required"
    fail=1
  fi
done
rm -rf "$tmp"

if [ "$fail" -eq 0 ]; then
  echo "OK: archive is clean (no secrets/artifacts) and reproducibility files are present."
  unzip -l "$OUT" | tail -1
else
  echo "Archive verification FAILED — fix the issues above before submitting."
  exit 1
fi
