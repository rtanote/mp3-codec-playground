# Audio Compression Research - Phase 1 実装タスク

**TASK_ID**: audio-compression-phase1  
**PHASE**: 1  
**STATUS**: Ready for Implementation  

---

## OBJECTIVE

SimpleFftCompressor クラスを実装し、FFTベースの周波数領域圧縮のプロトタイプを完成させる。

---

## DELIVERABLES

### Primary Outputs

```
src/audio_io.py
├─ AudioIOManager クラス
│  ├─ load_audio(file_path, mono, duration)
│  ├─ save_audio(audio, file_path, sample_rate)
│  └─ generate_test_signal(signal_type, duration, sample_rate)
│
src/frequency_transform.py
├─ FrequencyTransform クラス
│  ├─ apply_window(frame, window_type)
│  ├─ fft_transform(frame)
│  ├─ ifft_transform(fft_bins)
│  └─ get_window_function(window_type, size)
│
src/compression/simple_fft.py
├─ SimpleFftCompressor クラス
│  ├─ __init__(sample_rate, frame_size, hop_length)
│  ├─ compress(audio, compression_ratio, window)
│  └─ _internal_methods (frequency_filter, overlap_add等)
│
src/analysis/metrics.py
├─ MetricsAnalyzer クラス
│  ├─ compute_snr(original, reconstructed)
│  ├─ compute_frequency_error(original, reconstructed, sample_rate)
│  └─ compute_spectrogram_distance(original, reconstructed, sample_rate)
│
src/analysis/visualization.py
├─ Visualizer クラス
│  ├─ plot_waveform_comparison(original, reconstructed, title)
│  ├─ plot_spectrum_comparison(original, reconstructed, sample_rate, title)
│  ├─ plot_spectrogram_comparison(original, reconstructed, sample_rate, title)
│  └─ plot_compression_analysis(original, compressed, metrics, algorithm_name)
│
tests/test_compression.py
├─ TestSimpleFftCompressor クラス
│  ├─ test_compress_sine_wave()
│  ├─ test_compression_ratio_effect()
│  ├─ test_frame_boundary()
│  └─ test_mono_stereo()
│
tests/test_audio_io.py
├─ TestAudioIOManager クラス
│  ├─ test_generate_sine_wave()
│  ├─ test_generate_multiple_sine()
│  ├─ test_generate_sweep()
│  └─ test_generate_noise()
```

---

## SPECIFICATIONS

### 1. AudioIOManager (`src/audio_io.py`)

#### クラス定義

```python
class AudioIOManager:
    """
    音声ファイルの読み込み・保存・テスト信号生成
    
    Attributes:
        sample_rate (int): サンプリングレート（デフォルト44100Hz）
    """
    
    def __init__(self, sample_rate: int = 44100):
        """初期化"""
        self.sample_rate = sample_rate
    
    def load_audio(self, file_path: str, mono: bool = True, 
                   duration: float = None) -> tuple:
        """
        音声ファイルを読み込み
        
        Args:
            file_path (str): 音声ファイルパス (.mp3, .wav, .flac等)
            mono (bool): Trueの場合ステレオをモノラルに変換
            duration (float): 秒数制限 (None=全部読み込み)
        
        Returns:
            tuple: (audio: np.ndarray, sample_rate: int)
                - audio: 音声データ (shape: (n_samples,) for mono or (n_samples, 2) for stereo)
                - sample_rate: 実際のサンプリングレート
        
        Raises:
            FileNotFoundError: ファイルが見つからない
            ValueError: サポートされていない形式
        """
        # librosa.load() を使用
        # mono=True の場合は自動的にモノラルに変換される
        pass
    
    def save_audio(self, audio: np.ndarray, file_path: str,
                   sample_rate: int = 44100) -> None:
        """
        音声データをWAVファイルに保存
        
        Args:
            audio (np.ndarray): 音声データ
            file_path (str): 保存先ファイルパス
            sample_rate (int): サンプリングレート
        
        Returns:
            None
        
        Raises:
            ValueError: 音声データが無効
        """
        # soundfile.write() を使用
        # 16bit PCM形式で保存
        pass
    
    def generate_test_signal(self, signal_type: str, duration: float = 1.0,
                            sample_rate: int = None) -> np.ndarray:
        """
        テスト用信号を生成
        
        Args:
            signal_type (str): 信号タイプ
                - "sine": 1kHzサイン波
                - "multiple_sine": 1k, 5k, 10kHzの複合信号
                - "sweep": 20Hz～20kHzの周波数スイープ
                - "noise": ホワイトノイズ
                - "pink_noise": ピンクノイズ
                - "silence": 無音
            duration (float): 生成時間（秒）
            sample_rate (int): サンプリングレート (Noneの場合self.sample_rateを使用)
        
        Returns:
            np.ndarray: 生成された信号 (shape: (n_samples,))
        
        Raises:
            ValueError: 無効なsignal_type
        """
        pass
```

