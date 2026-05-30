# Audio Compression Research - 仕様書

**Version**: 0.1.0  
**Date**: 2026-05-23  
**Status**: Specification Phase  
**Author**: rtanote

---

## 1. プロジェクト概要

### 目的
MP3などの周波数領域音声圧縮アルゴリズムをPythonで実装し、PCM波形の圧縮・復元プロセスを理解する。

### スコープ
- FFTベースの周波数領域変換と逆変換
- 段階的な圧縮実装（簡易版→MDCT版→心理音響モデル版）
- Jupyter Notebookでのリアルタイムビジュアライズ
- 品質指標（SNR、スペクトログラム比較）の計測

### 非スコープ
- MP3の完全互換実装
- リアルタイム音声処理（マイク入力等）
- ハフマン符号化・エントロピー符号化の詳細

---

## 2. システムアーキテクチャ

### 層構成

```
┌─────────────────────────────────────┐
│   Visualization Layer               │
│  (matplotlib, librosa.display)      │
└─────────────────┬───────────────────┘
                  │
┌─────────────────▼───────────────────┐
│   Analysis & Quality Metrics Layer  │
│  (SNR, PESQ, spectrogram diff)      │
└─────────────────┬───────────────────┘
                  │
┌─────────────────▼───────────────────┐
│   Compression Algorithm Layer       │
│  (FFT, MDCT, psychoacoustic model) │
└─────────────────┬───────────────────┘
                  │
┌─────────────────▼───────────────────┐
│   Audio I/O Layer                   │
│  (librosa, soundfile, numpy)        │
└─────────────────────────────────────┘
```

### モジュール構成

```
audio_compression_research/
├── src/
│   ├── __init__.py
│   ├── audio_io.py              # 音声ファイルI/O
│   ├── frequency_transform.py   # FFT/IFFT、MDCT/IMDCT
│   ├── compression/
│   │   ├── __init__.py
│   │   ├── simple_fft.py        # Phase 1: シンプルFFT圧縮
│   │   ├── window_functions.py  # 窓関数実装
│   │   ├── mdct_based.py        # Phase 2: MDCT基盤圧縮
│   │   └── psychoacoustic.py    # Phase 3: 心理音響モデル
│   └── analysis/
│       ├── __init__.py
│       ├── metrics.py           # SNR、PESQ等の品質指標
│       └── visualization.py     # プロット・スペクトログラム
├── notebooks/
│   ├── 01_basic_fft.ipynb       # Phase 1検証
│   ├── 02_mdct_analysis.ipynb   # Phase 2検証
│   ├── 03_psychoacoustic.ipynb  # Phase 3検証
│   └── 04_comparison.ipynb      # 各段階の比較
├── data/
│   └── samples/                 # テスト用音声ファイル
├── tests/
│   ├── test_audio_io.py
│   ├── test_frequency_transform.py
│   ├── test_compression.py
│   └── test_analysis.py
├── requirements.txt
├── setup.py
├── README.md
└── SPEC.md (このファイル)
```

---

## 3. 各フェーズの仕様

### Phase 1: シンプルFFT圧縮 (SimpleFftCompressor)

#### 目的
周波数領域圧縮の基本概念を理解する。

#### アルゴリズム

```
1. PCM波形読み込み（44.1kHz、mono/stereoサポート）
2. フレーム分割：1152サンプル（約26ms @44.1kHz）
3. 各フレームに対して：
   a. Hann窓を適用
   b. FFT変換（1152 → 1152周波数ビン）
   c. 周波数ビンの大きさで閾値フィルタリング
      - 上位N%のビンのみ保持、その他はゼロ化
   d. 逆FFT
4. フレーム連結（オーバーラップ・アッド）
5. PCM波形として出力
```

#### 入出力仕様

**入力パラメータ**:
```python
{
    "compression_ratio": float,     # 保持する周波数成分の割合 (0.0~1.0)
    "frame_size": int,              # フレームサイズ（デフォルト1152）
    "hop_length": int,              # ホップ長（フレーム分割時のシフト）
    "window": str                   # 窓関数名（'hann', 'hamming'）
}
```

**出力**:
```python
{
    "compressed_audio": np.ndarray, # 圧縮後のPCM波形
    "original_audio": np.ndarray,   # 元の波形（参照用）
    "frames_processed": int,        # 処理フレーム数
    "compression_ratio_actual": float # 実際の圧縮率
}
```

#### クラス設計

