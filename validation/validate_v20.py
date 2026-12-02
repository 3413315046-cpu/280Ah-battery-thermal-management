from pathlib import Path
import subprocess
import sys
import json
import time

ROOT = Path(__file__).resolve().parents[1]
checks = [
    ("v20目标CAD 192状态与闭环MPC测试", [sys.executable, "-m", "unittest", "tests.test_v20_cad192", "-v"]),
    ("Stage19.3证据门禁测试", [sys.executable, str(ROOT / "tests" / "test_stage19_3.py")]),
    ("v17六工况三策略48小时回归", [sys.executable, str(ROOT / "validation" / "validate_v17.py")]),
]
records = []
for label, command in checks:
    start = time.time()
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    record = {
        "test": label,
        "status": "PASS" if result.returncode == 0 else "FAIL",
        "return_code": result.returncode,
        "elapsed_seconds": round(time.time() - start, 2),
        "stdout_tail": result.stdout[-4000:],
        "stderr_tail": result.stderr[-1200:],
    }
    records.append(record)
    print(f"[{record['status']}] {label} ({record['elapsed_seconds']} s)")
    if result.returncode:
        print(result.stdout[-2000:])
        print(result.stderr[-2000:])
report = {
    "version": "v20",
    "overall": "PASS" if all(x["status"] == "PASS" for x in records) else "FAIL",
    "scope": "software QA and v17 reduced-order regression; not target-cabinet physical accuracy acceptance",
    "checks": records,
}
(ROOT / "validation" / "v20_validation_report.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("OVERALL:", report["overall"])
if report["overall"] != "PASS":
    raise SystemExit(1)
