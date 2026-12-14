from fastapi.testclient import TestClient

from tutor_api.main import app

client = TestClient(app)


def test_languages():
    response = client.get("/languages")
    assert response.status_code == 200
    assert response.json() == [
        {"code": "en", "name": "English", "native_name": "English"},
        {"code": "de", "name": "German", "native_name": "Deutsch"},
        {"code": "es", "name": "Spanish", "native_name": "Español"},
        {"code": "pt-BR", "name": "Portuguese (Brazil)", "native_name": "Português (Brasil)"},
        {"code": "pl", "name": "Polish", "native_name": "Polski"},
    ]
