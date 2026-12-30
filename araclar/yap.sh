#!/bin/sh
# Cozumu Blender'dan gecirip denetler: sh araclar/yap.sh doner
B="/c/Program Files/Blender Foundation/Blender 5.3/blender.exe"
"$B" -b --factory-startup --python-exit-code 1 --python blender/yaz.py -- "$@" 2>&1 | grep -E "YAZILDI|Error"
python araclar/denetim.py "$@"
