#!/usr/bin/env bash
# Installs project-local tools into .tools/ and .venv/. Safe to rerun.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

SUITE_TAG=2026-12-20
SUITE_FILE_DATE=20261220

missing=()
for tool in g++ make python3 curl perl; do
  command -v "$tool" >/dev/null || missing+=("$tool")
done
if ((${#missing[@]})); then
  echo "Missing: ${missing[*]}" >&2
  echo "Ubuntu/Debian/WSL2: sudo apt-get install -y g++ make curl perl python3-venv python3-dev" >&2
  echo "macOS:              xcode-select --install && brew install python" >&2
  exit 1
fi

case "$(uname -s)-$(uname -m)" in
  Linux-x86_64)  platform=linux-x64    sha=0a72cf8a947889e1852a773f7ae357d2b493005781ddbae2eeda23849d35eb1c ;;
  Linux-aarch64) platform=linux-arm64  sha=54fbfbb23a5cc493e5daeb8a3914c357a8c864c67aa79c6b1edd4ac5b003afe1 ;;
  Darwin-arm64)  platform=darwin-arm64 sha=8646351b93f4ab0f1487f81e46dd227c5c934168f02e47c1456b0c7cd5fdf41c ;;
  *) echo "Unsupported platform: $(uname -s) $(uname -m). On Windows use WSL2 or Codespaces." >&2; exit 1 ;;
esac

# Before env.sh: the venv must come from the system Python, not the suite's.
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
fi
.venv/bin/pip install --quiet --disable-pip-version-check -r requirements.txt

stamp=".tools/.installed-$SUITE_TAG-$platform"
if [ ! -f "$stamp" ]; then
  rm -rf .tools
  mkdir -p .tools
  archive=".tools/suite.tgz"
  curl -fL --retry 3 -o "$archive" \
    "https://github.com/YosysHQ/oss-cad-suite-build/releases/download/$SUITE_TAG/oss-cad-suite-$platform-$SUITE_FILE_DATE.tgz"
  echo "$sha  $archive" | shasum -a 256 -c -
  tar -xzf "$archive" -C .tools
  rm "$archive"
  touch "$stamp"
fi

echo "Ready. Next: source env.sh && make lint test cov"
