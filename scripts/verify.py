"""Run the offline delivery checks from the repository root."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    for command in (
        [sys.executable, "-m", "pytest", "-q"],
        [sys.executable, "-m", "pip", "check"],
        [sys.executable, "eval_demo.py"],
        [sys.executable, "eval_answers.py", "--output", "output/evaluation/ci-keyword.json"],

        [sys.executable, "eval_retrieval.py", "--repeats", "1", "--warmup", "0"],
=======
        [sys.executable, "eval_retrieval.py", "--search-mode", "keyword",
         "--output", "output/evaluation/ci-keyword-retrieval.json"],
        [sys.executable, "eval_retrieval.py", "--search-mode", "bm25",
         "--output", "output/evaluation/ci-bm25-retrieval.json"],
>>>>>>> 62d770ce85f0cf226365f08b29155879e07111f2
        ["node", "--check", "web/app.js"],
        ["git", "diff", "--check"],
    ):
        print("Running:", " ".join(command), flush=True)
        result = subprocess.run(command, cwd=ROOT, check=False)
        if result.returncode:
            return result.returncode
    oversized = [str(path.relative_to(ROOT)) for pattern in ("*.py", "web/*.js")
                 for path in ROOT.glob(pattern)
                 if len(path.read_text(encoding="utf-8").splitlines()) > 300]
    if oversized:
        print("Files exceed 300 lines:", ", ".join(oversized))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
