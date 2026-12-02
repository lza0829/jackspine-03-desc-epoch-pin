"""pytest 根配置：保证从任意 cwd 收集时都能 import 到 backend/app。

各用例的数据库隔离由 tests/世代支持.py 的 monkeypatch 与
tests/test_插脊枚举.py 自带的临时 数据目录 负责。
"""
import sys
from pathlib import Path

后端根 = Path(__file__).resolve().parent
if str(后端根) not in sys.path:
    sys.path.insert(0, str(后端根))
