#!/usr/bin/env bash
# macOS / Linux entry point. Installs uv (user-space) if needed, then runs scripts/bootstrap.py.
# No sudo, no shell rc edits, no system packages.
#
# Everything installs into <work>/.rollup-env/<skill>, where <work> is the folder
# you run this from (the project folder, with your source assets) - never inside
# the skill folder. Override with --work <project> or pin the env with --env-home <dir>
# / ROLLUP_ENV_HOME / ROLLUP_WORK_DIR.
set -euo pipefail
SKILL="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SLUG="$(basename "$SKILL" | sed 's/^rollup-//')"
WORK="${ROLLUP_WORK_DIR:-$(pwd)}"
WORK="$(cd "$WORK" && pwd)"
HOME_DIR="${ROLLUP_ENV_HOME:-}"
while [ $# -gt 0 ]; do
  case "$1" in
    --work) WORK="$(cd "$2" && pwd)"; shift 2 ;;
    --env-home) HOME_DIR="$2"; shift 2 ;;
    *) break ;;
  esac
done
[ -n "$HOME_DIR" ] || HOME_DIR="$WORK/.rollup-env/$SLUG"
mkdir -p "$HOME_DIR"; HOME_DIR="$(cd "$HOME_DIR" && pwd)"
case "$HOME_DIR/" in
  "$SKILL"/*)
    echo "[setup] refusing to install inside the skill folder ($HOME_DIR)." >&2
    echo "        Run setup from your project folder, or pass --work <project> / --env-home <dir>." >&2
    exit 2 ;;
esac
export ROLLUP_ENV_HOME="$HOME_DIR"
export ROLLUP_WORK_DIR="$WORK"
echo "[setup] env folder: $HOME_DIR"

TOOLS="$HOME_DIR/tools"
UV="$TOOLS/uv/uv"
if [ ! -x "$UV" ]; then
  if [ -x "$TOOLS/uv/bin/uv" ]; then UV="$TOOLS/uv/bin/uv"
  elif command -v uv >/dev/null 2>&1; then UV="$(command -v uv)"
  else
    echo "[setup] installing uv into $TOOLS/uv"
    mkdir -p "$TOOLS/uv"
    curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR="$TOOLS/uv" UV_NO_MODIFY_PATH=1 sh
    UV="$TOOLS/uv/uv"
    [ -x "$UV" ] || UV="$TOOLS/uv/bin/uv"
  fi
fi
export UV_CACHE_DIR="$HOME_DIR/cache/uv"
export UV_PYTHON_INSTALL_DIR="$HOME_DIR/python"
export UV_LINK_MODE=hardlink
export UV_PROJECT_ENVIRONMENT="$HOME_DIR/venv"
export HF_HOME="$HOME_DIR/hf"
mkdir -p "$UV_CACHE_DIR" "$UV_PYTHON_INSTALL_DIR"
"$UV" run --python 3.12 --python-preference only-managed --no-project -- "$SKILL/scripts/bootstrap.py" "$@"
