# 🐳 Docker 完全統合ガイド

このプロジェクトは Docker を使用して、完全に隔離された開発環境で実行されます。

---

## 🚀 最速セットアップ（30秒）

```bash
make build && make up && make notebook
```

または、bash script を使う場合：

```bash
./docker-run.sh build && ./docker-run.sh up && ./docker-run.sh notebook
```

ブラウザが自動的に開き、Jupyter Lab にアクセスできます。

---

## 📋 セットアップ方法の比較

### 方法1: Make コマンド（推奨）

```bash
make build          # ビルド
make up             # 起動
make notebook       # Jupyter Lab 開始
make test           # テスト実行
make down           # 停止
```

**メリット**: シンプル、タイプ数が少ない

### 方法2: Shell スクリプト

```bash
./docker-run.sh build
./docker-run.sh up
./docker-run.sh notebook
./docker-run.sh test
./docker-run.sh down
```

**メリット**: 詳細な出力、colorized messages

### 方法3: Docker Compose 直接

```bash
docker-compose build
docker-compose up -d
docker-compose exec audio-compression-dev jupyter lab --ip=0.0.0.0 --port=8888
docker-compose exec audio-compression-dev pytest tests/ -v
docker-compose down
```

**メリット**: 完全な制御、カスタマイズ可能

---

## 📂 Docker ファイル構成

```
audio-compression-research/
├── Dockerfile              ← Python 3.11 + 全依存パッケージ
├── docker-compose.yml      ← マルチコンテナ設定
├── .dockerignore          ← ビルド時除外ファイル
├── docker-run.sh          ← Shell スクリプトヘルパー
├── Makefile               ← Make コマンドヘルパー
└── DOCKER_GUIDE.md        ← 詳細ガイド（このファイル）
```

---

## 🔧 Docker 環境の特徴

### 含まれるもの

✅ Python 3.11（slim イメージ）  
✅ NumPy, SciPy, Librosa（数値計算）  
✅ Jupyter Lab（対話開発）  
✅ pytest（テスト）  
✅ Black, Flake8（コード品質）  
✅ ffmpeg（音声処理）  
✅ Git（バージョン管理）  

### ボリューム（永続化）

| マウント | 説明 |
|---------|------|
| `.:/workspace` | ソースコード（双方向同期） |
| `jupyter-config:/root/.jupyter` | Jupyter 設定 |
| `python-cache:/root/.cache` | pip キャッシュ（高速化） |

### ネットワーク

- **audio-research-net**: メインのブリッジネットワーク
- **InfluxDB**: オプション（`--profile optional` で有効化）

---

## 🎯 典型的なワークフロー

### ワークフロー1: Jupyter Lab でのインタラクティブ開発

```bash
# セッション開始
make build && make up && make notebook

# → ブラウザで http://localhost:8888 が開く
# → notebooks/01_basic_fft.ipynb を実行
# → セルを実行しながら理解を進める

# セッション終了
make down
```

**使用シナリオ**: Phase 1 の FFT 圧縮アルゴリズムの実装と検証

### ワークフロー2: Claude Code + Docker

```bash
# コンテナ起動
make up

# ホストエディタで src/audio_io.py を編集
code src/audio_io.py

# コンテナ内で自動テスト
make test

# 変更を確認
make shell
# → root@container:/workspace$ python -c "from src.audio_io import AudioIOManager; print('OK')"

# 終了
make down
```

**使用シナリオ**: 仕様書に基づいた Claude Code 実装の検証

### ワークフロー3: テスト駆動開発

```bash
# コンテナ起動
make up

# ターミナル1: ウォッチモード（テスト自動実行）
while true; do make test; sleep 5; done

# ターミナル2: コード編集
make shell
# → edit src/compression/simple_fft.py
# → ターミナル1 でテスト結果が自動更新される

# 終了
make down
```

**使用シナリオ**: 実装中の継続的検証

### ワークフロー4: フルCI/CD パイプライン

```bash
# ビルド
make build

# テスト + カバレッジ
make test-coverage

# フォーマットチェック
make lint

# コードフォーマット（必要に応じて）
make format

# 本番デプロイ準備完了
```

---

## 💻 コマンドリファレンス

### セットアップ（最初の1回）

```bash
make build          # Docker イメージをビルド（5-10分）
```

### 起動・停止

```bash
make up             # コンテナ起動（バックグラウンド）
make down           # コンテナ停止
make clean          # コンテナ + ボリュームをクリア
make status         # ステータス確認
```

### 対話的な開発

```bash
make shell          # bash シェル
make python-shell   # Python REPL
make notebook       # Jupyter Lab
make logs           # ログ表示（フォローモード）
```

### テスト・品質保証

```bash
make test           # ユニットテスト実行
make test-coverage  # カバレッジ付き実行
make lint           # コード検査（flake8）
make format         # コード整形（black + isort）
```

### 便利なワンショット

```bash
make dev            # ビルド + 起動
make dev-notebook   # 起動 + Jupyter Lab 開始
make full-clean     # Docker 全リソース削除
```

---

## 🐛 トラブルシューティング

### Q: Jupyter Lab にアクセスできない

```bash
# トークンを確認
make logs | grep -i token

# または、ブラウザで直接アクセス
http://localhost:8888

# ポート 8888 が既に使用されている場合
docker-compose -f docker-compose.yml -p audio2 up -d
```

