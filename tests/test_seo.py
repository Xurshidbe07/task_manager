"""SEO fayllari: `robots.txt` va `sitemap.xml`."""

import httpx


async def test_robots_txt(client: httpx.AsyncClient) -> None:
    response = await client.get("/robots.txt")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    assert "User-agent: *" in response.text
    assert "Disallow: /api/" in response.text
    assert "Sitemap: http://testserver/sitemap.xml" in response.text


async def test_sitemap_xml(client: httpx.AsyncClient) -> None:
    response = await client.get("/sitemap.xml")

    assert response.status_code == 200
    assert "application/xml" in response.headers["content-type"]
    assert response.text.startswith('<?xml version="1.0" encoding="UTF-8"?>')
    assert "<loc>http://testserver/</loc>" in response.text
    assert "<loc>http://testserver/login</loc>" in response.text
    assert "<loc>http://testserver/docs</loc>" in response.text
