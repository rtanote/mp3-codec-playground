FROM python:3.11-slim-bookworm

# 環境変数設定
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# 作業ディレクトリ設定
WORKDIR /workspace

# システムパッケージの更新とインストール
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    git \
    curl \
    ffmpeg \
    libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

# Python依存パッケージのインストール
COPY requirements.txt .
RUN pip install --upgrade pip setuptools wheel && \
    pip install -r requirements.txt

# 開発用追加パッケージ
RUN pip install \
    jupyter \
    jupyterlab \
    black \
    flake8 \
    isort \
    pytest \
    pytest-cov \
    ipython

# ポート公開（Jupyter Lab用）
EXPOSE 8888

# デフォルトコマンド：Jupyter Lab起動
CMD ["jupyter", "lab", "--ip=0.0.0.0", "--port=8888", "--no-browser", "--allow-root"]
