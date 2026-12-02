from pathlib import Path
import subprocess, sys, json, time
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
checks = [
    ("v20.1部署路径与三策略指标测试", [sys.executable, "-m", "unittest", "tests.test_v20_1_hotfix", "-v"]),
    ("v20目标CAD 192状态软件测试", [sys.executable, "-m", "unittest", "tests.test_v20_cad192", "-v"]),
    ("Stage19.3证据门禁测试", [sys.executable, str(ROOT/"tests"/"test_stage19_3.py")]),
    ("v17六工况三策略48小时回归", [sys.executable, str(ROOT/"validation"/"validate_v17.py")]),
]
records=[]
for label, command in checks:
    t=time.time()
    p=subprocess.run(command,cwd=ROOT,capture_output=True,text=True)
    rec={"test":label,"status":"PASS" if p.returncode==0 else "FAIL",
         "return_code":p.returncode,"elapsed_s":round(time.time()-t,2),
         "stdout_tail":p.stdout[-3000:],"stderr_tail":p.stderr[-1200:]}
    records.append(rec)
    print(f"[{rec['status']}] {label} ({rec['elapsed_s']} s)")
    if p.returncode:
        print(p.stdout[-2000:]); print(p.stderr[-2000:])

report={"version":"v20.1","overall":"PASS" if all(x["status"]=="PASS" for x in records) else "FAIL",
        "scope":"deployment path fix, reduced-order default comparison, CAD192 software QA and existing regression",
        "checks":records}
(ROOT/"validation"/"v20_1_validation_report.json").write_text(
    json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
if report["overall"]!="PASS": raise SystemExit(1)
