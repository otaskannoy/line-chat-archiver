"""CRC-32 計算と frame の file パス検証（S2-3a で実装）。"""

from __future__ import annotations

from pathlib import Path

from stitcher.models import ImageFormat


def compute_crc32_bytes(data: bytes) -> str:
    """標準 CRC-32（IEEE）をゼロ埋め 8 桁の小文字 16 進で返す。

    テストベクタ: b"123456789" -> "cbf43926"
    """
    raise NotImplementedError("S2-3a")


def compute_crc32_file(path: Path) -> str:
    """ファイルのバイト列全体の CRC-32 を compute_crc32_bytes と同じ形式で返す。

    分割して読み、ファイル全体を一度にメモリへ載せない。OSError はそのまま送出する。
    """
    raise NotImplementedError("S2-3a")


def validate_frame_path(file: str, index: int, image_format: ImageFormat) -> None:
    """capture.jsonl の file を検証する。問題がなければ何も返さない。

    1. 文字列全体が ^frames/\\d{5,}\\.(webp|png)$ に一致すること（数字は ASCII のみ、
       末尾の改行も不可）。違反は SecurityViolationError。
    2. 数字部分が f"{index:05d}" と一致すること。違反は ValidationError。
    3. 拡張子が IMAGE_FORMAT_EXTENSIONS[image_format] と一致すること。違反は ValidationError。

    ファイルの存在は確認しない（欠損フレームの判定は session_loader が行う）。
    """
    raise NotImplementedError("S2-3a")


def ensure_not_symlink(path: Path) -> None:
    """path 自身がシンボリックリンクなら SecurityViolationError を送出する。

    リンク先が存在しない場合も拒否する。path が存在しない場合は何もしない。
    親は調べないため、呼び出し側は frames/ と画像ファイルのそれぞれに対して呼ぶ。
    """
    raise NotImplementedError("S2-3a")
