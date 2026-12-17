import argparse,json
from pathlib import Path
from m6_engine.generator import generate_n1
ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument("command",choices=["generate-n1"])
a=p.parse_args()
cfg=ROOT/"config/m6_n1_profile.json"
data=json.loads(cfg.read_text(encoding="utf-8"))
report=generate_n1(ROOT/data["source_w"],cfg,ROOT/"outputs/candidate/M6_N1_candidate.mid")
(ROOT/"reports/M6_N1_latest_candidate_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({k:v for k,v in report.items() if k!="event_audit"},ensure_ascii=False,indent=2))
