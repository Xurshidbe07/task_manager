"""Ommaviy portfolio sahifasi."""

import httpx


async def test_portfolio_page_is_public(client: httpx.AsyncClient) -> None:
    response = await client.get("/portfolio")

    assert response.status_code == 200
    assert "TaskFlow UZ" in response.text
    assert "https://github.com/Xurshidbe07/task_manager" in response.text
    assert "Hisobingizga kiring" not in response.text


async def test_portfolio_has_open_graph_and_sitemap_entry(client: httpx.AsyncClient) -> None:
    page = await client.get("/portfolio")
    assert 'property="og:title"' in page.text

    sitemap = await client.get("/sitemap.xml")
    assert "<loc>http://testserver/portfolio</loc>" in sitemap.text
