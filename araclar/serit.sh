#!/bin/sh
# sh araclar/serit.sh <numara> <bakis> an an an ...  -> indirilen/serit_<numara>.jpg
n=$1; v=$2; shift 2
node araclar/cek.mjs $n $v indirilen/s_${n}_ "$@" && python - $n "$@" <<'P'
import sys, cv2, numpy as np
n, *t = sys.argv[1:]
a = [cv2.resize(cv2.imread(f'indirilen/s_{n}_{x}.png'), (800, 500), interpolation=cv2.INTER_AREA) for x in t]
[cv2.putText(q, x, (10, 30), 0, .9, (0, 255, 255), 2) for q, x in zip(a, t)]
a += [a[0] * 0] * (len(a) % 2)
cv2.imwrite(f'indirilen/serit_{n}.jpg', np.vstack([np.hstack(a[i:i + 2]) for i in range(0, len(a), 2)]), [1, 90])
P