```python
class SimpleFftCompressor:
    """シンプルなFFTベース周波数圧縮"""
    
    def __init__(self, sample_rate: int = 44100, frame_size: int = 1152):
        """初期化"""
        
    def compress(self, audio: np.ndarray, compression_ratio: float,
                window: str = 'hann') -> dict:
        """音声を圧縮"""
        
    def _apply_window(self, frame: np.ndarray, window: str) -> np.ndarray:
        """窓関数適用"""
        
    def _frequency_filter(self, fft_bins: np.ndarray, 
                         compression_ratio: float) -> np.ndarray:
        """周波数フィルタリング：上位成分のみ保持"""
        
    def _overlap_add(self, frames: List[np.ndarray], 
                    hop_length: int) -> np.ndarray:
        """オーバーラップ・アッド：フレーム連結"""
```

---

### Phase 2: MDCT基盤圧縮 (MdctCompressor)

#### 目的
周波数解像度とプリエコーのバランスを取る。MP3により近い実装。

#### アルゴリズム

```
1. フレーム分割：1152サンプル
2. 各フレームに対して：
   a. Hann窓（または改良型窓関数）適用
   b. MDCT変換（1152 → 576周波数係数）
      - 修正離散コサイン変換：周波数解像度向上
   c. 周波数係数の大きさで選別フィルタリング
   d. 逆MDCT
3. オーバーラップ・アッド（MDCT専用のルール）
4. PCM波形として出力
```

#### クラス設計

```python
class MdctCompressor:
    """MDCTベースの周波数圧縮"""
    
    def __init__(self, sample_rate: int = 44100, frame_size: int = 1152):
        """初期化"""
        
    def compress(self, audio: np.ndarray, compression_ratio: float,
                window: str = 'hann') -> dict:
        """MDCT圧縮"""
        
    def _mdct_transform(self, frame: np.ndarray) -> np.ndarray:
        """MDCT変換：時間領域 → 周波数領域（N → N/2）"""
        
    def _imdct_transform(self, mdct_coeffs: np.ndarray) -> np.ndarray:
        """逆MDCT：周波数領域 → 時間領域（N/2 → N）"""
        
    def _overlap_add_mdct(self, frames: List[np.ndarray]) -> np.ndarray:
        """MDCT用オーバーラップ・アッド"""
```

#### MDCT実装の詳細

```python
def _mdct_transform(self, x: np.ndarray) -> np.ndarray:
    """
    MDCT（修正離散コサイン変換）
    
    入力：N個のサンプル (N=1152)
    出力：N/2個の周波数係数 (N/2=576)
    
    計算式：
    X[k] = sum_{n=0}^{N-1} x[n] * w[n] * cos(π/(N/2) * (n + (N/4 + 0.5)) * (k + 0.5))
    
    ここで w[n] は窓関数
    """
```

---

### Phase 3: 心理音響モデル統合 (PsychoacousticCompressor)

#### 目的
人間の聴覚特性を模擬し、より高品質な圧縮を実現する。

#### 心理音響モデルの要素

```
1. 等ラウドネス曲線（ISO 226）
   - 周波数ごとの感度曲線
   - 低周波と高周波は人間には聴こえにくい

2. マスキング効果
   - 強い周波数成分が近傍の弱い成分を隠す
   - 同時マスキング（時間的同時性）
   - (時間的マスキングは簡易版では省略)

3. 量子化テーブル
   - 各周波数帯域の推奨ビット数を決定
```

#### アルゴリズム

```
1. フレーム分割・MDCT変換（Phase 2と同じ）
2. 周波数スペクトラム分析
3. 等ラウドネス曲線を適用
   → 聴こえにくい周波数帯域を特定
4. マスキング効果を計算
   → 強い成分の周辺は削減可能
5. 量子化ビット数を各周波数帯域に割り当て
6. 量子化・エンコーディング（簡易版：単純丸め）
7. 逆MDCT・出力
```

#### クラス設計