#### 実装詳細

**generate_test_signal の各タイプ**:

```python
# "sine" (1kHz, 振幅0.8)
signal = 0.8 * np.sin(2 * np.pi * 1000 * t)

# "multiple_sine" (1kHz, 5kHz, 10kHzを等幅で重ね合わせ)
signal = (0.5 * np.sin(2 * np.pi * 1000 * t) +
          0.3 * np.sin(2 * np.pi * 5000 * t) +
          0.2 * np.sin(2 * np.pi * 10000 * t)) / 3

# "sweep" (20Hz～20kHz in duration seconds)
# logarithmic sweep を使用
f0, f1 = 20, 20000
# chirp signal: フェーズが時間に対して log scale で変化

# "noise"
signal = np.random.randn(n_samples) * 0.1

# "pink_noise"
# ホワイトノイズを1/fフィルタで処理
```

---

### 2. FrequencyTransform (`src/frequency_transform.py`)

#### クラス定義

```python
class FrequencyTransform:
    """
    周波数領域変換の基本操作（FFT, IFFT, 窓関数等）
    """
    
    @staticmethod
    def apply_window(frame: np.ndarray, window_type: str) -> np.ndarray:
        """
        窓関数を信号に適用
        
        Args:
            frame (np.ndarray): 入力信号 (shape: (n_samples,))
            window_type (str): 窓関数タイプ
                - "hann": ハン窓（MP3で標準）
                - "hamming": ハミング窓
                - "blackman": ブラックマン窓
                - "rectangular": 矩形窓（無窓）
        
        Returns:
            np.ndarray: 窓関数を適用した信号
        """
        # scipy.signal.get_window() を使用
        # frame と同じ長さの窓関数を生成し、要素ごとに乗算
        pass
    
    @staticmethod
    def get_window_function(window_type: str, size: int) -> np.ndarray:
        """
        窓関数を生成
        
        Args:
            window_type (str): 窓関数タイプ
            size (int): 窓関数の長さ
        
        Returns:
            np.ndarray: 窓関数 (shape: (size,))
        """
        # scipy.signal.get_window(window_type, size) を使用
        pass
    
    @staticmethod
    def fft_transform(frame: np.ndarray) -> np.ndarray:
        """
        FFT（高速フーリエ変換）
        
        Args:
            frame (np.ndarray): 入力信号 (shape: (n_samples,))
        
        Returns:
            np.ndarray: FFT結果（複素数配列）(shape: (n_samples,))
        """
        # np.fft.fft() を使用
        pass
    
    @staticmethod
    def ifft_transform(fft_bins: np.ndarray) -> np.ndarray:
        """
        逆FFT（Inverse FFT）
        
        Args:
            fft_bins (np.ndarray): FFT結果（複素数配列）
        
        Returns:
            np.ndarray: 時間領域信号（実数値）
        """
        # np.fft.ifft() を使用してから実部を取得
        # np.real() を使用するか、dtype=np.float64 を指定
        pass
```

---

### 3. SimpleFftCompressor (`src/compression/simple_fft.py`)

#### クラス定義

