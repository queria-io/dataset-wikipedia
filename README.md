# Wikipedia 日本語版のページビュー

日本語版 Wikipedia の記事ごとの閲覧数を、SQL で検索・集計できるテーブルにしたデータセットです。Wikimedia が公開する Pageview complete dumps から日本語版の行を取り出し、1 時間ごと・アクセス方法ごとに、人のアクセスと bot と判定されたアクセスを分けて収録しています。毎日、前日分を追加します。

## 出典と利用条件

| 原典 | テーブル |
| --- | --- |
| [Pageview complete dumps](https://dumps.wikimedia.org/other/pageview_complete/readme.html)（`pageviews-<日付>-user.bz2`・`pageviews-<日付>-automated.bz2`） | `pageviews.views_by_page_hourly`・`pageviews.views_by_page_daily`・`pageviews.top_pages_daily` |
| [日本語版 Wikipedia のデータベースダンプ](https://dumps.wikimedia.org/jawiki/latest/)（`jawiki-<日付>-page.sql.gz`） | `pageviews.pages`、`pageviews.top_pages_daily` の記事名 |

- Pageview complete dumps は [CC0](https://creativecommons.org/publicdomain/zero/1.0/) で提供されています
- 記事名はデータベースダンプから取っています。Wikipedia の内容は [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.ja) で提供されています。記事名を含めて使うときは、出典として「Wikipedia 日本語版」と書き、Queria が加工したものであることを明記してください

## テーブル

| テーブル | 内容 |
| --- | --- |
| `pageviews.views_by_page_hourly` | 1 行が 1 時間・1 ページ・1 アクセス方法・人か bot か の組の閲覧数。元データの最も細かい粒度（1 日約 1,100 万行） |
| `pageviews.views_by_page_daily` | 1 行が 1 日・1 ページ。人のアクセスの閲覧数と、アクセス方法ごとの内訳、bot と判定されたアクセスの数（1 日約 140 万行） |
| `pageviews.top_pages_daily` | 1 日ごとの閲覧数（人のアクセス）の上位 1,000 記事。記事名つき |
| `pageviews.pages` | 1 行が 1 ページ。ページ ID・名前空間・記事名。記事名から `page_id` を引くのに使う |
| `pageviews.source_files` | 1 行が取得した 1 つのダンプのファイル。URL・取得日時・sha256。`pages`・`views_by_page_hourly` の `source_sha256` で結合できる |

収録は 2026 年 10 月 1 日からです。

## 使い方

記事の 1 日ごとの閲覧数の推移:

```sql
SELECT d.view_date, d.views, d.automated_views
FROM wikipedia.pageviews.views_by_page_daily AS d
JOIN wikipedia.pageviews.pages AS p USING (page_id)
WHERE p.namespace = 0 AND p.title = '富士山'
ORDER BY d.view_date;
```

1 日のうち何時に読まれているか（日本時間）:

```sql
SELECT hour(h.view_hour_at AT TIME ZONE 'Asia/Tokyo') AS hour_jst, h.access_method, sum(h.views) AS views
FROM wikipedia.pageviews.views_by_page_hourly AS h
WHERE h.page_id = (SELECT page_id FROM wikipedia.pageviews.pages WHERE namespace = 0 AND title = '富士山')
  AND h.agent_type = 'user'
GROUP BY ALL
ORDER BY hour_jst, h.access_method;
```

その日よく読まれた記事:

```sql
SELECT rank, title, views
FROM wikipedia.pageviews.top_pages_daily
WHERE view_date = DATE '2026-11-05'
ORDER BY rank
LIMIT 20;
```

`views_by_page_hourly` と `views_by_page_daily` は大きいので、`page_id` と日付で絞ってから集計してください。

## 閲覧数の数え方

- 閲覧数は Wikimedia の[ページビューの定義](https://meta.wikimedia.org/wiki/Research:Page_view)に従います。同じ人が何度読んでも、読んだ回数だけ数えます
- `agent_type` の `user` は人のアクセス、`automated` は Wikimedia が bot と判定したアクセスです。自分から bot と名乗るクローラー（spider）は元データに含まれていません
- `access_method` は `desktop`（PC のブラウザ）、`mobile-web`（モバイルのブラウザ）、`mobile-app`（公式アプリ）です
- 時刻と日付は UTC です。`view_hour_at` は 1 時間の始まりの時刻（`TIMESTAMP WITH TIME ZONE`）で、日本時間にするときは `view_hour_at AT TIME ZONE 'Asia/Tokyo'` にします。`views_by_page_daily` の `view_date` は UTC の日付なので、日本時間の 9 時から翌日 9 時までの閲覧数です

## ページと記事名

- 元データの 1 行は「リクエストされた記事名」と、転送を解決した「転送先のページの `page_id`」を持ちます。このデータセットは `page_id` ごとに合計しているので、転送ページ経由の閲覧（「!」から「感嘆符」など）は転送先のページに含まれます
- `page_id` を解決できなかったリクエスト（存在しない記事名や特別ページなど、閲覧数の約 1%）は入れていません
- `pages` はデータベースダンプ（月 2 回）の時点のページです。転送ページは入れていません。ダンプより後に作られたページ・削除されたページは `pages` にありません。ダンプより後に改名されたページは古い記事名のままです
- 記事名の空白は `_` です（「Call of Duty」は `Call_of_Duty`）。`pages.title` は名前空間の接頭辞を除いた名前で、記事は `namespace = 0` です
- `top_pages_daily` は記事（`namespace = 0`）だけで、メインページを除きます。`pages` に無いページは、その日いちばん多くリクエストされた記事名にしています

## ライセンス

このリポジトリのコードのライセンスは [MIT](LICENSE.md) です。データには適用されません。データの利用条件は、出典の説明を確認してください。
