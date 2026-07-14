# CODEX 実装指示書

## 地域オープンデータ CMS（LocalWiki on GitHub Pages）

## 目的

GitHub Pages・GitHub Actions を基盤とした、**LocalWiki
のような地域オープンデータ CMS** を実装してください。

本システムは、地域の知識・地理空間データ・ストーリーテリングを
**Creative Commons BY 4.0**
で公開・蓄積・再利用できることを目的とします。

CMS の入力には **GitHub Issue Forms** を利用し、投稿された情報を GitHub
Actions が自動処理して GitHub Pages へ公開します。

------------------------------------------------------------------------

# 基本アーキテクチャ

    Contributor
          │
          ▼
    GitHub Issue Forms
          │
          ▼
    GitHub Actions
          ├─ 入力検証
          ├─ NGワードチェック
          ├─ GeoJSON検証
          ├─ OKF(Open Knowledge Format) Markdown生成
          ├─ Static Site Build
          └─ GitHub PagesへDeploy
          │
          ▼
    GitHub Pages

------------------------------------------------------------------------

# 技術要件

-   GitHub Pages
-   GitHub Actions
-   GitHub Issue Forms
-   Hugo（他の静的サイトジェネレータでも可）
-   Python 3.12
-   MapLibre GL JS（最新版）
-   OpenFreeMap Vector Tiles
-   GeoJSON
-   GPX
-   Markdown
-   YAML

------------------------------------------------------------------------

# CMS仕様

投稿者は GitHub Issue Form から投稿する。

投稿例

-   地域紹介
-   店舗
-   観光地
-   歴史
-   イベント
-   ハイキングコース
-   GeoJSON
-   GPX
-   写真

GitHub Actions が投稿内容を自動処理する。

## 自動チェック

-   必須項目
-   Markdown生成
-   OKF準拠
-   ライセンス確認
-   URL検証
-   GeoJSON Validation
-   NGワードチェック
-   HTMLサニタイズ

NGワードが含まれる場合

-   Deploy停止
-   Issueへコメント
-   管理者レビュー待ち

問題なければ

-   Markdown生成
-   Git Commit
-   GitHub PagesへDeploy

------------------------------------------------------------------------

# Markdown仕様

Google が提唱する **Open Knowledge Format (OKF)** に準拠する。

すべての記事は YAML Front Matter を持つ。

例

``` yaml
---
type: article
title:
description:
region:
license: CC-BY-4.0
source:
author:
tags:
created:
updated:
geojson:
gpx:
thumbnail:
---
```

------------------------------------------------------------------------

# データモデル

-   Region
-   Article
-   GeoData
-   Media
-   Story

Region を起点として知識を整理する。

------------------------------------------------------------------------

# GeoData

GeoJSON を記事に関連付ける。

対応

-   Point
-   LineString
-   Polygon
-   Multi系

MapLibre GL JS により自動プレビューする。

------------------------------------------------------------------------

# Storytelling

MapLibre GL JS を利用し、

-   Scrollytelling
-   Camera Animation
-   FlyTo
-   Highlight
-   Layer切替

を実装する。

OpenFreeMap のベクタタイルを利用する。

------------------------------------------------------------------------

# ディレクトリ構成例

    content/
        region/
            japan/
                tokyo/
                    article.md
                    route.geojson
                    photos/

OKF の index.md と log.md を利用してナレッジを管理する。

------------------------------------------------------------------------

# 将来拡張

以下を追加しやすい設計とする。

-   REST API
-   GraphQL
-   全文検索
-   AIタグ付け
-   AI要約
-   多言語化
-   プラグイン方式
-   MapLibre以外への対応

------------------------------------------------------------------------

# GitHub Actions

Actionsでは以下を自動化する。

-   Markdown生成
-   OKF変換
-   GeoJSON Validation
-   NGワードチェック
-   Build
-   Deploy

Pythonスクリプトはモジュール化する。

------------------------------------------------------------------------

# セキュリティ

-   GitHub Secrets
-   HTMLサニタイズ
-   URL検証
-   Markdown Injection対策
-   外部リンクチェック

------------------------------------------------------------------------

# ライセンス

公開コンテンツは

**CC BY 4.0**

を基本とする。

Front Matter に必ず記録する。

------------------------------------------------------------------------

# 実装方針

-   保守性最優先
-   モジュール化
-   拡張性重視
-   ドキュメント整備
-   テスト自動化
-   型ヒント
-   コメント充実
-   GitHub Actions中心設計

完成後は README.md にセットアップ方法、運用方法、GitHub Actions
の動作、Issue Forms
の使い方、CMSの運用フローまで詳しく記載してください。