```python
class SimpleFftCompressor:
    """
    シンプルなFFTベース周波数領域圧縮
    
    Attributes:
        sample_rate (int): サンプリングレート
        frame_size (int): フレームサイズ（デフォルト1152）
        hop_length (int): ホップ長（フレーム間隔）
        freq_transform (FrequencyTransform): 周波数変換クラス
    """
    
    def __init__(self, sample_rate: int = 44100, frame_size: int = 1152,
                 hop_length: int = None):
        """
        初期化
        
        Args:
            sample_rate (int): サンプリングレート
            frame_size (int): フレームサイズ
            hop_length (int): ホップ長 (None=frame_size//2)
        """
        self.sample_rate = sample_rate
        self.frame_size = frame_size
        self.hop_length = hop_length or (frame_size // 2)
        self.freq_transform = FrequencyTransform()
    
    def compress(self, audio: np.ndarray, compression_ratio: float,
                 window: str = 'hann') -> dict:
        """
        音声を圧縮
        
        Args:
            audio (np.ndarray): 入力音声 (shape: (n_samples,))
            compression_ratio (float): 保持する周波数成分の割合 (0.0～1.0)
                - 0.1: 上位10%のみ保持
                - 0.5: 上位50%のみ保持
                - 1.0: すべて保持（圧縮なし）
            window (str): 窓関数タイプ
        
        Returns:
            dict: {
                "compressed_audio": np.ndarray,      # 圧縮後の波形
                "original_audio": np.ndarray,        # 元の波形（参照用）
                "frames_processed": int,             # 処理フレーム数
                "compression_ratio_specified": float, # 指定圧縮率
                "compression_ratio_actual": float,    # 実際の圧縮率
                "preserved_frequencies": np.ndarray  # 保持された周波数インデックス
            }
        
        Raises:
            ValueError: compression_ratio が 0.0～1.0 の範囲外
        """
        if not (0.0 <= compression_ratio <= 1.0):
            raise ValueError(f"compression_ratio must be 0.0-1.0, got {compression_ratio}")
        
        # 処理フロー：
        # 1. audio を frame_size, hop_length で分割
        # 2. 各フレームに対して：
        #    a. 窓関数を適用
        #    b. FFT変換
        #    c. 周波数フィルタリング（上位compression_ratio%のみ保持）
        #    d. 逆FFT
        # 3. オーバーラップ・アッドで連結
        # 4. 結果と統計情報を返す
        pass
    
    def _frame_audio(self, audio: np.ndarray) -> list:
        """
        音声をフレーム分割
        
        Args:
            audio (np.ndarray): 入力音声
        
        Returns:
            list[np.ndarray]: フレームのリスト
        """
        # librosa.util.frame() または np.lib.stride_tricks を使用
        # または手動でループして分割
        pass
    
    def _frequency_filter(self, fft_bins: np.ndarray,
                         compression_ratio: float) -> np.ndarray:
        """
        周波数フィルタリング：上位成分のみ保持
        
        Args:
            fft_bins (np.ndarray): FFT結果（複素数配列）
            compression_ratio (float): 保持割合
        
        Returns:
            np.ndarray: フィルタ後のFFT結果
        
        Details:
        - FFT結果の大きさ（magnitude）でランク付け
        - 上位 compression_ratio*N のビンのみ保持
        - その他のビンをゼロに設定
        - 大きさと位相を分離して処理し、復元時に結合
        """
        # 処理：
        # 1. magnitude = np.abs(fft_bins)
        # 2. threshold_idx = np.argsort(magnitude)[-int(len(magnitude)*compression_ratio):]
        # 3. filtered = np.zeros_like(fft_bins)
        # 4. filtered[threshold_idx] = fft_bins[threshold_idx]
        pass
    
    def _overlap_add(self, frames: list, hop_length: int) -> np.ndarray:
        """
        オーバーラップ・アッド：フレーム連結
        
        Args:
            frames (list[np.ndarray]): 処理済みフレームのリスト
            hop_length (int): ホップ長
        
        Returns:
            np.ndarray: 連結された音声
        
        Details:
        - 各フレームが hop_length ずつオーバーラップしている
        - 各フレームを位置ずつずらして加算
        - フレーム境界のエイリアシングを窓関数で回避
        """
        # 処理：
        # 1. 出力バッファサイズを計算
        #    output_size = (len(frames) - 1) * hop_length + self.frame_size
        # 2. output = np.zeros(output_size)
        # 3. for i, frame in enumerate(frames):
        #      start = i * hop_length
        #      output[start:start+len(frame)] += frame
        pass
```

