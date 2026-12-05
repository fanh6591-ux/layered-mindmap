# spec.json 格式

整张图是一个 JSON。必填：`nodes`、`links`。其余有默认值。

## 顶层
| 字段 | 含义 | 默认 |
|---|---|---|
| `title` | 图标题 | 分层思维导图 |
| `footer` | 右下角小字 | 无 |
| `base` | 地基：`{"title": "...", "subtitle": "...", "name": "地基"}` | 不画地基 |
| `base_kids` | 从地基直接长出来的球（id 列表，通常是核心） | [] |
| `base_labels` | 地基到这些球的竖线上的字 `{"id": "字"}` | {} |
| `bands` | 左侧层名和底纹 `[{"name": "核心", "rows": [1, 1]}, {"name": "问题", "rows": [2, 3]}]`。环形主干图通常不写，层的概念不再适用 | 无 |
| `categories` | 类别颜色 `{"root": {"fill": "#2c4696", "line": "#182860", "text": "#fff", "big": true, "legend": "图例文字"}}` | 见下 |
| `link_sources` | 线来源 `{"c": {"color": "#282c38", "legend": "A 导致 B"}}` | c/m/x 三种 |
| `badges` | 球右上角的小徽章 `{"管": {"color": "#46609a", "legend": "管理者"}}` | {} |
| `ring` | 恶性循环的线 `[["a","b"],["b","c"],["c","a"]]`，排布时让这几条线尽量短、围成圈 | [] |
| `ring_circle` | **环形主干**：`{"nodes": [按循环顺序的 id], "center": [x, y], "radius": 520, "start": 270, "clockwise": true, "keep_clear": true}`。这几个球被固定在一个圆上（`start` 是第一个球的角度，270＝正下方；`clockwise` 为 true 时顺时针排）；`ring` 没写就自动取相邻两个；`keep_clear` 让圆里面留空，别的球不会掉进去。写了它，这几个球不用再写 `row` | 无 |
| `avoid` | 禁区 `[{"center": [x, y], "radius": r}]`，别的球不会放进去 | [] |
| `legend_extra` | 额外图例 `[{"type": "line/dot/badge", "color": "#7a4cbe", "text": "..."}]` | [] |
| `width` / `rowh` / `row0` / `row_slack` | 画布宽、层高、地基 y、层内上下浮动范围 | 自动 / 330 / 2800 / 100 |
| `font` | 字体文件路径（也可用环境变量 `FONT`） | 自动找 |

类别颜色：`root`（深蓝大球）和 `top`（金色）有默认；别的类别名随便起，没写颜色就按顺序用内置调色板。`big: true` 的类别画成大球、字号更大。

## nodes
```json
{"id": "tuoyan", "title": "拖延", "cat": "sym", "row": 2, "note": "一直在准备", "badge": "硬"}
```
| 字段 | 含义 |
|---|---|
| `id` | 唯一，线里引用它 |
| `title` 或 `lines` | 球上的字。`lines` 手动分行（每行 ≤4 字最好）；只给 `title` 会自动拆成两行 |
| `cat` | 类别名，决定颜色 |
| `row` | 第几层（0 是地基，越大越高，可以是小数） |
| `float` | `[最低层, 最高层]`，代替 `row`：这个球在这个范围里浮动，自动靠近它连着的球（适合只服务某一个问题的方法） |
| `note` | 球下一行小字（≤10 字） |
| `r` | 半径，不写会按字数自动算 |
| `xr` | `[x最小, x最大]`，限制横向位置（想让某球在左/右时用） |
| `badge` | `badges` 里的一个键 |
| `fix` | `[x, y]`：固定坐标，排布时不动（y 是绝对值：`row0 - rowh * 层数`）。一般用 `ring_circle`，不用手写 |

## links
```json
{"from": "a", "to": "b", "kind": ">", "label": "回到拖延", "src": "c"}
```
- `kind`：`>` 箭头（默认）、`<>` 双向、`""` 无箭头、`..` 虚线。
- `src`：来源，决定颜色和图例。`c` 成因、`m` 方法、`x` 外部补充，也可在 `link_sources` 里自定义。
- `label`：线上的解释，建议 ≤4–6 字。
- 线的粗细：在 `link_sources` 里给这个来源写 `"width": 2.2`，这类线就按倍数加粗，箭头也跟着变大（主循环常用）。
- `soft: true`：这条线允许被别的线穿过（交叉代价低），一般不用。

## 输出
`build.py` 的输出目录里：`map.png`、`pos.json`（每个球的坐标）、`layout_report.json`（`crossings` / `through` / `overlap`）、`render_report.json`（`tight_labels` / `missing_glyphs`）。
