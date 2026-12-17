"""Instagram + Facebook scraping, filtering and sentiment pipeline."""

import ctypes
import os
import sys

# Anaconda and torch each ship the same maths library (libiomp5md.dll). With
# both loaded, Python crashes ("OMP: Error #15") when pictures are read.
# Loading Anaconda's copy first makes every package share it.
_OPENMP = os.path.join(sys.prefix, "Library", "bin", "libiomp5md.dll")

if sys.platform == "win32" and os.path.exists(_OPENMP):
    ctypes.WinDLL(_OPENMP)