### Q: コンテナが起動しない

```bash
# ログを確認
make logs

# イメージを再ビルド
make clean
make build
make up
```

### Q: ディスク容量が足りない

```bash
# Docker のクリーンアップ
make full-clean

# または、手動で
docker system prune -a --volumes
```

### Q: メモリ不足エラー

Docker Desktop の設定で割り当てメモリを増やす：

**macOS/Windows**:
- Docker Desktop → Preferences → Resources → Memory: 4GB 以上

**Linux**:
```bash
# docker-compose.yml で制限を設定
services:
  audio-compression-dev:
    mem_limit: 4g
```

### Q: ファイルパーミッションエラー（Linux）

```bash
# ホストとコンテナのユーザーを同期
docker-compose exec audio-compression-dev bash -c "chown -R $(id -u):$(id -g) /workspace"
```

---

## 📊 パフォーマンス最適化

### イメージサイズ削減

```dockerfile
# Dockerfile で不要なパッケージを削除
RUN apt-get clean && rm -rf /var/lib/apt/lists/*
```

### ビルドキャッシュの活用

```bash
# キャッシュを使用（デフォルト）
make build

# キャッシュをスキップ
docker-compose build --no-cache
```

### ボリュームマウントの最適化

```yaml
# docker-compose.yml で cached オプション
volumes:
  - .:/workspace:cached  # macOS/Windows 高速化
```

---

## 🔐 セキュリティベストプラクティス

### イメージの署名

```bash
# イメージを署名（本番運用時）
docker trust sign audio-compression-research:latest
```

### 機密情報の管理

```bash
# .env ファイルで環境変数を管理
echo "JUPYTER_TOKEN=secure-token" > .env

# docker-compose.yml で参照
environment:
  - JUPYTER_TOKEN=${JUPYTER_TOKEN}
```

### ネットワーク隔離

```yaml
# docker-compose.yml でプライベートネットワーク
networks:
  audio-research-net:
    driver: bridge
    driver_opts:
      com.docker.network.bridge.name: audio-br0
```

---

## 🚀 高度な使用方法

### マルチステージビルド（本番向け）

```dockerfile
# Dockerfile で multi-stage build
FROM python:3.11 as base
# ... 依存インストール

FROM base as development
# ... 開発ツール追加

FROM base as production
# ... 本番設定（最小限）
```

使用：
```bash
docker-compose build --target production
```

### 複数コンテナの連携

```yaml
# docker-compose.yml で複数サービス
services:
  audio-compression-dev:
    # ... main service
  
  influxdb:
    # ... データベース
    profiles:
      - optional  # 必要時のみ起動
```

起動：
```bash
# メインのみ
make up

# オプション含む
docker-compose --profile optional up -d
```

### ローカル開発 vs コンテナ

```bash
# ローカルで Python を実行
python src/audio_io.py

# コンテナで実行
docker-compose exec audio-compression-dev python src/audio_io.py

# パフォーマンス比較
time python src/audio_io.py
time docker-compose exec audio-compression-dev python src/audio_io.py
```

---

## 📚 参考資料

- **Docker Official**: https://docs.docker.com/
- **Docker Compose**: https://docs.docker.com/compose/
- **Jupyter Docker**: https://jupyter-docker-stacks.readthedocs.io/
- **Best Practices**: https://docs.docker.com/develop/dev-best-practices/

---

## ✅ チェックリスト

初回セットアップ時の確認：

- [ ] Docker/Docker Compose がインストール済み
- [ ] `make build` でイメージビルド成功
- [ ] `make up` でコンテナ起動成功
- [ ] `make test` でテスト実行成功（全 PASS）
- [ ] `make notebook` で Jupyter Lab アクセス可能
- [ ] `notebooks/01_basic_fft.ipynb` が実行可能

---

## 💡 Tips & Tricks

### バックアップ・復元

```bash
# ボリュームをバックアップ
docker run --rm -v jupyter-config:/data -v $(pwd):/backup alpine tar czf /backup/jupyter-backup.tar.gz -C /data .

# 復元
docker run --rm -v jupyter-config:/data -v $(pwd):/backup alpine tar xzf /backup/jupyter-backup.tar.gz -C /data
```

### ログのクリーンアップ

```bash
# コンテナログをクリア
truncate -s 0 /var/lib/docker/containers/*/*-json.log
```

### リソース監視

```bash
# リアルタイムモニタリング
docker stats audio-compression-research
```

---

## 📞 サポート

問題が発生した場合の手順：

1. **ログを確認**: `make logs`
2. **リソースをクリア**: `make clean`
3. **再ビルド**: `make build`
4. **再起動**: `make up && make test`

---

**Happy Containerized Development! 🎉**

---

## 次のステップ

```bash
# 1. Docker 環境をセットアップ
make build

# 2. コンテナを起動
make up

# 3. テストを実行
make test

# 4. Jupyter Lab を開始
make notebook

# 5. Phase 1 の実装を開始
# → notebooks/01_basic_fft.ipynb を開く
# → SPEC_PHASE1.md で仕様を確認
# → Claude Code で実装
```

---

📖 詳細な開発ガイドは **GETTING_STARTED.md** を参照してください。
