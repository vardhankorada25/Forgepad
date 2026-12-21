#!/bin/sh
set -eu
cd "$(dirname "$0")"
command -v git
command -v ollama
python3 -c 'import sqlite3,sys; assert sys.version_info >= (3,11)'
if ! ollama show qwen2.5-coder:1.5b >/dev/null 2>&1; then
  if [ "${1:-}" = "--offline" ]; then echo 'Local model required'; exit 1; fi
  printf 'Download qwen2.5-coder:1.5b (986 MB)? Type yes: '
  read -r answer
  [ "$answer" = yes ] || exit 1
  ollama pull qwen2.5-coder:1.5b
fi
python3 independence.py
