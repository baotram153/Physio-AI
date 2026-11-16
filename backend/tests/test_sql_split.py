"""SQL splitter unit tests (plan §9 task 6 — the Procrastinate schema
migration relies on the splitter being correct for dollar-quoted DDL)."""

from app.db.sql_split import split_sql_statements


def test_plain_statements() -> None:
    sql = "CREATE TABLE a (id int);\nCREATE TABLE b (id int);\n"
    assert split_sql_statements(sql) == ["CREATE TABLE a (id int)", "CREATE TABLE b (id int)"]


def test_dollar_quoted_body_with_semicolons_stays_whole() -> None:
    sql = "DO $$\nBEGIN\n  RAISE NOTICE 'x';\nEND\n$$;\nSELECT 1;"
    assert split_sql_statements(sql) == [
        "DO $$\nBEGIN\n  RAISE NOTICE 'x';\nEND\n$$",
        "SELECT 1",
    ]


def test_tagged_dollar_quotes() -> None:
    sql = (
        "CREATE FUNCTION f() RETURNS void AS $body$\nBEGIN\n  PERFORM 1;\nEND;\n"
        "$body$ LANGUAGE plpgsql;"
    )
    assert split_sql_statements(sql) == [
        "CREATE FUNCTION f() RETURNS void AS $body$\nBEGIN\n  PERFORM 1;\nEND;\n"
        "$body$ LANGUAGE plpgsql"
    ]


def test_string_literals_with_quotes_and_semicolons() -> None:
    sql = "INSERT INTO t VALUES ('a;b', 'it''s');\n-- comment; with semicolon\nSELECT 2;"
    assert split_sql_statements(sql) == [
        "INSERT INTO t VALUES ('a;b', 'it''s')",
        "SELECT 2",
    ]


def test_line_and_block_comments_ignored() -> None:
    sql = "SELECT 1; /* block; comment */ SELECT 2; -- trailing\n"
    assert split_sql_statements(sql) == ["SELECT 1", "SELECT 2"]


def test_trailing_statement_without_semicolon_is_kept() -> None:
    assert split_sql_statements("SELECT 1; SELECT 2") == ["SELECT 1", "SELECT 2"]


def test_empty_and_comment_only_input() -> None:
    assert split_sql_statements("") == []
    assert split_sql_statements("-- nothing\n/* here */") == []


def test_dollar_sign_inside_string_literal() -> None:
    sql = "INSERT INTO t VALUES ('$$ not a quote;');"
    assert split_sql_statements(sql) == ["INSERT INTO t VALUES ('$$ not a quote;')"]
