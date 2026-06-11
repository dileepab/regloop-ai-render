#!/usr/bin/env bash
# Build the final submission ZIP with build artifacts and secrets excluded,
# then verify the archive is safe (no .env, no API keys, no databases) and
# that lockfiles / reproducibility files are still present.
#
# Usage (from the project root):
#   bash scripts/package_submission.sh [output.zip]
#
# Forum-requested reviewer convenience: the challenge forum asks submissions
# that are not hosted to "at least include an API key". To deliberately ship
# the key files (project-root .env for docker compose substitution and
# backend/.env for the local run path), build with:
#   INCLUDE_API_KEY=1 bash scripts/package_submission.sh
# Use a limited-budget key and rotate/revoke it after the review.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${1:-$ROOT/regloop-ai-submission.zip}"
INCLUDE_API_KEY="${INCLUDE_API_KEY:-0}"

cd "$ROOT"
rm -f "$OUT"

EXCLUDES=(
  -x "*.DS_Store"
  -x ".git/*"
  -x ".claude/*"
  -x "challenge-notes/*"
  -x "amended-policies/*"
  -x "backend/.venv/*"
  -x "backend/storage/*"
  -x "backend/*.db"
  -x "backend/.pytest_cache/*"
  -x "*__pycache__*"
  -x "*.pyc"
  -x "frontend/node_modules/*"
  -x "frontend/.next/*"
  -x "frontend/tsconfig.tsbuildinfo"
  -x "frontend/.env.local"
  -x "sample-inputs.zip"
  -x "regloop-ai-submission.zip"
  -x "regloop_*"
  -x "*.mp4"
)
if [ "$INCLUDE_API_KEY" != "1" ]; then
  EXCLUDES+=( -x ".env" -x "backend/.env" )
fi

zip -r "$OUT" . "${EXCLUDES[@]}" > /dev/null

echo "Created $OUT"
echo

fail=0

# 1. Local databases never ship; .env files only ship in INCLUDE_API_KEY mode.
forbidden_list=("backend/regloop.db")
if [ "$INCLUDE_API_KEY" != "1" ]; then
  forbidden_list+=(".env" "backend/.env")
fi
for forbidden in "${forbidden_list[@]}"; do
  if unzip -l "$OUT" | awk '{print $4}' | grep -qx "$forbidden"; then
    echo "FAIL: $forbidden is inside the archive"
    fail=1
  fi
done
if unzip -l "$OUT" | grep -qE "node_modules/|\.venv/|\.next/|__pycache__"; then
  echo "FAIL: build artifacts (node_modules/.venv/.next/__pycache__) inside the archive"
  fail=1
fi

tmp="$(mktemp -d)"
unzip -q "$OUT" -d "$tmp"
key_pattern='sk-ant-[A-Za-z0-9_-]{20,}'

if [ "$INCLUDE_API_KEY" != "1" ]; then
  # 2a. No API key material anywhere in the packaged text files.
  # (Matches real keys like sk-ant-api03-<long-suffix>; placeholders such as
  # the README's "sk-ant-..." are fine.)
  if grep -rIE --exclude-dir=node_modules -l "$key_pattern" "$tmp" >/dev/null 2>&1; then
    echo "FAIL: API key material was found in the archive:"
    grep -rIE --exclude-dir=node_modules -l "$key_pattern" "$tmp" | sed "s|$tmp/|  |"
    fail=1
  fi
else
  # 2b. Reviewer-key mode: key files must be present and contain a real key,
  # and key material must not leak anywhere beyond those two files.
  echo "WARNING: INCLUDE_API_KEY=1 — shipping a live API key in .env and backend/.env"
  echo "         (forum-requested reviewer convenience). Use a limited-budget key and"
  echo "         rotate/revoke it after the review."
  for envfile in ".env" "backend/.env"; do
    if ! grep -qIE "$key_pattern" "$tmp/$envfile" 2>/dev/null; then
      echo "FAIL: INCLUDE_API_KEY=1 but $envfile is missing or contains no real key"
      fail=1
    fi
  done
  leaks="$(grep -rIE --exclude-dir=node_modules -l "$key_pattern" "$tmp" 2>/dev/null \
    | grep -vx "$tmp/.env" | grep -vx "$tmp/backend/.env" || true)"
  if [ -n "$leaks" ]; then
    echo "FAIL: API key material leaked outside the two .env files:"
    echo "$leaks" | sed "s|$tmp/|  |"
    fail=1
  fi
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
  echo "OK: archive verified ($([ "$INCLUDE_API_KEY" = "1" ] && echo 'reviewer-key mode' || echo 'no secrets')) and reproducibility files are present."
  unzip -l "$OUT" | tail -1
else
  echo "Archive verification FAILED — fix the issues above before submitting."
  exit 1
fi
