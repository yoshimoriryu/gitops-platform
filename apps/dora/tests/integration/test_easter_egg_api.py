import pytest


@pytest.mark.asyncio
async def test_easter_egg_returns_200(client):
    res = await client.get("/easter-egg")
    assert res.status_code == 200


@pytest.mark.asyncio
async def test_easter_egg_returns_expected_message(client):
    res = await client.get("/easter-egg")
    assert res.json() == {"message": "When yah, become a professional system architect"}