---

### 4. MetricsAnalyzer (`src/analysis/metrics.py`)

```python
class MetricsAnalyzer:
    """品質指標の計測"""
    
    @staticmethod
    def compute_snr(original: np.ndarray,
                   reconstructed: np.ndarray) -> float:
        """
        Signal-to-Noise Ratio (dB)
        
        Formula:
        SNR (dB) = 10 * log10(
            sum(original^2) / sum((original - reconstructed)^2)
        )
        
        Args:
            original: 元の信号
            reconstructed: 復元された信号
        
        Returns:
            float: SNR値（dB）。高いほど良好
        
        Edge Cases:
        - reconstructed == original の場合：return np.inf
        - 誤差が非常に小さい場合：SNR は高い
        """
        # signal_power = np.mean(original ** 2)
        # noise_power = np.mean((original - reconstructed) ** 2)
        # if noise_power == 0:
        #     return np.inf
        # return 10 * np.log10(signal_power / noise_power)
        pass
    
    @staticmethod
    def compute_frequency_error(original: np.ndarray,
                               reconstructed: np.ndarray,
                               sample_rate: int) -> dict:
        """
        周波数領域での誤差スペクトラム
        
        Args:
            original: 元の信号
            reconstructed: 復元信号
            sample_rate: サンプリングレート
        
        Returns:
            dict: {
                "error_spectrum": np.ndarray,        # エラースペクトラムの大きさ
                "error_energy_by_band": dict,        # 帯域別エネルギー
                "max_error_frequency": float,        # 最大誤差周波数(Hz)
                "rmse": float                        # 二乗平均平方根誤差
            }
        """
        pass
    
    @staticmethod
    def compute_spectrogram_distance(original: np.ndarray,
                                    reconstructed: np.ndarray,
                                    sample_rate: int) -> float:
        """
        スペクトログラム間のユークリッド距離
        
        Args:
            original: 元の信号
            reconstructed: 復元信号
            sample_rate: サンプリングレート
        
        Returns:
            float: スペクトログラム距離
        """
        # librosa.stft() で変換してから L2 norm を計算
        # または librosa.feature.melspectrogram() を使用
        pass
```

---

### 5. Visualizer (`src/analysis/visualization.py`)

```python
class Visualizer:
    """圧縮プロセスの可視化"""
    
    def __init__(self, sample_rate: int = 44100):
        self.sample_rate = sample_rate
    
    def plot_waveform_comparison(self, original: np.ndarray,
                                reconstructed: np.ndarray,
                                title: str = "Waveform Comparison",
                                figsize: tuple = (14, 4)) -> None:
        """
        元波形と復元波形を並べてプロット
        
        Args:
            original: 元の信号
            reconstructed: 復元信号
            title: プロットタイトル
            figsize: 図サイズ (width, height)
        """
        # matplotlib で上下に並べたプロット
        # 時間軸は秒単位で表示
        pass
    
    def plot_spectrum_comparison(self, original: np.ndarray,
                                reconstructed: np.ndarray,
                                title: str = "Frequency Spectrum",
                                figsize: tuple = (14, 5)) -> None:
        """
        FFTスペクトラムを比較：対数スケール
        
        Args:
            original: 元の信号
            reconstructed: 復元信号
            title: プロットタイトル
            figsize: 図サイズ
        
        Details:
        - 周波数軸は対数スケール
        - dB スケール（20*log10()）で表示
        - 0～sample_rate/2 までの周波数範囲
        """
        pass
    
    def plot_spectrogram_comparison(self, original: np.ndarray,
                                   reconstructed: np.ndarray,
                                   title: str = "Spectrogram",
                                   figsize: tuple = (14, 6)) -> None:
        """
        スペクトログラムを並べてプロット
        
        Args:
            original: 元の信号
            reconstructed: 復元信号
            title: プロットタイトル
            figsize: 図サイズ
        
        Details:
        - librosa.stft() で STFT 変換
        - dB スケール（20*log10()）で表示
        - カラーマップ：viridis
        """
        pass
    
    def plot_compression_analysis(self, original: np.ndarray,
                                 compressed: np.ndarray,
                                 metrics: dict,
                                 algorithm_name: str,
                                 figsize: tuple = (16, 10)) -> None:
        """
        圧縮結果の総合分析プロット（2x3レイアウト）
        
        Args:
            original: 元の信号
            compressed: 圧縮波形
            metrics: メトリクス辞書 (SNR, THD等)
            algorithm_name: アルゴリズム名
            figsize: 図サイズ
        
        Layout:
        - (0,0): 元波形
        - (0,1): 圧縮波形
        - (0,2): メトリクス情報（テキスト）
        - (1,0): スペクトラム比較
        - (1,1): スペクトログラム比較
        - (1,2): 誤差波形
        """
        pass
```

