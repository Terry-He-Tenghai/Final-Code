#!/bin/bash
set -e
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:/Library/Frameworks/Python.framework/Versions/3.12/bin:$PATH"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONUTF8=1
for dir in /opt/homebrew /usr/local; do
 if [[ -f "$dir/lib/liblsl.dylib" ]]; then export PYLSL_LIB="$dir/lib/liblsl.dylib"; break; fi
done
py="$PWD/.mac312/bin/python"
open SomnoSync-M7-ATR-Live-Workspace/backEnd/protocol_data
