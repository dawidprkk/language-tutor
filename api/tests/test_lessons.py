from fastapi.testclient import TestClient

from tutor_api.main import app
from tutor_core.stories import get_story

client = TestClient(app)


def test_sample_lesson():
    response = client.get("/lessons/sample", params={"language": "de"})
    assert response.status_code == 200
    data = response.json()
    story = get_story("de")
    assert data["story_id"] == story.id
    assert data["language"] == "de"
    assert data["title"] == story.title
    assert data["level"] == story.level.value
    assert "".join(t["text"] + t["whitespace"] for t in data["tokens"]) == story.body
    assert set(data["tokens"][0]) == {"text", "lemma", "is_word", "whitespace"}


def test_unknown_language_is_404():
    assert client.get("/lessons/sample", params={"language": "xx"}).status_code == 404


def test_missing_language_is_422():
    assert client.get("/lessons/sample").status_code == 422
