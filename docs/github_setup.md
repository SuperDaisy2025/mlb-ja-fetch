# GitHub リポジトリ初回セットアップ手順

## 1. GitHub でリポジトリを作成

1. https://github.com/new を開く
2. 以下を設定：
   - **Repository name**: `mlb-japanese-players`
   - **Visibility**: `Private`
   - **Initialize this repository**: チェックしない（ローカルからプッシュするため）
3. 「Create repository」をクリック

---

## 2. ローカルでリポジトリを初期化してプッシュ

このファイル群を配置したフォルダで以下を実行：

```bash
# Git 初期化
git init

# ファイルをステージ
git add .

# 初回コミット
git commit -m "初回コミット: MLB日本人選手データ取得スクリプト v3.0"

# GitHub のリポジトリと紐付け（YOUR_USERNAME を自分のアカウント名に変更）
git remote add origin https://github.com/YOUR_USERNAME/mlb-japanese-players.git

# プッシュ
git branch -M main
git push -u origin main
```

---

## 3. .env ファイルを作成（ローカルのみ・コミット不要）

```bash
cp .env.example .env
# .env を編集して設定を入力
```

> `.env` は `.gitignore` に含まれているため、`git add .` しても GitHub にはアップロードされません。

---

## 4. コミットされていないことを確認

```bash
git status
```

以下が表示されれば OK（`.env` と `*.xlsx` が `Untracked` または `Ignored` になっていること）：

```
On branch main
nothing to commit, working tree clean
```

`.env` が `Changes not staged` に出てしまった場合：

```bash
git rm --cached .env
git commit -m ".env をトラッキングから除外"
```

---

## 5. 日常的な更新フロー

スクリプトや設定を変更したときは以下でコミット：

```bash
# 変更内容を確認
git diff

# ステージ
git add mlb_domo_fetch.py        # 変更したファイルだけ指定

# コミット（変更内容を具体的に書く）
git commit -m "fix: タイムアウト値を30秒に変更"

# プッシュ
git push
```

### コミットメッセージの書き方（推奨）

| プレフィックス | 使いどころ |
|---------------|-----------|
| `feat:` | 新機能追加 |
| `fix:` | バグ修正 |
| `chore:` | 設定・ドキュメント変更 |
| `refactor:` | 機能変更を伴わないコード整理 |

例：
```
feat: 千賀滉大を対象選手に追加
fix: プロキシ認証エラーのハンドリングを修正
chore: DAYS_BACK のデフォルト値を 7 に変更
```

---

## 6. 別の PC で使い始めるとき

```bash
# クローン
git clone https://github.com/YOUR_USERNAME/mlb-japanese-players.git
cd mlb-japanese-players

# ライブラリインストール
pip install -r requirements.txt

# .env を作成（GitHub にはないので毎回手動で作成が必要）
cp .env.example .env
# → .env を編集して設定を入力

# 実行
python mlb_domo_fetch.py
```

> `.env` は GitHub に保存されないため、別の PC では毎回 `.env.example` からコピーして設定を入力する必要があります。

---

## ファイル構成（最終）

```
mlb-japanese-players/          ← git管理
│
├── .gitignore                 ✅ コミット対象
├── .env.example               ✅ コミット対象（値は空欄）
├── requirements.txt           ✅ コミット対象
├── README.md                  ✅ コミット対象
├── CHANGELOG.md               ✅ コミット対象
├── mlb_domo_fetch.py          ✅ コミット対象
│
├── docs/
│   ├── setup.md               ✅ コミット対象
│   └── troubleshooting.md     ✅ コミット対象
│
├── .env                       🚫 .gitignore で除外（機密情報）
├── mlb_japanese_players.xlsx  🚫 .gitignore で除外（出力データ）
└── logs/                      🚫 .gitignore で除外（ログ）
    └── mlb_domo_fetch.log
```
