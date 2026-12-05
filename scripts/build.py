#!/usr/bin/env python3
"""一条命令：spec.json -> 多种子并行排布 -> 选交叉最少的 -> 出图 + 报告。
用法：
  python3 build.py spec.json out_dir                 # 完整：12 个种子高温退火，再低温打磨
  python3 build.py spec.json out_dir --quick         # 快速预览（6 个种子、步数减半）
  python3 build.py spec.json out_dir --render-only out_dir/pos.json   # 只重画（改颜色/字/图例时用，不重新排布）
  python3 build.py spec.json out_dir --init out_dir/pos.json --polish-only   # 加了几个球后，从旧坐标低温微调
"""
import argparse, json, os, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mm_common import load_spec
from layout import Model, job, quality
from render import render


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec"); ap.add_argument("out")
    ap.add_argument("--seeds", type=int); ap.add_argument("--iters", type=int); ap.add_argument("--t0", type=float, default=2500.0)
    ap.add_argument("--quick", action="store_true"); ap.add_argument("--workers", type=int)
    ap.add_argument("--render-only"); ap.add_argument("--init"); ap.add_argument("--polish-only", action="store_true")
    a = ap.parse_args()
    sp = load_spec(a.spec); os.makedirs(a.out, exist_ok=True)
    n = len(sp["nodes"])
    print(f"读到 {n} 个球、{len(sp['links'])} 条线")
    pos_path = os.path.join(a.out, "pos.json")
    if a.render_only:
        pos = json.load(open(a.render_only, encoding="utf-8"))
        miss = [k for k in (x["id"] for x in sp["nodes"]) if k not in pos]
        if miss: sys.exit(f"坐标文件里缺这些球：{miss}。请去掉 --render-only，用 --init 让它们入位。")
    else:
        workers = a.workers or os.cpu_count() or 4
        seeds = a.seeds or min(workers, 12)
        iters = a.iters or max(80000, 6500 * n)
        if a.quick: seeds, iters = min(seeds, 6), max(60000, 3500 * n)
        init = json.load(open(a.init, encoding="utf-8")) if a.init else None
        results = []
        t0 = time.time()
        if a.polish_only:
            jobs = [(sp, s, 150.0, max(60000, 2000 * n), init) for s in range(1, 5)]
        else:
            jobs = [(sp, s, a.t0, iters, init) for s in range(1, seeds + 1)]
        print(f"排布：{len(jobs)} 个种子并行，每个 {jobs[0][3]} 步（球多时要几分钟，别中断）")
        with ProcessPoolExecutor(max_workers=workers) as ex:
            futs = [ex.submit(job, j) for j in jobs]
            for f in as_completed(futs):
                pos, rep, cost, seed = f.result(); results.append((quality(rep, cost), pos, rep, seed))
                print(f"  种子 {seed}: 交叉 {len(rep['crossings'])} 线穿球 {len(rep['through'])} 挤 {len(rep['overlap'])}  ({time.time() - t0:.0f}s)")
        results.sort(key=lambda z: z[0])
        best = results[0]
        if not a.polish_only and not a.quick:  # 用最好的一个再低温打磨一轮
            print("打磨：从最好的一个出发，低温再跑 4 个种子")
            with ProcessPoolExecutor(max_workers=workers) as ex:
                futs = [ex.submit(job, (sp, 100 + s, 120.0, max(60000, 2000 * n), best[1])) for s in range(4)]
                for f in as_completed(futs):
                    pos, rep, cost, seed = f.result(); results.append((quality(rep, cost), pos, rep, seed))
            results.sort(key=lambda z: z[0]); best = results[0]
        _, pos, rep, seed = best
        json.dump(pos, open(pos_path, "w"), ensure_ascii=False, indent=1)
        json.dump(rep, open(os.path.join(a.out, "layout_report.json"), "w"), ensure_ascii=False, indent=1)
        print(f"选定种子 {seed}：交叉 {len(rep['crossings'])}，线穿球 {len(rep['through'])}，球挤 {len(rep['overlap'])}")
        for c in rep["crossings"]: print("   交叉：", " - ".join(c[:2]), " × ", " - ".join(c[2:]))
        for h in rep["through"]: print("   线穿球：", h)
    out_png = os.path.join(a.out, "map.png")
    r = render(sp, pos, out_png)
    print(f"已出图 {out_png}  尺寸 {r['size'][0]}×{r['size'][1]}")
    if r["tight_labels"]: print("  这些字离线/球很近，请放大检查：", [t for t, _ in r["tight_labels"]])
    if r["missing_glyphs"]: print("  ⚠ 字体里缺这些字，图上会显示成方块，请换字或换字体：", "".join(r["missing_glyphs"]))
    json.dump(r, open(os.path.join(a.out, "render_report.json"), "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