```python
class PsychoacousticModel:
    """心理音響モデル"""
    
    def __init__(self, sample_rate: int = 44100):
        """初期化"""
        
    def compute_hearing_threshold(self, frequency: float) -> float:
        """等ラウドネス曲線から聴覚閾値を取得"""
        
    def compute_masking_curve(self, spectrum: np.ndarray,
                             frequencies: np.ndarray) -> np.ndarray:
        """マスキング曲線を計算：強い成分周辺の削減度を決定"""
        
    def allocate_bits(self, spectrum: np.ndarray,
                     frequencies: np.ndarray,
                     total_bits: int) -> np.ndarray:
        """各周波数帯域に量子化ビット数を割り当て"""


class PsychoacousticCompressor:
    """心理音響モデルを用いた圧縮"""
    
    def __init__(self, sample_rate: int = 44100, frame_size: int = 1152):
        """初期化"""
        self.psycho_model = PsychoacousticModel(sample_rate)
        
    def compress(self, audio: np.ndarray, target_bitrate_kbps: float,
                window: str = 'hann') -> dict:
        """心理音響モデルを適用した圧縮"""
        
    def _compute_spectrum(self, frame: np.ndarray) -> tuple:
        """スペクトラムを計算：周波数と大きさ"""
        
    def _apply_psychoacoustic_filtering(self, spectrum: np.ndarray,
                                       frequencies: np.ndarray) -> np.ndarray:
        """心理音響フィルタリング適用"""
```

---

## 4. 解析・品質指標モジュール

### MetricsAnalyzer クラス設計

```python
class MetricsAnalyzer:
    """品質指標の計測"""
    
    def __init__(self):
        """初期化"""
    
    def compute_snr(self, original: np.ndarray, 
                   reconstructed: np.ndarray) -> float:
        """
        Signal-to-Noise Ratio (信号対雑音比) を計算
        
        SNR (dB) = 10 * log10(
            sum(original^2) / sum((original - reconstructed)^2)
        )
        
        戻り値：SNR値（dB）。高いほど良好
        """
        
    def compute_thd(self, original: np.ndarray,
                   reconstructed: np.ndarray) -> float:
        """
        Total Harmonic Distortion (全高調波歪み)
        
        周波数領域でのエネルギー比率
        """
    
    def compute_frequency_error(self, original: np.ndarray,
                               reconstructed: np.ndarray,
                               sample_rate: int) -> dict:
        """
        周波数領域での誤差スペクトラム
        
        戻り値：
        {
            "error_spectrum": np.ndarray,
            "error_energy_by_band": dict,
            "max_error_frequency": float
        }
        """
        
    def compute_spectrogram_distance(self, original: np.ndarray,
                                    reconstructed: np.ndarray,
                                    sample_rate: int) -> float:
        """
        スペクトログラム間のユークリッド距離
        """
```

---

## 5. ビジュアライズモジュール

### Visualizer クラス設計

```python
class Visualizer:
    """圧縮プロセスの可視化"""
    
    def __init__(self, sample_rate: int = 44100):
        """初期化"""
    
    def plot_waveform_comparison(self, original: np.ndarray,
                                reconstructed: np.ndarray,
                                title: str = "Waveform Comparison"):
        """
        元波形と復元波形を並べてプロット
        """
    
    def plot_spectrum_comparison(self, original: np.ndarray,
                                reconstructed: np.ndarray,
                                sample_rate: int,
                                title: str = "Frequency Spectrum"):
        """
        FFTスペクトラムを比較：対数スケール
        """
    
    def plot_spectrogram_comparison(self, original: np.ndarray,
                                   reconstructed: np.ndarray,
                                   sample_rate: int,
                                   title: str = "Spectrogram"):
        """
        スペクトログラムを並べてプロット：時間-周波数平面
        """
    
    def plot_compression_analysis(self, original: np.ndarray,
                                 compressed: np.ndarray,
                                 metrics: dict,
                                 algorithm_name: str):
        """
        圧縮結果の総合分析：複数プロット配置
        
        含める要素：
        - 元波形
        - 圧縮波形
        - 誤差波形
        - スペクトラム比較
        - スペクトログラム比較
        - SNR、THD等の指標表示
        """
    
    def plot_psychoacoustic_model(self, frequencies: np.ndarray,
                                  spectrum: np.ndarray,
                                  hearing_threshold: np.ndarray,
                                  masking_curve: np.ndarray):
        """
        心理音響モデルの要素を可視化
        """
```

---

## 6. 音声I/Oモジュール

### AudioIOManager クラス設計

```python
class AudioIOManager:
    """音声ファイルの読み込み・保存"""
    
    def __init__(self, sample_rate: int = 44100):
        """初期化"""
    
    def load_audio(self, file_path: str, 
                   mono: bool = True,
                   duration: float = None) -> tuple:
        """
        音声ファイルを読み込み
        
        入力：
        - file_path: 音声ファイルパス（.mp3, .wav, .flac等）
        - mono: Trueの場合モノラル変換
        - duration: 秒数制限（Noneで制限なし）
        
        戻り値：
        (audio: np.ndarray, sample_rate: int)
        """
    
    def save_audio(self, audio: np.ndarray, 
                   file_path: str,
                   sample_rate: int = 44100):
        """
        音声データをWAVファイルに保存
        """
    
    def generate_test_signal(self, signal_type: str,
                           duration: float = 1.0,
                           sample_rate: int = 44100) -> np.ndarray:
        """
        テスト用信号を生成
        
        signal_type:
        - "sine": 単一周波数（1kHz）
        - "multiple_sine": 複数周波数（1k, 5k, 10k Hz）
        - "sweep": 周波数スイープ（20Hz～20kHz）
        - "noise": ホワイトノイズ
        - "pink_noise": ピンクノイズ（1/f特性）
        """
```

