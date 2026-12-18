import pytest

pytestmark = pytest.mark.anyio


async def test_home(client):
    page = await client.get("/")
    assert page.status_code == 200
    assert 'id="file"' in page.text
    assert "connect-src 'self'" in page.text
    assert "Save locally" in page.text
    assert page.headers["x-frame-options"] == "DENY"


@pytest.mark.parametrize(
    "url, mime",
    [
        ("/css/styles.css", "text/css"),
        ("/js/app.js", "text/javascript"),
        ("/assets/handi.svg", "image/svg+xml"),
        ("/js/docs.js", "text/javascript"),
    ],
)
async def test_assets(client, url, mime):
    response = await client.get(url)
    assert response.status_code == 200
    assert response.content
    assert response.headers["content-type"].startswith(mime)
    assert response.headers["x-content-type-options"] == "nosniff"


async def test_health(client):
    response = await client.get(
        "/api/health", headers={"Origin": "https://example.org"}
    )
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert "access-control-allow-origin" not in response.headers
    assert (await client.post("/api/health")).status_code == 405


async def test_docs(client):
    docs = await client.get("/docs")
    assert docs.status_code == 200
    assert "Run health check" in docs.text
    assert "/js/docs.js" in docs.text
    assert 'src="https:' not in docs.text
    schema = await client.get("/openapi.json")
    assert schema.status_code == 200
    assert set(schema.json()["paths"]) == {
        "/api/health",
        "/api/uploads",
        "/api/jobs",
        "/api/jobs/{identifier}",
    }


@pytest.mark.parametrize(
    "url",
    [
        "/api/unknown",
        "/.git/config",
        "/.env",
        "/AGENTS.md",
        "/requirements.txt",
        "/data/andaazse.db",
        "/app/main.py",
        "/app/static/",
        "/css/",
        "/js/other.js",
        "/css/%2e%2e/%2e%2e/.env",
        "/assets/..%5C..%5C.git%5Cconfig",
        "/js/%2e%2e%2f%2e%2e%2fmain.py",
        "/static/%2e%2e/.git/config",
    ],
)
async def test_unpublished_paths(client, url):
    response = await client.get(url)
    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


async def test_untrusted_host(client):
    assert (await client.get("/", headers={"Host": "example.org"})).status_code == 400


async def test_uploads_reject_no_origin(client):
    assert (await client.post("/api/uploads")).status_code == 403
