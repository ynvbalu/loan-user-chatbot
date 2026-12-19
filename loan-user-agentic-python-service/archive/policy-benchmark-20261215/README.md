# Historical benchmark scripts

These four scripts document the December 15 policy experiment. The [evaluation plan](../../../docs/WEEK2_EVALUATION_PLAN.md) records its results. The 15-question sample is separate from the planned 30-case comparison.

| Script | Historical purpose |
| --- | --- |
| `runner.py` | Compare four retrieval modes on a frozen question set. |
| `fixed-v6.py` | Check the v6 prompt on previously selected evidence. |
| `report.py` | Build a CSV and HTML report from saved rows and a local layout. |
| `preview_reports.py` | Serve a fixed set of local report files on loopback. |

Run inputs, provider outputs, reports, local layout files and credentials are excluded. These scripts change process settings or read and write experiment files. They reject imports, execution in this tracked directory and optimized Python runs that skip assertions. The original experiment used the service's ignored `var/policy-benchmark-20261215/` directory. The experiment logic and historical checks remain unchanged after the archive guard.

Use the maintained evaluation modules for new work. Do not copy private inputs into this directory. Reproducing a historical run requires its original inputs, compatible code and settings. Live calls require separate approval.
