{# 1 時間ごと・ページごと・アクセス方法ごと・利用者の種類ごとの閲覧数。元データの最小の粒度。
   リクエストされた記事名（転送ページ）の違いは page_id にまとめる。page_id の無い行は入れない。
   新しい日だけを追記する。日の中は page_id の順に並べ、ページで検索するときに読む行グループを絞る。 #}
{{ config(materialized='incremental', incremental_strategy='append', on_schema_change='append_new_columns') }}

with cells as (
    select
        view_date,
        page_id,
        access_method,
        agent_type,
        source_sha256,
        unnest(regexp_extract_all(hourly, '[A-X][0-9]+')) as cell
    from {{ ref('stg_pageviews') }}
    where page_id is not null
    {% if is_incremental() %}
        and view_date > (select max(timezone('UTC', view_hour_at))::date from {{ this }})
    {% endif %}
),

counts as (
    select
        view_date,
        timezone('UTC', view_date + to_hours(ascii(cell[1]) - ascii('A'))) as view_hour_at,
        page_id,
        access_method,
        agent_type,
        source_sha256,
        cell[2:]::integer as views
    from cells
)

select view_hour_at, page_id, access_method, agent_type, sum(views)::integer as views, source_sha256
from counts
group by view_date, view_hour_at, page_id, access_method, agent_type, source_sha256
order by view_date, page_id, access_method, agent_type, view_hour_at
