import os
import sys
import tempfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

_TEST_STATE_DIR = Path(tempfile.mkdtemp(prefix="ai-rxos-literature-tests-"))
os.environ["ENVIRONMENT"] = "test"
os.environ.setdefault("LITERATURE_JOB_STORE_PATH", str(_TEST_STATE_DIR / "ingestion_jobs.json"))
os.environ.setdefault("OKF_WIKI_DIR", str(_TEST_STATE_DIR / "wiki-root"))
