# layered-mindmap

把杂乱的笔记整理成「从地基往上长」的二维分层关系图：球 + 线 + 线上的解释，线尽量零交叉，字自动避开线，中文不乱码。

![demo](examples/demo.png)
![demo-ring](examples/demo_ring.png)

## 安装（Claude Code）
```bash
# 复制到你的 skills 目录
cp -R layered-mindmap ~/.claude/skills/layered-mindmap
pip install pillow
```
然后对 Claude 说「把这些笔记整理成分层关系图」，或直接用脚本：

```bash
python3 scripts/build.py examples/demo.json out --quick    # 先看看
python3 scripts/build.py examples/demo.json out            # 完整版
```

## 依赖和已验证情况
- 需要 Python 3.9+ 和 Pillow。没有别的依赖。
- 只在 macOS（Python 3.13、Pillow 11、Hiragino 字体）上测试过。
- Windows / Linux 的中文字体路径是按常见位置写的，**没验证**；找不到字体时设置环境变量 `FONT=/路径/某个中文字体.ttc`。
- 示例里用 20 个球的小图跑过；40+ 个球的大图在 14 核 Mac 上完整排布约 5–8 分钟，核数少会更久（可先用 `--quick`）。

## 目录
- `SKILL.md`：给 Claude 看的工作流程
- `scripts/`：`build.py`（入口）、`layout.py`（退火排布）、`render.py`（出图）、`mm_common.py`（读 spec、找字体）
- `references/`：`spec-format.md`（JSON 格式）、`workflow.md`（抽取、质检、补充框架、敏感材料）
- `examples/`：`demo.json`（分层）、`demo_ring.json`（环形主干）和对应的 png
