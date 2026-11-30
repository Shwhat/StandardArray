#!/bin/sh
set -eu
root=/opt/freecad/usr
# The PLM launcher passes -E for the standalone Windows runtime. This wrapper
# supplies its own fixed environment for the bundled Linux interpreter.
if [ "${1:-}" = "-E" ]; then shift; fi
export PYTHONHOME="$root"
export PYTHONPATH="$root/lib"
export PATH_TO_FREECAD_LIBDIR="$root/lib"
export LD_LIBRARY_PATH="$root/lib"
export QT_QPA_PLATFORM=offscreen
exec "$root/bin/python" "$@"
