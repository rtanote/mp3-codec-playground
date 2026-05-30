# 圧縮と復元の処理フロー

各フェーズの圧縮 (encode) と復元 (decode) の流れを図示します。
**注**: 本プロジェクトでは実ビットストリーム化までは行わず、「圧縮表現」は
スパースな (一部がゼロの) 周波数係数配列としてメモリ上に保持されます。

---

## 0. 3フェーズ比較 (全体像)

```mermaid
flowchart LR
    PCM[PCM 入力] --> P1[Phase 1<br/>FFT + 振幅選択]
    PCM --> P2[Phase 2<br/>MDCT + 振幅選択]
    PCM --> P3[Phase 3<br/>MDCT + 心理音響モデル]
    P1 --> OUT1[PCM 復元]
    P2 --> OUT2[PCM 復元]
    P3 --> OUT3[PCM 復元]

    style P1 fill:#bbe1f5
    style P2 fill:#b8e6b8
    style P3 fill:#f5d3b3
```

| | Phase 1 | Phase 2 | Phase 3 |
|---|---|---|---|
| 変換 | FFT (複素 N→N) | MDCT (実 N→N/2) | MDCT (実 N→N/2) |
| 窓 | Hann | サイン窓 (analysis + synthesis) | サイン窓 |
| ビン選択 | 振幅 top-X% | 振幅 top-X% | マスキング閾値超過 |
| 復元品質 | COLA | **TDAC (~10⁻¹³)** | TDAC + 知覚最適化 |
| SNR目標 | 15-20 dB | 20-25 dB | 25-30 dB |

---

## 1. Phase 1: SimpleFftCompressor

### 1-A. 圧縮 (encode)

```mermaid
flowchart TD
    A[PCM 入力<br/>shape=&#40;n_samples,&#41;] --> B[フレーム分割<br/>N=1152, hop=576, 50% overlap]
    B --> C[Hann 窓を適用<br/>x[n] *= w[n]]
    C --> D[FFT<br/>1152 サンプル → 1152 複素ビン]
    D --> E[振幅順にソート<br/>magnitude = |X[k]|]
    E --> F[上位 ratio × N ビンを保持<br/>他はゼロ]
    F --> G[エルミート対称ペア保持<br/>k と N-k は常にセット]
    G --> H[(スパース FFT 係数<br/>per frame: (1152,) complex)]

    style A fill:#fff3e0
    style H fill:#bbe1f5
```

**ポイント**: FFT結果は複素数で、実信号の場合 `X[k] = conj(X[N-k])` の
エルミート対称性がある。上位ビンを残す際に k と N-k をペアで保持しないと、
逆FFT後の波形が実数にならず複素ノイズが乗る。

### 1-B. 復元 (decode)

```mermaid
flowchart TD
    H[(スパース FFT 係数)] --> I[IFFT<br/>1152 複素 → 1152 実]
    I --> J[各フレームを保存]
    J --> K[オーバーラップ・アッド<br/>output[start:start+N] += frame]
    K --> L[元の長さに合わせてトリム]
    L --> M[PCM 出力]

    style H fill:#bbe1f5
    style M fill:#fff3e0
```

**COLA条件**: Hann窓 + 50%オーバーラップで `Σ_i w[n-iH] = 1`
となるため、analysis窓のみでも振幅は保たれる。

---

## 2. Phase 2: MdctCompressor

### 2-A. 圧縮 (encode)

```mermaid
flowchart TD
    A[PCM 入力] --> A2[両端に N/2 ゼロパディング<br/>境界の OLA を整える]
    A2 --> B[フレーム分割<br/>N=1152, hop=576 固定]
    B --> C[サイン窓 w[n] = sin&#40;π&#40;n+0.5&#41;/N&#41;<br/>を analysis 側で適用]
    C --> D[MDCT<br/>1152 実 → **576** 実係数]
    D --> E[振幅順にソート]
    E --> F[上位 ratio × M ビンを保持<br/>他はゼロ]
    F --> H[(スパース MDCT 係数<br/>per frame: (576,) real)]

    style A fill:#fff3e0
    style H fill:#b8e6b8
```

**ポイント**:
- 出力は **実数 576 個** (FFTの複素 1152 個と情報量はほぼ同等)
- エルミート対称性が無い分、ビン選択がシンプル
- MDCT行列 `C[k,n] = cos(π/M × (n + M/2 + 0.5)(k + 0.5))` は初期化時に
  事前計算し、各フレームは行列×ベクトル積1回で済む

### 2-B. 復元 (decode)

```mermaid
flowchart TD
    H[(スパース MDCT 係数)] --> I[IMDCT<br/>576 → 1152, スケール 4/N]
    I --> J[サイン窓を synthesis 側で適用]
    J --> K[オーバーラップ・アッド]
    K --> L[パディングをトリム]
    L --> M[PCM 出力]

    style H fill:#b8e6b8
    style M fill:#fff3e0
```

**TDAC (Time-Domain Aliasing Cancellation)**:

```
Princen-Bradley 条件: w[n]² + w[n+N/2]² = 1

サイン窓は満たす:
  w[n] = sin(π(n+0.5)/N)
  → w[n+N/2] = sin(π(n+0.5)/N + π/2) = cos(π(n+0.5)/N)
  → w[n]² + w[n+N/2]² = sin²+cos² = 1  ✓
```

