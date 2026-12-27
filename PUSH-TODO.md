# 待推送（本地已提交，远端未同步）

云端环境没有 GitHub 凭据：`git push` 报 `could not read Username`，`gh auth status` 未登录。
本轮改动已在本地提交，提交哈希见下，需要在一台已登录的机器上执行 `git push`，
或经 GitHub OAuth 连接器（`push_files`）逐批推送。

本地提交：
- `df8c212` 几何引擎跑通：stage.py 刚体图形、repro 结构等价、三个静默渲染错误

未同步的文件：
- `tools/stage.py`、`tools/perform.py`、`tools/stage_probe.py`、`tools/mine_moves.py`
- `tools/repro.py`、`tools/chart_builder.py`
- `docs/04-reference/31-line-geometry.md`、`docs/06-qc/05-silent-render-failures.md`
- `SKILL.md`（R18–R20）、`docs/00-map.md`、`docs/00-learning-log.md`

小文件（`stage_probe.py`、`31-line-geometry.md`）会先经连接器推上去；
其余大文件（chart_builder.py 29KB、learning-log 50KB）在凭据恢复后一次性 `git push` 最稳。
