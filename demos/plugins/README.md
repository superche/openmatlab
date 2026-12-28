# Plugin architecture demos

Four minimal, **stdlib-first** stubs that informed the locked
**VS Code–style** plugin contract.

**Normative contract:** [`docs/design/PLUGIN-CONTRACT.md`](../../docs/design/PLUGIN-CONTRACT.md)  
**Milestone:** [`docs/milestones/M-plugins.md`](../../docs/milestones/M-plugins.md)  
**Historical comparison:** [`docs/design/PLUGIN-OPTIONS.md`](../../docs/design/PLUGIN-OPTIONS.md)

| Dir | Option | Role under contract |
|-----|--------|---------------------|
| `option-a/` | Entry points (`importlib.metadata`) | Optional packaging/distribution |
| `option-b/` | Manifest YAML + load path | Default discovery/authoring shape |
| `option-c/` | Host slots + thin adapters | Normative extension surface |
| `option-d/` | Micro-frontend-ish UI | Deferred (web workbench) |

Contract-aligned sample: **`community.signal/`** (criterion P07).
Historical option stubs remain under `option-{a,b,c,d}/`.

## Control examples in this directory

[`option-b/toolboxes/control_tb/commands.py`](option-b/toolboxes/control_tb/commands.py) now builds a continuous-time SISO `tf` object and computes `step` and `feedback` numerically. [`option-d/bundles/control_mfe/__init__.py`](option-d/bundles/control_mfe/__init__.py) still registers `step` as a panel-label string. The option-b sample is a Cut 1 slice (`tf` / `step` / `feedback`), not a full control toolbox: `lsim`, `ss`, discrete time, MIMO, and `bode` are out of this slice. The `signal_tb` `bode` command remains a string stub.

[中文](#本目录里的控制示例).

## 本目录里的控制示例

[`option-b/toolboxes/control_tb/commands.py`](option-b/toolboxes/control_tb/commands.py) 现在构造连续时间 SISO `tf` 对象，并数值计算 `step` 与 `feedback`。[`option-d/bundles/control_mfe/__init__.py`](option-d/bundles/control_mfe/__init__.py) 仍把 `step` 注册为返回面板标签字符串。option-b 示例是第一刀切片（`tf` / `step` / `feedback`），不是完整控制工具箱：`lsim`、`ss`、离散时间、MIMO 与 `bode` 不在本切片内。`signal_tb` 的 `bode` 仍是字符串桩。

[English](#control-examples-in-this-directory).

```bash
cd /workspace/openmatlab
. .venv/bin/activate   # optional; demos need only stdlib (+ PyYAML for B)
python demos/plugins/option-a/run_demo.py
python demos/plugins/option-b/run_demo.py
python demos/plugins/option-c/run_demo.py
python demos/plugins/option-d/run_demo.py
```


## Showcase recording

Screen recording proving **both**:

1. Community package **load + call** (`hamming` via path / `community.signal.demo`)
2. Minimal **desktop panel** contribution (`openmatlab desktop`)

- [`showcase_plugin_host.mp4`](showcase_plugin_host.mp4)

Issues: #367 (toolbox proof), #368 (panel). Epic #349 stays OPEN until user accepts.


## Domain conformance showcase (Epic #371)

Clear large-font terminal recording for the Domain business-conformance gate:

1. Reference-vector pytest suite (`tests/conformance`)
2. `hamming(8)` vs golden (D01)
3. PluginHost `which('hamming')` gate (D04)

- [`showcase_domain_conformance.mp4`](showcase_domain_conformance.mp4)
- Re-record: `bash demos/plugins/record_domain_conformance_showcase.sh`

Epic #371 stays OPEN until user accepts. Milestone: [`M-domain-conformance.md`](../../docs/milestones/M-domain-conformance.md).