IMDCT 単独の出力には時間領域エイリアシング (信号の鏡像) が含まれるが、
analysis/synthesis 両方の窓を通して 50% OLA すると、隣接フレームの
エイリアシングが**完全に相殺**される。

→ `compression_ratio=1.0` で誤差 ~10⁻¹³ の完全再構成。

---

## 3. Phase 3: PsychoacousticCompressor

### 3-A. 圧縮 (encode) — 心理音響モデル統合

```mermaid
flowchart TD
    A[PCM 入力] --> B[フレーム分割 + サイン窓 + MDCT<br/>Phase 2 と同じ]
    B --> C[MDCT 係数: 576 個]
    C --> D[dB SPL に変換<br/>96 + 20·log₁₀&#40;|X[k]|&#41;]

    D --> E1[ATH 計算<br/>Painter-Spanias 近似式]
    D --> E2[Bark 距離行列<br/>Δz = z_i - z_j]
    E2 --> E3[スプレッディング関数<br/>SF&#40;Δz&#41; 15.81+7.5&#40;dz+0.474&#41;-17.5√…]
    E3 --> E4[マスカー寄与<br/>X[j]_dB + SF - 6 dB]

    E1 --> F[グローバルマスキング閾値<br/>max&#40;ATH, max_j_寄与&#41;]
    E4 --> F

    D --> G[判定: 信号レベル > 閾値 + offset ?]
    F --> G
    G -- Yes --> K[係数を保持]
    G -- No --> Z[ゼロ化&#40;マスクされた&#41;]
    K --> H[(スパース MDCT 係数)]
    Z --> H

    style A fill:#fff3e0
    style F fill:#ffe0a8
    style H fill:#f5d3b3
```

**Phase 2との違い**: ビン選択基準が「振幅上位」から「**聴覚モデルで知覚可能な
レベルを超えたもの**」に変わる。低音や高音で聴き取れない成分は、
振幅が大きくても削れる場合がある (逆に、振幅が小さくても3-4 kHz帯の
重要成分は残る)。

### 3-B. 復元 (decode)

```mermaid
flowchart TD
    H[(スパース MDCT 係数)] --> I[IMDCT + サイン窓 + OLA<br/>Phase 2 と同じ復元処理]
    I --> M[PCM 出力]

    style H fill:#f5d3b3
    style M fill:#fff3e0
```

**復元側はPhase 2と完全に同じ**。心理音響モデルはエンコーダ側だけの仕事
(これがMP3デコーダがエンコーダより遥かに軽い理由)。

### 3-C. ターゲットビットレートモード (VBR)

```mermaid
flowchart LR
    A[target_bitrate_kbps] --> B[二分探索<br/>低=-80 dB, 高=+200 dB]
    B --> C[mid = 中央値]
    C --> D[mid で推定ビットレート計算]
    D --> E{推定 > target?}
    E -- Yes<br/>もっと削る --> F[low = mid]
    E -- No<br/>余裕がある --> G[high = mid]
    F --> H{20回?}
    G --> H
    H -- No --> C
    H -- Yes --> I[最終 threshold_offset_db]
    I --> J[フルパイプライン実行]

    style A fill:#fff3e0
    style J fill:#f5d3b3
```

---

## 4. データ形状サマリ

`frame_size=1152` の場合、1フレームあたり:

| 段階 | Phase 1 (FFT) | Phase 2/3 (MDCT) |
|---|---|---|
| 入力フレーム | (1152,) float | (1152,) float |
| 周波数係数 (圧縮表現) | (1152,) **complex** | (576,) **real** |
| 独立した実数値の数 | ~1154 (DC/Nyquist含む) | 576 |
| ビン選択後の保持率 | top X% (ペア保持) | top X% (Phase 2) / 閾値超過 (Phase 3) |
| 復元フレーム | (1152,) float | (1152,) float |

1秒の 44.1 kHz mono オーディオ (44100 サンプル):
- フレーム数: 約 76 (hop=576)
- Phase 1 圧縮表現の総容量: 76 × 1152 = **87,552 複素値**
- Phase 2/3 圧縮表現の総容量: 76 × 576 = **43,776 実値**

→ 同等の情報量を保持しつつ、Phase 2/3 のほうが扱う配列が単純で量子化しやすい。

---

## 5. オーバーラップ・アッド (OLA) の動作イメージ

```
時間軸:    [0]----[N/2]---[N]----[3N/2]--[2N]---[5N/2]---[3N]...

frame 0:   ████████████
                       hop=N/2
frame 1:        ████████████
                              hop
frame 2:             ████████████
frame 3:                  ████████████

OLA出力:   ████████████████████████████████████
            ↑ 各サンプルは 2 フレームの寄与の和 (中央領域)
```

`compression_ratio=1.0` でこの和が原信号にぴったり一致する条件:
- Phase 1 (Hann + 50%): COLA条件 `Σ w[n-iH] = 1`
- Phase 2/3 (サイン窓 + 50%): TDAC `w[n]² + w[n+N/2]² = 1`

---

## 6. ノートブックでの可視化対応

| ノートブック | 関連する図 |
|---|---|
| `01_basic_fft.ipynb` | §1 (FFT全体), §1-A (encode), §1-B (decode) |
| `02_mdct_analysis.ipynb` | §2 (MDCT), §2-A/B, §5 (OLA), TDAC 検証セル |
| `03_psychoacoustic.ipynb` | §3 (心理音響), ATH曲線, Barkスケール, SF, マスキング曲線, §3-C (VBR) |