---

### 6. ユニットテスト (`tests/test_compression.py`, `tests/test_audio_io.py`)

#### test_compression.py

```python
import pytest
import numpy as np
from src.compression.simple_fft import SimpleFftCompressor
from src.analysis.metrics import MetricsAnalyzer


class TestSimpleFftCompressor:
    
    @pytest.fixture
    def compressor(self):
        return SimpleFftCompressor(sample_rate=44100, frame_size=1152)
    
    def test_compress_sine_wave(self, compressor):
        """単純なサイン波（1kHz）を圧縮してSNRを確認"""
        # 生成：1秒間の1kHzサイン波
        duration = 1.0
        t = np.linspace(0, duration, int(44100 * duration), False)
        audio = 0.8 * np.sin(2 * np.pi * 1000 * t)
        
        # 圧縮：90%保持
        result = compressor.compress(audio, compression_ratio=0.9)
        
        # 検証
        assert result["compressed_audio"].shape == audio.shape
        assert "SNR" in result or SNRを計算
        # SNR は単純なサイン波なので比較的高いはず（20dB以上）
        pass
    
    def test_compression_ratio_effect(self, compressor):
        """圧縮率の変化でSNRがどう変わるか"""
        duration = 0.5
        t = np.linspace(0, duration, int(44100 * duration), False)
        audio = np.sin(2 * np.pi * 1000 * t)
        
        results = []
        for ratio in [0.1, 0.3, 0.5, 0.7, 0.9]:
            result = compressor.compress(audio, compression_ratio=ratio)
            results.append(result)
        
        # 圧縮率が高いほどSNRが高いことを確認
        pass
    
    def test_frame_boundary(self, compressor):
        """フレーム境界での処理が正しいか"""
        # frame_size * 2.5 個のサンプル
        audio = np.random.randn(compressor.frame_size * 2 + 500)
        
        result = compressor.compress(audio, compression_ratio=0.8)
        
        # 長さが同じか確認
        assert len(result["compressed_audio"]) == len(audio)
        pass
    
    def test_mono_stereo(self):
        """モノラル音声のみサポート（Phase 1）"""
        compressor = SimpleFftCompressor()
        audio = np.random.randn(10000)
        
        result = compressor.compress(audio, compression_ratio=0.8)
        
        assert result["compressed_audio"].shape == audio.shape
        pass


class TestMetricsAnalyzer:
    
    def test_snr_identical_signals(self):
        """同一信号のSNRが無限大に近いか"""
        signal = np.random.randn(10000)
        
        snr = MetricsAnalyzer.compute_snr(signal, signal)
        
        assert snr == np.inf
    
    def test_snr_with_noise(self):
        """ホワイトノイズ混入時のSNR計算"""
        signal = 0.8 * np.sin(2 * np.pi * 1000 * np.linspace(0, 1, 44100, False))
        noise = np.random.randn(len(signal)) * 0.1
        noisy_signal = signal + noise
        
        snr = MetricsAnalyzer.compute_snr(signal, noisy_signal)
        
        # SNR は正の値（dB）
        assert snr > 0
        # 概ね 18-20dB の範囲
        assert 15 < snr < 25
```

