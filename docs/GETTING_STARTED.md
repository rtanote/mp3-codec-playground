# Audio Compression Research - プロジェクト開始ガイド

## 📋 プロジェクト概要

このプロジェクトは、MP3などの周波数領域音声圧縮アルゴリズムをPythonで段階的に実装し、理解するための研究プロジェクトです。

**特徴**:
- ✅ SPEC形式の詳細仕様書ベース
- ✅ Claude Codeで直接実装可能
- ✅ バージョン管理（Git）対応
- ✅ Jupyter Notebookでのリアルタイムビジュアライズ
- ✅ 段階的な実装（Phase 1→2→3）

---

## 🗂️ ファイル構成

```
audio-compression-research/
│
├── 📄 SPEC.md                    ← 詳細仕様書（全体設計）
├── 📄 SPEC_PHASE1.md             ← Phase 1 実装仕様（Claude Code用）
├── 📄 README.md                  ← プロジェクト説明
│
├── src/                           ← ソースコード
│   ├── __init__.py
│   ├── audio_io.py               ← 実装対象（Phase 1）
│   ├── frequency_transform.py    ← 実装対象（Phase 1）
│   ├── compression/
│   │   ├── __init__.py
│   │   ├── simple_fft.py         ← 実装対象（Phase 1）
│   │   ├── mdct_based.py         ← 実装対象（Phase 2）
│   │   └── psychoacoustic.py     ← 実装対象（Phase 3）
│   └── analysis/
│       ├── __init__.py
│       ├── metrics.py            ← 実装対象（Phase 1）
│       └── visualization.py      ← 実装対象（Phase 1）
│
├── notebooks/                     ← Jupyter Notebook（検証・可視化用）
│   ├── 01_basic_fft.ipynb        ← Phase 1 検証用（別途作成）
│   ├── 02_mdct_analysis.ipynb    ← Phase 2 検証用
│   ├── 03_psychoacoustic.ipynb   ← Phase 3 検証用
│   └── 04_comparison.ipynb       ← 各段階の比較
│
├── tests/                         ← ユニットテスト
│   ├── __init__.py
│   ├── test_audio_io.py          ← 実装対象（Phase 1）
│   ├── test_frequency_transform.py
│   ├── test_compression.py       ← 実装対象（Phase 1）
│   └── test_analysis.py
│
├── data/
│   └── samples/                  ← テスト用音声ファイル
│
├── requirements.txt              ← 依存パッケージ一覧
├── setup.py                      ← パッケージ設定
├── init.sh                       ← 初期化スクリプト
└── .gitignore                    ← Git除外ファイル設定
```

---

## 🚀 クイックスタート

### 1️⃣ **環境構築**

```bash
# リポジトリをクローン or ダウンロード
cd audio-compression-research

# Python仮想環境を作成
python3 -m venv venv

# 仮想環境を有効化
source venv/bin/activate          # macOS/Linux
# or
venv\Scripts\activate             # Windows

# 依存パッケージをインストール
pip install -r requirements.txt
```

### 2️⃣ **実装フロー（Claude Code利用）**

#### Phase 1: SimpleFftCompressor 実装

```
STEP 1: 仕様書確認
  └─→ SPEC_PHASE1.md を読む

STEP 2: Claude Code で実装
  ├─ src/audio_io.py (AudioIOManager クラス)
  ├─ src/frequency_transform.py (FrequencyTransform クラス)
  ├─ src/compression/simple_fft.py (SimpleFftCompressor クラス)
  ├─ src/analysis/metrics.py (MetricsAnalyzer クラス)
  ├─ src/analysis/visualization.py (Visualizer クラス)
  └─ tests/test_*.py (ユニットテスト)

STEP 3: テスト実行と検証
  └─→ pytest tests/ -v

STEP 4: Jupyter で可視化
  └─→ jupyter notebook notebooks/01_basic_fft.ipynb
```

### 3️⃣ **Jupyter Notebook で検証**

```bash
# Jupyter サーバー起動
jupyter notebook

# ブラウザで以下にアクセス
# http://localhost:8888/notebooks/

# notebooks/01_basic_fft.ipynb で Phase 1 の結果を確認
```

---

## 📖 各ドキュメント詳細

### **SPEC.md** （プロジェクト全体の仕様）

- プロジェクト概要と目的
- システムアーキテクチャ
- Phase 1, 2, 3 の各アルゴリズム説明
- 解析・ビジュアライズ仕様
- 依存関係と環境設定
- 開発段階とマイルストーン

→ **用途**: 全体像を理解する / アーキテクチャ設計を確認

---

### **SPEC_PHASE1.md** （Phase 1 実装仕様）

SPEC形式（Key Information Reference Outline）の詳細仕様書：

- **OBJECTIVE**: 実装の目的
- **DELIVERABLES**: 成果物の詳細リスト
- **SPECIFICATIONS**: 各クラスの完全な設計
  - 関数署名
  - 入出力仕様
  - 実装詳細（疑似コード含）
- **IMPLEMENTATION CONSTRAINTS**: コードスタイル、エラーハンドリング
- **VALIDATION CHECKLIST**: チェックリスト

→ **用途**: Claude Code での直接実装 / 完全性を確認

---

### **README.md** （クイックリファレンス）

- プロジェクト概要（簡潔版）
- ディレクトリ構成
- セットアップ手順
- 使用方法

→ **用途**: 最初に読む / 全体像をさっぱり把握

---

## 🔧 実装ステップの詳細

### Phase 1 実装対象ファイル（全6つ）

