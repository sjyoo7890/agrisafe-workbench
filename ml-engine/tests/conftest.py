"""ML Engine pytest 설정."""
import sys
from pathlib import Path

import pytest

# ml-engine을 Python path에 추가
ML_ENGINE_ROOT = str(Path(__file__).parent.parent)
if ML_ENGINE_ROOT not in sys.path:
    sys.path.insert(0, ML_ENGINE_ROOT)
