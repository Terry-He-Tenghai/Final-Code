#!/bin/bash
set -e
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:/Library/Frameworks/Python.framework/Versions/3.12/bin:$PATH"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONUTF8=1
for dir in /opt/homebrew /usr/local; do
 if [[ -f "$dir/lib/liblsl.dylib" ]]; then export PYLSL_LIB="$dir/lib/liblsl.dylib"; break; fi
done
py="$PWD/.mac312/bin/python"
python3.12 -m venv .mac312
"$py" -m pip install -U pip
"$py" -m pip install -r requirements-mac.txt
export PYTHONPATH="$PWD/SomnoSync-M7-ATR-Live-Workspace/backEnd"
"$py" -c 'from sleep_protocol.aux_online import check_online_environment; print(check_online_environment())'
"$py" check_four.py