#### test_audio_io.py

```python
import pytest
import numpy as np
from src.audio_io import AudioIOManager
import os


class TestAudioIOManager:
    
    @pytest.fixture
    def manager(self):
        return AudioIOManager(sample_rate=44100)
    
    def test_generate_sine_wave(self, manager):
        """1kHz サイン波生成テスト"""
        audio = manager.generate_test_signal("sine", duration=1.0)
        
        assert audio.shape == (44100,)
        assert np.max(np.abs(audio)) < 1.0
        # スペクトラム確認：1kHz にピークがあるか
        pass
    
    def test_generate_multiple_sine(self, manager):
        """複数周波数サイン波生成テスト"""
        audio = manager.generate_test_signal("multiple_sine", duration=1.0)
        
        assert audio.shape == (44100,)
        # スペクトラムに 1k, 5k, 10k Hz のピークがあるか確認
        pass
    
    def test_generate_sweep(self, manager):
        """周波数スイープ生成テスト"""
        audio = manager.generate_test_signal("sweep", duration=2.0)
        
        assert audio.shape == (88200,)
        # スペクトログラムで時間に沿う周波数が増加していることを確認
        pass
    
    def test_generate_noise(self, manager):
        """ホワイトノイズ生成テスト"""
        audio = manager.generate_test_signal("noise", duration=1.0)
        
        assert audio.shape == (44100,)
        # 平均がほぼ0
        assert np.abs(np.mean(audio)) < 0.05
        # スペクトラムが平坦か確認
        pass
    
    def test_save_and_load(self, manager, tmp_path):
        """保存・読み込みの往復テスト"""
        # テスト信号生成
        original = manager.generate_test_signal("sine", duration=0.1)
        
        # 保存
        file_path = tmp_path / "test.wav"
        manager.save_audio(original, str(file_path))
        
        # 読み込み
        loaded, sr = manager.load_audio(str(file_path))
        
        # 検証
        assert sr == 44100
        assert len(loaded) == len(original)
        # ほぼ同じ値（WAV圧縮の影響を考慮）
        assert np.allclose(loaded, original, atol=1e-4)
```

---

## IMPLEMENTATION CONSTRAINTS

### コードスタイル
- **PEP 8** に準拠
- **Type hints** を全関数に付与
- **Docstrings** を全クラス・メソッドに記載（NumPyドキュメント形式）

### 依存ライブラリ
```
numpy>=1.24.0
scipy>=1.10.0
librosa>=0.10.0
soundfile>=0.12.0
matplotlib>=3.7.0
```

### エラーハンドリング
- 無効な入力値は `ValueError` を raise
- ファイル操作は `FileNotFoundError` を raise
- 数値計算エラー（NaN等）は適切に処理

### パフォーマンス目標
- 1秒の音声処理：< 1秒（開発PC環境）
- メモリ使用量：< 500MB（10秒の44.1kHz音声）

---

## VALIDATION CHECKLIST

Before submission, verify:

- [ ] すべての関数がType hintsを持つ
- [ ] すべてのクラス・メソッドがdocstringを持つ
- [ ] `pytest tests/` で全テストが PASS
- [ ] コードが PEP 8 に準拠（`black` でフォーマット可）
- [ ] ユニットテストカバレッジ > 80%
- [ ] SimpleFftCompressor が SNR 15-20dB を達成
- [ ] Jupyter Notebook `01_basic_fft.ipynb` で可視化が動作

---

## REFERENCES

**NumPy FFT**: https://numpy.org/doc/stable/reference/routines.fft.html  
**SciPy Signal**: https://docs.scipy.org/doc/scipy/reference/signal.html  
**Librosa**: https://librosa.org/doc/latest/  
**Matplotlib**: https://matplotlib.org/stable/contents.html

---

## NOTES

このタスクは Phase 1 であり、基本的なFFT圧縮の実装に焦点を当てています。Phase 2（MDCT）と Phase 3（心理音響モデル）は別の仕様書で定義されます。

Jupyter Notebook `01_basic_fft.ipynb` と組み合わせることで、実装と理解が並行して進みます。
