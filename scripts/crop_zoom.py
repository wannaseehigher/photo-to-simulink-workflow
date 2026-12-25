#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""crop_zoom.py — 定向裁切放大工具（photo-to-simulink-workflow 阶段2闭环一专用）

用途：Reviewer 指出问题区域后，把原图对应区域裁切并放大，供 Investigator 定向重读，
     替代"重看整图"。这是论文 o4-mini 94.5% 准确率的关键行为。

用法：
  python crop_zoom.py <image> --region x,y,w,h [--unit frac|px] [--scale 3]
                      [--margin 0.05] [--out out.png]
  python crop_zoom.py <image> --grid [n]        # 生成带坐标刻度的网格标注图

参数：
  --region  裁切区域 x,y,w,h（逗号分隔，无空格）
  --unit    frac = 0~1 相对坐标（默认，与分辨率无关，推荐 VLM 用这个）
            px   = 像素坐标
  --scale   放大倍数，默认 3，LANCZOS 插值
  --margin  区域四周额外外扩比例（相对区域尺寸，默认 0.05，防止切掉边缘）
  --out     输出路径，默认与原图同目录：<stem>_zoom.png
  --grid n  不裁切，改为生成覆盖原图的 n×n 坐标网格标注图（默认 10），
            供先读网格、再精确定位 region 的两步定位法。

退出码：0 成功；2 参数错误；3 缺依赖。
"""
import sys
import argparse
from pathlib import Path

def die(code, msg):
    print(f"[crop_zoom] 错误: {msg}", file=sys.stderr)
    sys.exit(code)

def main():
    # Windows 控制台中文输出保护
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    ap = argparse.ArgumentParser(add_help=True, description="定向裁切放大（闭环一专用工具）")
    ap.add_argument("image", help="原图路径")
    ap.add_argument("--region", help="裁切区域 x,y,w,h")
    ap.add_argument("--unit", choices=["frac", "px"], default="frac")
    ap.add_argument("--scale", type=float, default=3.0)
    ap.add_argument("--margin", type=float, default=0.05)
    ap.add_argument("--out", help="输出路径")
    ap.add_argument("--grid", type=int, nargs="?", const=10, default=None,
                    help="生成 n×n 坐标网格标注图（不给 --region 时用）")
    args = ap.parse_args()

    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        die(3, "缺少 Pillow。安装: pip install pillow\n"
               "或使用专用 venv: D:\\instal\\venvs\\simulink-skill-tools\\Scripts\\python.exe")

    src = Path(args.image)
    if not src.is_file():
        die(2, f"找不到图片: {src}")
    try:
        img = Image.open(src).convert("RGB")
    except Exception as e:
        die(2, f"无法打开图片: {e}")
    W, H = img.size

    # ---- 网格标注模式 ----
    if args.grid is not None:
        n = max(2, args.grid)
        g = img.copy()
        d = ImageDraw.Draw(g)
        try:
            font = ImageFont.truetype("arial.ttf", max(14, min(W, H) // 40))
        except Exception:
            font = ImageFont.load_default()
        for i in range(1, n):
            x = W * i // n; y = H * i // n
            d.line([(x, 0), (x, H)], fill=(255, 80, 80), width=1)
            d.line([(0, y), (W, y)], fill=(255, 80, 80), width=1)
            d.text((x + 3, 3), f"{i/n:.1f}", fill=(255, 255, 0), font=font)
            d.text((3, y + 3), f"{i/n:.1f}", fill=(255, 255, 0), font=font)
        out = Path(args.out) if args.out else src.with_name(f"{src.stem}_grid.png")
        g.save(out)
        print(f"[grid] n={n}  原图 {W}x{H}  输出: {out}")
        print("用法提示: 先看网格图估出问题区域的相对坐标, 再用 --unit frac --region x,y,w,h 裁切放大")
        return

    # ---- 裁切放大模式 ----
    if not args.region:
        die(2, "必须提供 --region x,y,w,h, 或用 --grid 生成定位网格")
    parts = [p.strip() for p in args.region.split(",")]
    if len(parts) != 4:
        die(2, "--region 需要 4 个值: x,y,w,h")
    try:
        x, y, w, h = (float(p) for p in parts)
    except ValueError:
        die(2, "--region 的 4 个值必须是数字")

    if args.unit == "frac":
        if not all(0 <= v <= 1.0 for v in (x, y, w, h)):
            die(2, "unit=frac 时所有值必须在 0~1 之间（右/下边界可以用 >1 表示到图边缘）")
        px, py = x * W, y * H
        pw, ph = w * W, h * H
    else:
        px, py, pw, ph = x, y, w, h

    # 外扩 margin 并裁剪到图边界
    mx, my = pw * args.margin, ph * args.margin
    l = max(0, int(px - mx)); t = max(0, int(py - my))
    r = min(W, int(px + pw + mx)); b = min(H, int(py + ph + my))
    if r - l < 2 or b - t < 2:
        die(2, f"裁切区域太小或超出图外: 原图 {W}x{H}, region={px},{py},{pw},{ph}")

    crop = img.crop((l, t, r, b))
    sw, sh = crop.size
    if args.scale != 1.0:
        crop = crop.resize((max(1, int(sw * args.scale)), max(1, int(sh * args.scale))),
                           Image.LANCZOS)
    out = Path(args.out) if args.out else src.with_name(f"{src.stem}_zoom.png")
    crop.save(out)
    print(f"[zoom] 原图 {W}x{H}  区域(px) l={l} t={t} r={r} b={b}  "
          f"裁切 {sw}x{sh} -> 放大 {crop.size[0]}x{crop.size[1]} (x{args.scale:g})")
    print(f"输出: {out}")

if __name__ == "__main__":
    main()
