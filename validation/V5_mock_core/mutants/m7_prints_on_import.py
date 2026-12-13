"""Mutant 7: prints on import and writes a log file (side effects)."""
from mutants._base import *  # noqa: F401,F403
print("loading model ...")
open("core.log", "w").write("started")
