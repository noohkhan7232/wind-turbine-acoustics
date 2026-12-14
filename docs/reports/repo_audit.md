# Repository audit

Audited checkout: a8bb3ff. [Measured inventory and link findings](../../outputs/phase_1/repo_audit.json).
Inventory scope: Git-tracked Python files under src, scripts and deployment, and test_*.py under tests.
Physical LOC includes comments and blank lines. Collection used the pinned Linux dev image.
This is a source and local test audit, not evidence of live deployment or benchmark accuracy.

| Measure | Observed |
|---|---:|
| production python files | 101 |
| production physical loc | 65,863 |
| test files | 68 |
| test physical loc | 51,594 |
| baseline collected | 8,400 |

| Claim | Audit finding | Evidence |
|---|---|---|
| Historical statistics exclude five capability layers, stating they are not present as source | The current snapshot contains implementations and tests for those layers. This does not establish external provider integrations. | README §19 and closing text; week12_phase5_release/repository_statistics.md §1; src/fleet/fleet_digital_twin.py, src/predictive/health_index.py, src/agent/decision_copilot_agent.py, src/knowledge/vector_search_engine.py, src/workflow/workflow_engine.py and corresponding tests. |
| Quick start labels the full suite as 1,503 tests | That count is historical, not the current full-suite count. | docs/week 12/week12_phase2/quick_start.md and baseline pytest collection above. |
| Statistics list no pinned dependency manifest and describe a framework-agnostic suite | The current checkout has three requirements files, and tests exercise Torch, ONNX and audio processing. | requirements-api.txt, requirements.txt, requirements-dev.txt; tests/test_base_model.py and tests/test_preprocessing.py. |
| Statistics say Git history is not initialized | Git resolves the audited commit and the checkout was clean. | git rev-parse --short HEAD and git status --porcelain. |
| README says tests mirror modules one-to-one | The source and test file counts differ and some suites are nested. | Tracked inventory above and tests/week11_phase5_tests/test_metrics_engine.py. |
| README quick command names tests/test_metrics_engine.py | That path does not exist; its tracked path is tests/week11_phase5_tests/test_metrics_engine.py. | git ls-files '*metrics_engine*'. |
| README deployment summary describes ten manifests and durable storage | The audited tree has nine Kubernetes templates and the API deployment has no PVC. | git ls-files 'deployment/kubernetes/*.yaml'; deployment/kubernetes/deployment.yaml. |
| Architecture, lineage, deployment and SLO figures appear in README | The referenced assets are missing and their captions say placeholder. | README lines 237–327; inline-link audit below. |

The link scan covers simple inline Markdown relative targets in README.md and tracked Markdown under docs/. It excludes external URLs, anchors and reference-style links. Every missing target found by that scan is listed below.

| File | Line | Missing relative target |
|---|---:|---|
| README.md | 237 | docs/figures/architecture_overview.png |
| README.md | 285 | docs/figures/mlops_lineage.png |
| README.md | 312 | docs/figures/deployment_topology.png |
| README.md | 326 | docs/figures/observability_slo.png |
| docs/Week 4/Week4_Reports/week4_research_report.md | 30 | ../figures/recommended_model_dashboard.png |
| docs/Week 4/Week4_Reports/week4_research_report.md | 156 | ../figures/model_f1_comparison.png |
| docs/Week 4/Week4_Reports/week4_research_report.md | 161 | ../figures/model_accuracy_comparison.png |
| docs/Week 4/Week4_Reports/week4_research_report.md | 176 | ../figures/model_latency_comparison.png |
| docs/Week 4/Week4_Reports/week4_research_report.md | 183 | ../figures/model_parameter_comparison.png |
| docs/Week 4/Week4_Reports/week4_research_report.md | 190 | ../figures/model_memory_comparison.png |
| docs/Week 4/Week4_Reports/week4_research_report.md | 200 | ../figures/model_radar_chart.png |
| docs/Week 4/Week4_Reports/week4_research_report.md | 210 | ../figures/model_ranking_summary.png |
| docs/week 12/week12_phase2/architecture_overview.md | 19 | figures/architecture_overview.png |
| docs/week 12/week12_phase2/architecture_overview.md | 116 | figures/deployment_topology.png |
| docs/week 12/week12_phase2/github_readme.md | 64 | docs/figures/architecture_overview.png |
| docs/week 12/week12_phase2/github_readme.md | 176 | docs/figures/operations_dashboard.png |
| docs/week 12/week12_phase2/github_readme.md | 179 | docs/figures/readiness_report.png |
| docs/week 12/week12_phase2/project_showcase.md | 43 | docs/figures/architecture_overview.png |
