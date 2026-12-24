# Source this file: source env.sh
_root="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
export PATH="$_root/.venv/bin:$_root/.tools/oss-cad-suite/bin:$PATH"
unset _root
