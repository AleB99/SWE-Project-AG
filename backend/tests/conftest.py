import atexit
import os
import shutil
import tempfile
from pathlib import Path

# Point the app at a throwaway database before it is imported,
# so running the tests never touches the real liveqa.db.
_tmp_dir = tempfile.mkdtemp(prefix="liveqa-tests-")
os.environ["LIVEQA_DB_PATH"] = str(Path(_tmp_dir) / "test.db")
atexit.register(shutil.rmtree, _tmp_dir, ignore_errors=True)