```
1. src/audio_io.py
   └─ AudioIOManager クラス
      ├─ load_audio()              # 音声ファイル読み込み
      ├─ save_audio()              # WAV保存
      └─ generate_test_signal()    # テスト信号生成（sine, sweep等）

2. src/frequency_transform.py
   └─ FrequencyTransform クラス
      ├─ apply_window()            # 窓関数適用
      ├─ get_window_function()     # 窓関数生成
      ├─ fft_transform()           # FFT実行
      └─ ifft_transform()          # 逆FFT実行

3. src/compression/simple_fft.py
   └─ SimpleFftCompressor クラス
      ├─ compress()                # メイン処理
      ├─ _frame_audio()            # フレーム分割
      ├─ _frequency_filter()       # 周波数フィルタリング
      └─ _overlap_add()            # オーバーラップ・アッド

4. src/analysis/metrics.py
   └─ MetricsAnalyzer クラス
      ├─ compute_snr()             # SNR計算
      ├─ compute_frequency_error() # 周波数誤差
      └─ compute_spectrogram_distance() # スペクトログラム距離

5. src/analysis/visualization.py
   └─ Visualizer クラス
      ├─ plot_waveform_comparison()     # 波形比較
      ├─ plot_spectrum_comparison()     # スペクトラム比較
      ├─ plot_spectrogram_comparison()  # スペクトログラム比較
      └─ plot_compression_analysis()    # 総合分析

6. tests/test_*.py
   ├─ TestSimpleFftCompressor        # 圧縮テスト
   ├─ TestMetricsAnalyzer           # 指標計算テスト
   └─ TestAudioIOManager            # I/Oテスト
```

---

## 📊 期待される成果物

### Phase 1 完了時点での目標

```
✅ SimpleFftCompressor が以下を実装
   ├─ 周波数領域での圧縮比率制御（0～100%）
   ├─ オーバーラップ・アッドによるフレーム連結
   └─ SNR 15～20dB を達成

✅ 以下のビジュアライズが可能
   ├─ 波形の時間領域比較
   ├─ スペクトラムの周波数領域比較
   ├─ スペクトログラムの時間-周波数比較
   └─ 総合的な品質指標表示

✅ ユニットテスト
   ├─ 全テストが PASS
   └─ カバレッジ > 80%
```

---

## 🎯 使い方のポイント

### **SPEC_PHASE1.md を読む際のポイント**

1. **OBJECTIVE セクション**: 実装の最終ゴール
2. **DELIVERABLES セクション**: 何を実装するか（全体像）
3. **SPECIFICATIONS セクション**: 各クラスの詳細
   - クラス定義
   - メソッド署名
   - 入出力仕様
   - **実装詳細**（ここが最重要）
4. **VALIDATION CHECKLIST**: 完成判定基準

### **Claude Code での実装フロー**

```
1. SPEC_PHASE1.md を全部読む
   ↓
2. 1つのクラスを選ぶ（例：AudioIOManager）
   ↓
3. そのクラスの SPECIFICATIONS セクションをコピー
   ↓
4. Claude Code に以下を指示：
   "以下のSPEC仕様に基づいて、AudioIOManager クラスを実装してください:
    [SPEC内容をペースト]"
   ↓
5. 実装されたコードを src/audio_io.py に保存
   ↓
6. テストを実行：pytest tests/test_audio_io.py -v
   ↓
7. 次のクラスへ移行
```

---

## 📝 バージョン管理（Git）

### コミットガイドライン

```bash
# Phase 1 を開始
git add .
git commit -m "feat: Initialize Phase 1 project structure"

# SimpleFftCompressor 実装完了
git commit -m "feat: Implement SimpleFftCompressor with FFT compression"

# テスト追加
git commit -m "test: Add unit tests for SimpleFftCompressor"

# ドキュメント更新
git commit -m "docs: Update progress in SPEC.md"
```

---

## 🔍 トラブルシューティング

### ImportError: librosa module not found

```bash
pip install librosa
```

### pytest が見つからない

```bash
pip install pytest
```

### Jupyter で kernel が起動しない

```bash
python3 -m ipykernel install --user
```

---

## 📚 参考リンク

- **NumPy FFT**: https://numpy.org/doc/stable/reference/routines.fft.html
- **SciPy Signal Processing**: https://docs.scipy.org/doc/scipy/reference/signal.html
- **Librosa**: https://librosa.org/doc/latest/
- **Matplotlib**: https://matplotlib.org/
- **MP3仕様参考**: https://github.com/rbrito/lame (LAME MP3 encoder)

---

## ✨ プロジェクトの特色

1. **段階的学習**
   - Phase 1: 基本のFFT圧縮
   - Phase 2: MDCT（より高度）
   - Phase 3: 心理音響モデル（最先端）

2. **ビジュアライズ重視**
   - FM音響の知識が直結
   - スペクトラムで直感的に理解
   - Jupyter で即座に検証

3. **本物のコード**
   - 使い捨てではなく資産化
   - バージョン管理で成長を追跡
   - テスト駆動で品質確保

4. **実装可能な仕様**
   - SPEC形式で完全な設計
   - Claude Code で直接実装
   - チェックリストで完成判定

---

## 📞 質問・相談

各フェーズで実装に詰まった場合：

1. **SPEC_PHASE1.md** の「実装詳細」セクションを再確認
2. **SPEC.md** で概念を再学習
3. **参考リンク**で公式ドキュメント確認
4. **テストケース**から逆に実装仕様を推測

---

## 🎓 期待される学習成果

✅ 周波数領域での圧縮の基本概念  
✅ FFT・IFFT の実践的な使用方法  
✅ 窓関数とオーバーラップ・アッドの役割  
✅ 心理音響モデルの必要性  
✅ MP3 アルゴリズムの深い理解  

---

**Happy Coding! 🚀**

質問があれば、各ドキュメントのリファレンスセクションか、実装中に SPEC_PHASE1.md の該当部分を参照してください。
