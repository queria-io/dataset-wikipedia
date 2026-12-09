-- 上位の表は 1 日 1,000 行。足りない日があれば止める
select view_date, count(*) as n
from {{ ref('top_pages_daily') }}
group by view_date
having count(*) <> 1000
