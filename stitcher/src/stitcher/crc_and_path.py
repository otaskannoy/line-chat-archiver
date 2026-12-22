"""CRC-32 計算と frame の file パス検証（S2-3a で実装）。"""

from __future__ import annotations

import re
import zlib
from pathlib import Path

from stitcher.models import IMAGE_FORMAT_EXTENSIONS, ImageFormat, SecurityViolationError, ValidationError


def compute_crc32_bytes(data: bytes) -> str:
    """標準 CRC-32（IEEE）をゼロ埋め 8 桁の小文字 16 進で返す。

    テストベクタ: b"123456789" -> "cbf43926"
    """
    return format(zlib.crc32(data), "08x")


def compute_crc32_file(path: Path) -> str:
    """ファイルのバイト列全体の CRC-32 を compute_crc32_bytes と同じ形式で返す。

    分割して読み、ファイル全体を一度にメモリへ載せない。OSError はそのまま送出する。
    """
    crc = 0
    with path.open("rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            crc = zlib.crc32(chunk, crc)
    return format(crc, "08x")


def validate_frame_path(file: str, index: int, image_format: ImageFormat) -> None:
    """capture.jsonl の file を検証する。問題がなければ何も返さない。

    1. 文字列全体が ^frames/\\d{5,}\\.(webp|png)$ に一致すること（数字は ASCII のみ、
       末尾の改行も不可）。違反は SecurityViolationError。
    2. index が 0 以上の整数（bool 不可）で、数字部分が f"{index:05d}" と一致すること。違反は ValidationError。
    3. 拡張子が IMAGE_FORMAT_EXTENSIONS[image_format] と一致すること。違反は ValidationError。

    ファイルの存在は確認しない（欠損フレームの判定は session_loader が行う）。
    """
    match = re.fullmatch(r"frames/([0-9]{5,})\.(webp|png)", file)
    if not match:
        raise SecurityViolationError(f"不正な frame パスです: {file!r}")

    # bool や負値は書式化すると正しい番号に見える場合があるため、先に拒否する
    if type(index) is not int or index < 0:
        raise ValidationError(f"frame index は 0 以上の整数にしてください: {index!r}")

    digits = match.group(1)
    expected_digits = f"{index:05d}"
    if digits != expected_digits:
        raise ValidationError(f"frame index が一致しません: {digits!r} != {expected_digits!r}")

    ext = match.group(2)
    expected_ext = IMAGE_FORMAT_EXTENSIONS[image_format]
    if f".{ext}" != expected_ext:
        raise ValidationError(f"拡張子が image_format と一致しません: .{ext} != {expected_ext}")


def ensure_not_symlink(path: Path) -> None:
    """path 自身がシンボリックリンクなら SecurityViolationError を送出する。

    リンク先が存在しない場合も拒否する。path が存在しない場合は何もしない。
    親は調べないため、呼び出し側は frames/ と画像ファイルのそれぞれに対して呼ぶ。
    """
    if path.is_symlink():
        raise SecurityViolationError(f"シンボリックリンクは禁止です: {path}")
