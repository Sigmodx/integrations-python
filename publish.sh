#!/usr/bin/env bash
# Publish sigmodx-integrations to PyPI.
set -euo pipefail
cd "$(dirname "$0")"

for env_file in .env ../../Sigmodx/sdk/python/.env; do
  if [[ -f "$env_file" ]]; then
    set -a
    # shellcheck disable=SC1090
    source "$env_file"
    set +a
    break
  fi
done

if [[ -z "${TWINE_PASSWORD:-}" ]]; then
  echo "Set TWINE_PASSWORD in .env or Sigmodx/sdk/python/.env"
  exit 1
fi

if [[ ! -d .venv ]]; then
  python3 -m venv .venv
fi
.venv/bin/pip install -q build twine

VERSION=$(.venv/bin/python -c "import re; print(re.search(r'(?m)^version\s*=\s*\"([^\"]+)\"', open('pyproject.toml').read()).group(1))")
echo "Publishing sigmodx-integrations $VERSION"

rm -rf dist
.venv/bin/python -m build
TWINE_USERNAME=__token__ TWINE_PASSWORD="$TWINE_PASSWORD" \
  .venv/bin/twine upload --non-interactive "dist/sigmodx_integrations-${VERSION}"*

echo "Done. Verify: pip index versions sigmodx-integrations"