---

## 7. テスト仕様

### ユニットテスト

```python
# test_compression.py

class TestSimpleFftCompressor:
    def test_compress_sine_wave(self):
        """単純なサイン波を圧縮してSNRを確認"""
    
    def test_compression_ratio_effect(self):
        """圧縮率の変化でSNRがどう変わるか"""
    
    def test_frame_boundary(self):
        """フレーム境界での処理が正しいか"""
    
    def test_mono_stereo(self):
        """モノ・ステレオ両対応の確認"""

class TestMdctCompressor:
    def test_mdct_invertibility(self):
        """MDCT → IMDCT で元信号が復元されるか"""
    
    def test_energy_conservation(self):
        """MDCT変換後のエネルギー保存"""

class TestPsychoacousticCompressor:
    def test_hearing_threshold_curve(self):
        """等ラウドネス曲線が正しい形状か"""
    
    def test_masking_curve_shape(self):
        """マスキング曲線の物理的妥当性"""

class TestMetricsAnalyzer:
    def test_snr_identical_signals(self):
        """同一信号のSNRが無限大に近いか"""
    
    def test_snr_white_noise(self):
        """ホワイトノイズ混入時のSNR計算"""
```

---

## 8. 依存関係と環境

### 必須パッケージ

```
numpy>=1.24.0          # 数値計算
scipy>=1.10.0          # FFT、信号処理
librosa>=0.10.0        # MP3読み込み、スペクトログラム
soundfile>=0.12.0      # WAV/FLAC I/O
matplotlib>=3.7.0      # ビジュアライズ
plotly>=5.14.0         # インタラクティブプロット
jupyter>=1.0.0         # Jupyter Notebook
numba>=0.57.0          # JIT最適化（オプション）
```

### Python バージョン

```
Python 3.10.0 以上
```

---

## 9. 開発段階とマイルストーン

### Phase 1: SimpleFftCompressor (Week 1)
- [ ] `SimpleFftCompressor` クラス実装
- [ ] 基本テスト通過
- [ ] Notebook `01_basic_fft.ipynb` で検証
- [ ] SNR 15-20dB を達成

### Phase 2: MdctCompressor (Week 2-3)
- [ ] MDCT/IMDCT 実装
- [ ] `MdctCompressor` クラス実装
- [ ] テスト通過
- [ ] Notebook `02_mdct_analysis.ipynb` で検証
- [ ] SNR 20-25dB を達成

### Phase 3: PsychoacousticCompressor (Week 3-4)
- [ ] 等ラウドネス曲線実装
- [ ] マスキング効果実装
- [ ] `PsychoacousticCompressor` クラス実装
- [ ] Notebook `03_psychoacoustic.ipynb` で検証
- [ ] SNR 25-30dB を達成

### Phase 4: 統合・比較 (Week 4)
- [ ] 各アルゴリズムの比較Notebook
- [ ] READMEドキュメント作成
- [ ] リポジトリ整備

---

## 10. 参考資料・参照

### MP3仕様
- ISO/IEC 11172-3 (MPEG-1 Audio Layer III)
- LAME MP3エンコーダ（C実装参考）: `https://github.com/rbrito/lame`

### 心理音響
- ISO 226:2003 (等ラウドネス曲線)
- Moore & Glasberg (1983): Suggested formulae for calculating auditory-filter bandwidths

### Python DSP
- SciPy Signal Processing: `https://docs.scipy.org/doc/scipy/reference/signal.html`
- Librosa: `https://librosa.org/doc/latest/`

---

## 11. 備考

このプロジェクトは**学習と理解を目的**とした実装です。本番MP3互換性や超高速処理は非対象ですが、段階的なアプローチにより、周波数領域音声圧縮の基本原理を深く理解できるよう設計されています。

各フェーズの実装後、Jupyterのビジュアライズを通じてアルゴリズムの動作を直感的に確認でき、FM音響合成での周波数知見を活かしながら進められます。
