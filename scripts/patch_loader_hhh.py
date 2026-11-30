#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""给 renpy/loader.py 加上 HHH-1.0 混淆档案（.rpa）支持。

## 这是什么

有些游戏（实测 HowtoraisehappyHarem 0.7）把 .rpa 的档案头从
`RPA-3.0 ` 改成了 `HHH-1.0 `，并且把索引块又用
`sha256(key||counter)` 派生出来的 keystream XOR 了一遍，只留 `RPA-3.0`
的 offset/长度 XOR 那一层。它们自己发行的 PC 包里自带改过的
`renpy/loader.py` 来读。

我们的 iOS 引擎是官方 renios 编出来的，没有这段，于是：
  - 档案完全看不见 → 脚本、图片、音频全都没有
  - 表现就是启动后 `renpy.game.JumpException: start`

## 做了什么（全部是加法，不动原有行为）

1. `RPAv3ArchiveHandler.get_supported_headers()` 返回值加上 `b"HHH-1.0 "`。
2. `read_index()` 里：如果 40 字节头是 HHH，先把索引块 XOR 回来再 zlib 解。
3. 文件末尾追加两个小工具函数（keystream 派生 + XOR）。

普通 RPA-3.0 走原来那条路，一个字都不变；没有 HHH 档案的游戏完全无影响。

## 用法

    python _sdk/patch_loader_hhh.py --file <app>/base/renpy/loader.py
    python _sdk/patch_loader_hhh.py --file <sdk>/renpy/loader.py

幂等：文件里已经有 marker 就直接说已打过。
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys

MARKER = "# ==== renpy_ios: HHH-1.0 archive support ===="

OLD_HEADERS = '        return [b"RPA-3.0 "]'

NEW_HEADERS = '        return [b"RPA-3.0 ", b"HHH-1.0 "]'

OLD_READ = """        l = infile.read(40)
        offset = int(l[8:24], 16)
        key = int(l[25:33], 16)
        infile.seek(offset)
        index = loads(zlib.decompress(infile.read()))"""

NEW_READ = """        l = infile.read(40)
        offset = int(l[8:24], 16)
        key = int(l[25:33], 16)
        infile.seek(offset)
        _renpy_ios_data = infile.read()
        if l.startswith(b"HHH-1.0 "):
            _renpy_ios_data = _renpy_ios_hhh_xor(_renpy_ios_data, key)
        index = loads(zlib.decompress(_renpy_ios_data))"""

APPENDIX = '''

{marker}
#
# 有些发行包把 .rpa 的头改成 "HHH-1.0 "，并把（zlib 压过的）索引块整段
# 和 sha256(key || counter) 派生出来的 keystream 做 XOR。RPA-3.0 的
# offset/长度 XOR 仍然照旧。这里只做「读」的兼容，写档案不走这条路。
#
import hashlib as _renpy_ios_hashlib


def _renpy_ios_hhh_keystream(key, length):
    seed = key.to_bytes(8, "big") if isinstance(key, int) else key
    out = bytearray()
    counter = 0
    while len(out) < length:
        out += _renpy_ios_hashlib.sha256(seed + counter.to_bytes(4, "big")).digest()
        counter += 1
    return bytes(out[:length])


def _renpy_ios_hhh_xor(data, key):
    if not data:
        return data
    ks = _renpy_ios_hhh_keystream(key, len(data))
    n = len(data)
    return (int.from_bytes(data, "big") ^ int.from_bytes(ks, "big")).to_bytes(n, "big")
'''.format(marker=MARKER)


def log(msg: str) -> None:
    print("[loader-hhh] %s" % (msg,), flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", required=True, help="renpy/loader.py 的路径")
    ap.add_argument("--no-backup", action="store_true")
    args = ap.parse_args()

    path = args.file
    if not os.path.exists(path):
        log("找不到 %s" % (path,))
        return 1

    src = open(path, "rb").read().decode("utf-8")
    if MARKER in src:
        log("已经打过补丁了：%s" % (path,))
        return 0

    n = 0
    if OLD_HEADERS in src:
        src = src.replace(OLD_HEADERS, NEW_HEADERS, 1)
        n += 1
    else:
        log("!! 没找到 get_supported_headers() 的目标行（版本不同？）")

    if OLD_READ in src:
        src = src.replace(OLD_READ, NEW_READ, 1)
        n += 1
    else:
        log("!! 没找到 read_index() 的目标片段（版本不同？）")

    if n != 2:
        log("没改动（%d/2 处匹配）" % (n,))
        return 2

    src = src.rstrip("\n") + "\n" + APPENDIX

    if not args.no_backup:
        bak = path + ".orig"
        if not os.path.exists(bak):
            shutil.copy2(path, bak)
            log("备份 -> %s" % (bak,))

    with open(path, "wb") as f:
        f.write(src.encode("utf-8"))
    log("打好补丁：%s（%d 处替换 + 追加 %d 字节）"
        % (path, n, len(APPENDIX)))
    return 0


if __name__ == "__main__":
    sys.exit(main())