#!/bin/bash
# Start the local AGL workspace with an optional, process-only DeepSeek key.
set +x
set -eu
agl_dir="$(cd "$(dirname "$0")" && pwd)"
agl_python="${AGL_PYTHON:-$agl_dir/../.venv/bin/python}"
if [[ ! -x "$agl_python" ]]; then
  echo "From the FAIRY checkout, run uv sync --frozen, or set AGL_PYTHON to the project interpreter." >&2
  exit 1
fi
if ! ( cd "$agl_dir" && "$agl_python" -B -c 'from data_paths import DATA; import sys; sys.exit(0 if all((DATA / p).is_file() for p in ("indexes/runs.jsonl", "indexes/l3_neighbors.jsonl", "indexes/agronomic_evidence.jsonl", "pics/star.png")) else 1)' ); then
  echo "Install the private data pack first: python3 gui_demo_AGL/bundle.py install /path/to/fairy-agl-data-v1.zip" >&2
  exit 1
fi
if [[ -z "${DEEPSEEK_API_KEY:-}" && -t 0 ]]; then
  read -r -s -p 'DeepSeek API key (press Enter to browse without one): ' DEEPSEEK_API_KEY || true
  printf '\n' >&2
fi
export DEEPSEEK_API_KEY PYTHONDONTWRITEBYTECODE=1
exec "$agl_python" -B "$agl_dir/serve.py" "$@"
