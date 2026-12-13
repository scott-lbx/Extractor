"""12.2-1 import has no side effects; section 1 principles (no GUI, no files, no output)."""
import os
import subprocess
import sys
import tempfile

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))


@pytest.mark.spec("12.2-1")
def test_import_has_no_output_files_or_gui(core_name):
    with tempfile.TemporaryDirectory() as d:
        code = ("import sys, time; t=time.perf_counter(); import %s as c; dt=time.perf_counter()-t; "
                "bad=[m for m in ('open3d.visualization','matplotlib.pyplot','tkinter','PyQt5','torch.cuda') if m in sys.modules]; "
                "sys.stderr.write('BAD=%%r DT=%%.3f' %% (bad, dt))" % core_name)
        env = dict(os.environ, PYTHONPATH=os.pathsep.join([os.path.dirname(HERE), os.environ.get("PYTHONPATH", "")]))
        r = subprocess.run([sys.executable, "-c", code], cwd=d, env=env, capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, r.stderr
        assert r.stdout == "", "import printed to stdout: %r" % r.stdout[:200]
        assert r.stderr.startswith("BAD=[]"), "GUI modules loaded on import: %s" % r.stderr
        assert os.listdir(d) == [], "import created files: %s" % os.listdir(d)
