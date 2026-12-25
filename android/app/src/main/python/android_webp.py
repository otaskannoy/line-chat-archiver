"""Pillow の WebP 読み込みを Android の BitmapFactory で補う。

Chaquopy 配布の Pillow 11.0.0（Android 版）は WebP に対応していない。register() を呼ぶと
Image.open() が WebP を読めるようになり、stitcher 側の変更は要らない。
透明度は捨てて RGB にする（撮影画像は不透明）。
"""

from __future__ import annotations

from java.nio import ByteBuffer
from PIL import Image, ImageFile

from android.graphics import Bitmap, BitmapFactory

_FORMAT = "WEBP"


def _is_webp(prefix: bytes) -> bool:
    return prefix[:4] == b"RIFF" and prefix[8:12] == b"WEBP"


class AndroidWebpImageFile(ImageFile.ImageFile):
    format = _FORMAT
    format_description = "WebP (Android BitmapFactory)"

    def _open(self) -> None:
        self._data: bytes | None = self.fp.read()
        # 画素を展開せずに大きさだけを読む
        options = BitmapFactory.Options()
        options.inJustDecodeBounds = True
        BitmapFactory.decodeByteArray(self._data, 0, len(self._data), options)
        if options.outWidth <= 0 or options.outHeight <= 0:
            raise SyntaxError("WebP のヘッダを読めません")
        self._size = (options.outWidth, options.outHeight)
        self._mode = "RGB"
        self.tile = []

    def load(self):
        if self._data is not None:
            self.im = _decode(self._data, self.size).im
            self._data = None
        return super().load()


_buffer = None  # 画像ごとに確保すると、回収されるまで Java 側のメモリに溜まるため使い回す


def _pixel_buffer(size: int):
    """size バイトの作業領域を返す。結合は 1 スレッドで行う前提で、同時には使えない。"""
    global _buffer
    if _buffer is None or _buffer.capacity() != size:
        _buffer = ByteBuffer.allocate(size)
    _buffer.clear()
    return _buffer


def _decode(data: bytes, size: tuple[int, int]) -> Image.Image:
    options = BitmapFactory.Options()
    options.inPreferredConfig = Bitmap.Config.ARGB_8888
    options.inScaled = False
    bitmap = BitmapFactory.decodeByteArray(data, 0, len(data), options)
    if bitmap is None:
        raise OSError("WebP を展開できません")
    try:
        stride = bitmap.getRowBytes()  # 端末によっては行末に余白が付く
        if (bitmap.getWidth(), bitmap.getHeight()) != size or stride < size[0] * 4:
            raise OSError("WebP の展開結果が想定と異なります")
        # getPixels() は sRGB へ変換するため、画素の値をそのまま写す（並びは RGBA）
        buffer = _pixel_buffer(bitmap.getByteCount())
        bitmap.copyPixelsToBuffer(buffer)
        pixels = bytes(buffer.array())
        return Image.frombuffer("RGBA", size, pixels, "raw", "RGBA", stride, 1).convert("RGB")
    finally:
        bitmap.recycle()


def register() -> None:
    # Pillow 自身の WebP プラグイン（非対応の警告だけを出す）より後に登録して置き換える
    Image.init()
    Image.register_open(_FORMAT, AndroidWebpImageFile, _is_webp)
