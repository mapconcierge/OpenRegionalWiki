# OpenRegionalWiki

地域のオープンデータコンテンツをアーカイブしてきた [LocalWiki](https://localwiki.org/) に敬意を表するとともに、そのコンテンツ資産をアーカイブするためのポータルを試作してみました。

GitHub Issue Formsを入力画面、GitHub Actionsを公開パイプラインとして使う、地域オープンデータCMSです。地域の知識、GeoJSON、GPX、地図を使ったストーリーを、静的なGitHub Pagesとして公開します。公開コンテンツの標準ライセンスは **CC BY 4.0** です。

## 主な機能

- Issue Formから記事・地域・地理データ・メディア・ストーリーを投稿
- 必須項目、ライセンス、URL、GeoJSON、GPX、NGワードの自動検証
- 安全なYAML Front Matterを持つOKF形式Markdownの生成
- Markdown内HTMLのサニタイズと危険なURLスキームの除去
- 地域別一覧、ブラウザ内検索、JSON検索インデックス
- MapLibre GL JS 5系とOpenFreeMapベクタタイルによる地図表示
- `flyTo`、カメラ移動、レイヤー切替、強調表示を使うScrollytelling
- Actionsによるテスト、コンテンツ生成、Pagesへの自動デプロイ

## アーキテクチャ

```text
投稿者 → GitHub Issue Form
       → ingest-issue.yml
       → 検証 / モデレーション
       → content/region/<region>/<slug>/index.md + GeoJSON/GPX
       → mainへ自動コミット
       → pages.yml
       → Python静的サイトビルド
       → GitHub Pages
```

CMSと静的サイト生成はPython 3.12の `localwiki` パッケージにまとめています。Jinjaテンプレートと静的アセットは分離してあり、将来のREST API、GraphQL、多言語テンプレート、検索エンジンへの交換がしやすい構成です。ビルド時には機械利用可能な `index.json` も生成します。

## 最初のセットアップ

1. このリポジトリをGitHubへpushします。
2. GitHubの **Settings → Pages → Build and deployment → Source** を `GitHub Actions` にします。
3. リポジトリの既定ブランチを `main` にします。別名を使う場合は `.github/workflows/pages.yml` のpush対象も変更します。
4. **Settings → Actions → General → Workflow permissions** でActionsの書き込みを許可します。Issue取り込みには `contents: write` と `issues: write` が必要です。
5. `main` へのpush、または「GitHub Pagesへ公開」Workflowの手動実行で初回公開します。

追加のSecretsは不要です。Actionsが発行する短命な `GITHUB_TOKEN` とPagesのOIDCを使用します。外部サービスを将来追加する場合だけ、リポジトリまたはEnvironment Secretsを利用してください。

## ローカル開発

Python 3.12以上を用意し、仮想環境へインストールします。

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
pytest
orw validate
orw build
python -m http.server 8000 -d public
```

ブラウザで `http://localhost:8000/` を開きます。プロジェクトPagesと同じサブパスを確認する場合は `orw build --base-path OpenRegionalWiki` を使ってください。

## 投稿と公開の流れ

1. GitHubの **Issues → New issue → 地域情報を投稿する** を開きます。
2. 種別、タイトル、概要、地域ID、本文、ライセンスを入力します。記事IDと出典URLは任意です。
3. 必要に応じてGeoJSON、GPX、ストーリー設定を追加します。
4. Issueを作成すると `ingest-issue.yml` が起動します。
5. 検証に成功すると、記事とデータが `content/` に自動コミットされ、Issueに完了コメントが付きます。
6. そのcommitを契機に `pages.yml` が検証・ビルド・デプロイします。

入力エラー時は公開せず、修正箇所をIssueへコメントします。Issue本文を編集すると再検証されます。NGワード検出時は `moderation-required` ラベルを付け、管理者レビュー待ちにします。誤検出を解消する場合は本文または `config/blocklist.txt` を修正してIssueを再編集してください。

記事IDを省略すると、Issueの作成日時と番号から `YYYYMMDD-HHMMSS-<Issue番号>` 形式で自動生成します。同じ地域IDと記事IDの組み合わせは上書きできません。既存記事の修正は通常のPull Requestで `content/` を編集してください。これにより、投稿Issueによる意図しない既存データの置換を防ぎます。

## コンテンツ形式

記事は `content/region/<region>/<slug>/index.md` に置きます。`region` と `slug` は小文字英数字とハイフンのみ使用できます。

```yaml
---
type: article
title: 地域の記事
description: 一覧に表示する概要
region: tokyo-taito
license: CC-BY-4.0
source: https://example.jp/source
author: Contributor
tags: [歴史, 散策]
created: '2026-07-14'
updated: '2026-07-14'
slug: sample-article
geojson: data.geojson
gpx: route.gpx
thumbnail: https://example.jp/photo.jpg
---

Markdown本文
```

`type` は `region`, `article`, `geodata`, `media`, `story` のいずれかです。ローカルGeoJSON/GPXは記事と同じディレクトリに置きます。GeoJSONはPoint、LineString、Polygon、それぞれのMulti系、GeometryCollection、Feature、FeatureCollectionに対応します。

`source` は任意です。GeoJSONの作成・編集には [geojson.io](https://geojson.io/) の利用を推奨します。作成したJSONをIssue FormのGeoJSON欄へ貼り付けてください。

ストーリーはFront Matterの `story` 配列で指定します。

```yaml
story:
  - title: 最初の場所
    description: この場所の説明
    center: [139.75, 35.68]
    zoom: 15
    bearing: 20
    pitch: 45
```

スクロールでステップが表示領域に入ると地図カメラが移動します。`prefers-reduced-motion` を尊重し、MapLibreのessential animationは無効にしています。

## Actionsの役割

- `test.yml`: Pull Requestとmainへのpushでpytest、全コンテンツ検証、サイトビルドを実行します。
- `ingest-issue.yml`: `content-submission` ラベル付きIssueを解析し、検証、Markdown生成、commit、Issue通知を行います。
- `pages.yml`: mainを検証・ビルドし、公式Pages Artifact経由でデプロイします。リポジトリ名からGitHub Pagesのベースパスを自動判定します。

手動で全記事を検証するには `orw validate`、静的サイトを生成するには `orw build` を実行します。

## セキュリティと運用上の注意

- YAMLは `safe_load`、テンプレートは自動escape、Markdown出力は許可リスト方式でサニタイズします。
- URLはHTTP/HTTPSと安全な記事内相対パスだけを許可します。
- 地域IDと記事IDを厳格に制限し、パストラバーサルを防止します。
- GeoJSON/GPXは構文と基本構造を公開前に検証します。
- 外部URLの到達可否はビルドの再現性とSSRF回避のため自動取得せず、形式のみ検査します。リンク切れ確認が必要なら、許可ドメインを定義した別Workflowとして追加してください。
- NGワードリストはサンプルです。公開前に地域・組織のモデレーション方針に合わせて `config/blocklist.txt` を更新してください。
- 写真はIssueへバイナリ保存せずURL参照としています。投稿者が著作権、肖像権、位置情報、個人情報を確認してください。
- 公開済み記事には出典と投稿者を表示します。データ再利用者はCC BY 4.0に従って帰属表示を行ってください。

## ディレクトリ

```text
.github/ISSUE_TEMPLATE/   投稿フォーム
.github/workflows/        取り込み・テスト・Pages公開
config/                   モデレーション設定
content/                  OKF Markdown、GeoJSON、GPX、更新履歴
src/localwiki/            型付きPython CMSモジュール
static/                   CSS、検索、MapLibre連携
templates/                Jinjaページテンプレート
tests/                    自動テスト
```

ソースコードはリポジトリの [LICENSE](LICENSE) に従います。投稿コンテンツは各Front Matterに記載されたライセンスに従い、標準はCC BY 4.0です。
