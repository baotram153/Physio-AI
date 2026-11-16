"""Statement splitter for multi-statement SQL scripts (plan §3).

SQLAlchemy's asyncpg driver cannot run multi-statement scripts (prepared
statements accept exactly one command), so Alembic migrations that apply a
bundled schema — e.g. Procrastinate's queue DDL — must execute it one
statement at a time. This splitter understands the constructs that appear in
such scripts: line/block comments, single-quoted strings (with `''`
escaping), and dollar-quoted bodies (`$$ … $$`, `$tag$ … $tag$`).
"""

import re

_DOLLAR_TAG = re.compile(r"\$[A-Za-z_][A-Za-z0-9_]*\$|\$\$")


def split_sql_statements(sql: str) -> list[str]:
    """Split `sql` on statement-terminating semicolons, respecting comments,
    string literals, and dollar quoting. Returns non-empty statements with
    surrounding whitespace stripped."""
    statements: list[str] = []
    current: list[str] = []
    i = 0
    n = len(sql)

    def emit() -> None:
        statement = "".join(current).strip()
        if statement:
            statements.append(statement)
        current.clear()

    while i < n:
        char = sql[i]
        if sql.startswith("--", i):
            end = sql.find("\n", i)
            i = n if end == -1 else end
            continue
        if sql.startswith("/*", i):
            end = sql.find("*/", i + 2)
            i = n if end == -1 else end + 2
            continue
        if char == "$":
            match = _DOLLAR_TAG.match(sql, i)
            if match is not None:
                tag = match.group(0)
                end = sql.find(tag, match.end())
                if end == -1:
                    current.append(sql[i:])
                    i = n
                else:
                    current.append(sql[i : end + len(tag)])
                    i = end + len(tag)
                continue
        if char == "'":
            end = _string_literal_end(sql, i)
            current.append(sql[i : end + 1])
            i = end + 1
            continue
        if char == ";":
            emit()
            i += 1
            continue
        current.append(char)
        i += 1

    emit()
    return statements


def _string_literal_end(sql: str, start: int) -> int:
    """Index of the closing quote of the literal starting at `start`."""
    j = start + 1
    n = len(sql)
    while j < n:
        if sql[j] == "'":
            if sql.startswith("''", j):
                j += 2
                continue
            return j
        j += 1
    return n - 1
