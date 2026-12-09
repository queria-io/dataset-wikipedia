"""公開中のバージョンに残る旧い表名と列名を、作業場のカタログ（FDL_WORKING）の中で新しい名前に付け替える。

日ごとの表と source_files は新しい行だけを追記する incremental で、pages は新しいダンプが出るまで
作り直さない。main.py の published_state も公開中の表から最後の日とダンプの日付を読む。付け替えないと、
旧い名前の表は drop_stale.py に消され、収録の最初の日から取り直すことになる。旧い名前が残っていれば付け替え、残っていなければ何もしない。
初回の公開の後に消す。
"""

import logging
import os

import duckdb

logger = logging.getLogger("pipelines")

#: (スキーマ, 旧い表名, 新しい表名)
TABLES: list[tuple[str, str, str]] = [
    ("pageviews", "daily", "views_by_page_daily"),
    ("pageviews", "hourly", "views_by_page_hourly"),
    ("pageviews", "daily_top", "top_pages_daily"),
    ("pageviews", "page", "pages"),
    ("pageviews", "source_file", "source_files"),
]
#: (スキーマ, 表名, 旧い列名, 新しい列名)。表名は TABLES で付け替えた後の名前
COLUMNS: list[tuple[str, str, str, str]] = [
    ("pageviews", "views_by_page_daily", "date", "view_date"),
    ("pageviews", "views_by_page_hourly", "hour", "view_hour_at"),
    ("pageviews", "top_pages_daily", "date", "view_date"),
    ("pageviews", "source_files", "url", "source_url"),
]


def _quoted(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def rename_published(working: str | None = None) -> list[str]:
    """付け替えた名前を「旧 -> 新」で返す。FDL_WORKING が無い（PR のビルド確認）ときは何もしない。"""
    working = working or os.environ.get("FDL_WORKING")
    if not working:
        return []
    con = duckdb.connect()
    try:
        con.execute("INSTALL ducklake; LOAD ducklake; INSTALL sqlite; LOAD sqlite;")
        escaped = working.replace("'", "''")
        con.execute(f"ATTACH 'ducklake:{escaped}' AS lake (META_TYPE 'sqlite', DATA_INLINING_ROW_LIMIT 0)")

        def tables(schema: str) -> set[str]:
            return {name for (name,) in con.execute(
                "SELECT table_name FROM duckdb_tables() WHERE database_name = 'lake' AND schema_name = ?", [schema]
            ).fetchall()}

        def columns(schema: str, table: str) -> set[str]:
            return {name for (name,) in con.execute(
                "SELECT column_name FROM duckdb_columns() WHERE database_name = 'lake' AND schema_name = ? AND table_name = ?",
                [schema, table],
            ).fetchall()}

        renamed = []
        con.execute("BEGIN")
        for schema, old, new in TABLES:
            names = tables(schema)
            if old in names and new not in names:
                con.execute(f"ALTER TABLE lake.{_quoted(schema)}.{_quoted(old)} RENAME TO {_quoted(new)}")
                renamed.append(f"{schema}.{old} -> {schema}.{new}")
        for schema, table, old, new in COLUMNS:
            names = columns(schema, table)
            if old in names and new not in names:
                con.execute(f"ALTER TABLE lake.{_quoted(schema)}.{_quoted(table)} RENAME COLUMN {_quoted(old)} TO {_quoted(new)}")
                renamed.append(f"{schema}.{table}.{old} -> {new}")
        con.execute("COMMIT")
        for line in renamed:
            logger.info("  付け替えた: %s", line)
        return renamed
    finally:
        con.close()
