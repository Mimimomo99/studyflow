"""Create a source-only ZIP from the audited Git publication candidate."""

import hashlib
import sys
import zipfile
from datetime import datetime

from check_release import ROOT, candidate_paths
from check_release import main as audit


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if audit():
        return 1
    destination = (
        ROOT / "data/releases" / f"StudyFlow-0.4.0-source-{datetime.now():%Y%m%d-%H%M%S}.zip"
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    manifest = []
    with zipfile.ZipFile(destination, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in candidate_paths():
            file = ROOT / name
            if file.is_file():
                content = file.read_bytes()
                archive.writestr("StudyFlow/" + name, content)
                manifest.append(hashlib.sha256(content).hexdigest() + "  " + name)
        archive.writestr("StudyFlow/SOURCE_MANIFEST.sha256", "\n".join(manifest) + "\n")
    print(f"源码发布包已生成：{destination}")
    print("包含源码、文档和校验清单，不包含 API Key、学习数据与依赖目录。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
