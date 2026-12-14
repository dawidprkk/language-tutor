from tutor_api.export_openapi import OPENAPI_PATH, render_schema


def test_committed_openapi_is_up_to_date() -> None:
    committed = OPENAPI_PATH.read_text(encoding="utf-8")
    assert committed == render_schema(), (
        "packages/shared/openapi.json is out of date. "
        "Run: uv run python -m tutor_api.export_openapi"
    )
