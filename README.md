# Audio Compression Research — Phase 1 / 2 / 3

周波数領域音声圧縮 (FFT → MDCT → 心理音響モデル) を Python で段階的に実装し、
スペクトル・スペクトログラム・SNR で挙動を確認するための学習用プロジェクトです。

仕様の出典は `docs/SPEC.md` と `docs/SPEC_PHASE1.md`。
**処理フロー図は [docs/FLOW.md](docs/FLOW.md)** を参照 (Mermaid 図でencode/decodeを可視化)。

## セットアップ

```powershell
python -m venv venv
venv\Scripts\activate            # Windows
# source venv/bin/activate       # macOS / Linux
pip install -r requirements.txt
```

## 音源サンプルについて

`data/samples/` は `.gitignore` 対象で空のままcloneされます。Phase 1〜3の合成信号 (sine / sweep / pink_noise 等) は `src/audio_io.py` の `AudioIOManager` がコード上で生成するため追加ファイル不要ですが、**notebook 04 (`04_real_audio_experiments.ipynb`) は実音源WAVを参照します**。実行する場合は、お好きな短いモノラルWAVを以下の名前で `data/samples/` に配置してください:

- `soundsample_set01.wav`
- `soundsample_set02.wav`

サンプリングレートはどれでも可 (ノートブック側でモノラル化・必要に応じて変換します)。長さは1〜5秒程度を推奨。

## 動作確認

```powershell
# ユニットテスト (Phase 1 + 2 + 3 合わせて67件)
pytest tests/ -v

# Phase 1 可視化 (FFT)
jupyter notebook notebooks\01_basic_fft.ipynb

# Phase 2 可視化 (MDCT, FFT との比較)
jupyter notebook notebooks\02_mdct_analysis.ipynb

# Phase 3 可視化 (心理音響モデル, 3フェーズ比較)
jupyter notebook notebooks\03_psychoacoustic.ipynb

# 実音源 (data/samples/soundsample_*.wav) を使った比較 + スペクトラルフリーズ
jupyter notebook notebooks\04_real_audio_experiments.ipynb

# OLA フレーム分解可視化 (各フレームのIMDCT出力と合計が原波形を再現する様子)
jupyter notebook notebooks\05_ola_frame_visualization.ipynb
```

## ディレクトリ構成

```
src/
  audio_io.py                  AudioIOManager              — 読み書きとテスト信号生成
  frequency_transform.py       FrequencyTransform          — 窓関数・FFT/IFFT
  compression/
    simple_fft.py              SimpleFftCompressor         — Phase 1: FFT圧縮器
    mdct_based.py              MdctCompressor              — Phase 2: MDCT圧縮器
    psychoacoustic.py          PsychoacousticModel         — Phase 3: ATH・Bark・マスキング
                               PsychoacousticCompressor    — Phase 3: 知覚的圧縮器
  analysis/
    metrics.py                 MetricsAnalyzer             — SNR / 周波数誤差 / スペクトログラム距離
    visualization.py           Visualizer                  — matplotlib プロット
tests/                          pytest テスト一式
notebooks/
  01_basic_fft.ipynb           Phase 1 検証
  02_mdct_analysis.ipynb       Phase 2 検証 (FFT vs MDCT)
  03_psychoacoustic.ipynb      Phase 3 検証 (3フェーズ比較含む)
docs/                           仕様書
```

## アルゴリズム概要

### Phase 1: SimpleFftCompressor (FFTベース)

1. 入力 PCM をフレーム (デフォルト 1152 サンプル) に分割し、50% オーバーラップ。
2. 各フレームに Hann 窓を適用 → FFT。
3. 振幅ランキング上位 `compression_ratio` の周波数ビンのみ残し、他はゼロ化
   (実信号性を保つため `k` と `N-k` のエルミート対称ペアを同時に残す)。
4. 逆 FFT → オーバーラップ・アッドで連結。

仕様目標 SNR 15-20 dB を満たす (例: sweep@5% で 20 dB)。

### Phase 2: MdctCompressor (MDCTベース)

1. 両端に N/2 サンプルのゼロパディング → フレーム分割 (50%オーバーラップ固定)。
2. サイン窓 `w[n] = sin(π(n+0.5)/N)` を分析・合成の両方に適用 → MDCT (N→N/2 実数係数)。
3. 振幅で上位 `compression_ratio` 個の係数のみ残す。
4. 逆MDCT + サイン窓 → オーバーラップ・アッドで連結。

**TDAC (Time-Domain Aliasing Cancellation)**: Princen-Bradley条件
(`w[n]² + w[n+N/2]² = 1`) によりOLA時の時間領域エイリアシングが相殺され、
`ratio=1.0` で誤差 ~10⁻¹³ の完全再構成。

仕様目標 SNR 20-25 dB を満たす (例: sweep@5% で 21 dB)。

### Phase 3: PsychoacousticCompressor (心理音響モデル)

1. MDCT (Phase 2と同じパイプライン)。
2. 各フレームのスペクトラムを dB SPL に変換 (96 dB SPL = 全振幅校正)。
3. **絶対可聴閾値 (ATH)** をPainter-Spanias近似式で計算。
4. **Schroederスプレッディング関数** + **Bark尺度**でマスキング曲線を計算。
   `masking[i] = max(ATH[i], max_j(spectrum[j] + SF(z_i − z_j) − 6 dB))`
5. `spectrum_db[k] ≤ masking[k] + offset` のビンを破棄。
6. 逆MDCT + OLA。

仕様目標 SNR 25-30 dB を満たす (例: multiple_sine + `threshold_offset_db=−20` で 28 dB)。

**追加機能**: `target_bitrate_kbps` を指定すると二分探索で `threshold_offset_db` を
自動調整する簡易VBRモード (実MP3エンコーダの単純化版)。

## SNR まとめ表 (1秒の信号, frame_size=1152)

| 信号 | ratio=0.05 (FFT) | ratio=0.05 (MDCT) | ratio=1.0 (MDCT) | Phase 3 @ 128 kbps |
|---|---|---|---|---|
| sine 1 kHz       | 84 dB | 60 dB | 290 dB | ~80 dB |
| multiple_sine    | 57 dB | 42 dB | 290 dB | 45 dB |
| sweep 20–20 kHz  | 20 dB | 21 dB | 290 dB | 30+ dB |
| pink_noise       | -     | 19 dB | 290 dB | 20+ dB |

Phase 3 は信号特性に応じて知覚的に重要な成分を優先するため、純粋なSNRでは
Phase 1のmagnitude-only選択に劣るケースもあるが、**同じ圧縮率で知覚的品質は
高い** (低周波・高周波の聞こえない成分を積極的に削れる)。

## 検証手順

1. `pytest tests/ -v` で全67テスト合格を確認。
2. ノートブックをVS Code (Jupyter拡張) またはブラウザで開いてRun All。
3. `data/samples/` に各圧縮率/ビットレートのWAVが生成されるので、Windows Media
   Player等で聴き比べ可能。
