# android

Kotlin製の自動撮影ロガーを置く予定です。

慣性を抑えたステップスクロール、静止待機、`AccessibilityService.takeScreenshot()` による撮影、フレームとメタデータの保存までを担当します。重なり推定やPDF化はPC側の `stitcher/` で行います。

本実装前に、[設計書](../docs/architecture.md) の Phase 0 実機検証を行います。
