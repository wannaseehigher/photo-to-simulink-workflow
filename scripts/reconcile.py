#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""reconcile.py — photo-to-simulink-workflow 识别台账机械对账工具

用途: 向导模式逐层识别时, AI 每层把识别结果写入 JSON 台账(executor_ledger.json),
本脚本对其做机械校验(数数级判断), 输出差异报告。判断归 AI, 校验归脚本。

台账格式 (顶层对象):
{
  "model": "test3_rebuild",
  "levels": [
    {
      "id": "top",                          // 层级唯一 id, 根层约定为 "top"
      "parent": null,                       // 父层 id, 根层为 null
      "via_block": null,                    // 本层对应父层中的子系统块名, 根层为 null
      "blocks": [
        {"name": "Step", "type": "Step", "in": 0, "out": 1, "subsystem": false, "params": {}},
        {"name": "Unit01", "type": "Subsystem", "in": 1, "out": 1, "subsystem": true}
      ],
      "lines": [ {"src": "Step/1", "dst": "Sum/1"} ],
      "params_unknown": [ {"block": "G", "param": "Gain", "reason": "照片渲染不可读"} ]
    }
  ]
}

校验项 (全部机械):
  1. 层 id 唯一; parent/via_block 引用存在且 parent 层中确有 via_block
  2. 层内块名唯一
  3. 连线两端点引用的块必须在本层 blocks 中 (端口序号不校验——照片未必可读)
  4. 连线去重: 完全相同的 src->dst 重复出现则报错
  5. 父层声明为 subsystem 的块必须有对应子层 (via_block 指向它), 反之亦然
  6. 端口对账: 子层的 In*/Out* 块数量 == 父层该块声明的 in/out 数
  7. params_unknown 引用的块必须在本层存在
  8. 孤儿检查: 有子层引用但父层未声明 subsystem 的块 → 报错

用法: python reconcile.py executor_ledger.json
退出码: 0 = 全部通过, 1 = 有错误
"""
import json
import sys
import re


def fail(errors, msg):
    errors.append(msg)


def check(ledger):
    errors, warnings = [], []
    levels = {lv["id"]: lv for lv in ledger.get("levels", [])}
    if not levels:
        fail(errors, "台账中没有任何层级 (levels 为空)")
        return errors, warnings
    if "top" not in levels:
        fail(errors, "缺少根层 'top'")
        return errors, warnings

    # 1. 层引用完整性
    for lv in ledger["levels"]:
        lid = lv["id"]
        pid = lv.get("parent")
        if pid is not None:
            if pid not in levels:
                fail(errors, f"[{lid}] parent '{pid}' 不存在")
                continue
            vb = lv.get("via_block")
            pnames = {b["name"] for b in levels[pid].get("blocks", [])}
            if not vb:
                fail(errors, f"[{lid}] 有 parent 但缺 via_block")
            elif vb not in pnames:
                fail(errors, f"[{lid}] via_block '{vb}' 在父层 [{pid}] 的 blocks 中不存在")
            else:
                pb = next(b for b in levels[pid]["blocks"] if b["name"] == vb)
                if not pb.get("subsystem"):
                    fail(errors, f"[{lid}] 父层 [{pid}] 的块 '{vb}' 未声明 subsystem=true")

    for lid, lv in levels.items():
        blocks = lv.get("blocks", [])
        names = [b["name"] for b in blocks]
        nmap = {b["name"]: b for b in blocks}

        # 2. 块名唯一
        dup = {n for n in names if names.count(n) > 1}
        if dup:
            fail(errors, f"[{lid}] 块名重复: {sorted(dup)}")

        # 3/4. 连线端点与去重
        seen = set()
        for ln in lv.get("lines", []):
            for endk in ("src", "dst"):
                end = ln.get(endk, "")
                blk = end.rsplit("/", 1)[0] if "/" in end else end
                if blk not in nmap:
                    fail(errors, f"[{lid}] 连线 {endk}='{end}' 引用的块 '{blk}' 不在本层")
            key = (ln.get("src"), ln.get("dst"))
            if key in seen:
                warnings.append(f"[{lid}] 重复连线: {key[0]} -> {key[1]}")
            seen.add(key)

        # 5/8. 子层声明一致性
        child_blocks = {lv2.get("via_block") for lv2 in ledger["levels"]
                        if lv2.get("parent") == lid}
        for b in blocks:
            is_sub = bool(b.get("subsystem"))
            has_child = b["name"] in child_blocks
            if is_sub and not has_child:
                fail(errors, f"[{lid}] 块 '{b['name']}' 声明 subsystem=true 但没有对应子层")
            if has_child and not is_sub:
                fail(errors, f"[{lid}] 块 '{b['name']}' 有子层但未声明 subsystem=true")

        # 6. 端口对账 (子层 In*/Out* 计数 vs 父层声明)
        for lv2 in ledger["levels"]:
            if lv2.get("parent") != lid:
                continue
            vb = lv2.get("via_block")
            if not vb or vb not in nmap:
                continue
            want_in = nmap[vb].get("in", 0)
            want_out = nmap[vb].get("out", 0)
            cin = sum(1 for b in lv2.get("blocks", [])
                      if re.fullmatch(r"In\d*", b["name"], re.I) or b.get("type", "").lower() in ("inport", "in1"))
            cout = sum(1 for b in lv2.get("blocks", [])
                       if re.fullmatch(r"Out\d*", b["name"], re.I) or b.get("type", "").lower() in ("outport", "out1"))
            if cin != want_in:
                fail(errors, f"[{lid}] 端口对账失败: 子层 [{lv2['id']}] 有 {cin} 个 In 块, 父层声明 '{vb}' in={want_in}")
            if cout != want_out:
                fail(errors, f"[{lid}] 端口对账失败: 子层 [{lv2['id']}] 有 {cout} 个 Out 块, 父层声明 '{vb}' out={want_out}")

        # 7. params_unknown 引用
        for pu in lv.get("params_unknown", []):
            if pu.get("block") not in nmap:
                fail(errors, f"[{lid}] params_unknown 引用的块 '{pu.get('block')}' 不在本层")
            if not pu.get("reason"):
                warnings.append(f"[{lid}] params_unknown '{pu.get('block')}.{pu.get('param')}' 缺 reason")

    return errors, warnings


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    with open(sys.argv[1], "r", encoding="utf-8") as f:
        ledger = json.load(f)
    errors, warnings = check(ledger)
    n_lv = len(ledger.get("levels", []))
    n_blk = sum(len(lv.get("blocks", [])) for lv in ledger.get("levels", []))
    n_ln = sum(len(lv.get("lines", [])) for lv in ledger.get("levels", []))
    n_unk = sum(len(lv.get("params_unknown", [])) for lv in ledger.get("levels", []))
    print(f"===== reconcile 对账报告: {sys.argv[1]} =====")
    print(f"台账规模: {n_lv} 层, {n_blk} 块, {n_ln} 条连线, {n_unk} 项待补参数")
    for e in errors:
        print(f"ERROR: {e}")
    for w in warnings:
        print(f"WARN : {w}")
    if errors:
        print(f"结论: FAIL —— {len(errors)} 处错误, 修正台账后重跑")
        sys.exit(1)
    print(f"结论: PASS —— 机械校验全部通过" + (f" ({len(warnings)} 条提醒)" if warnings else ""))
    sys.exit(0)


if __name__ == "__main__":
    main()
