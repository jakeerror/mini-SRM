"""Tests for the Redis-backed materials cache (SPEC §7.1), using fakeredis."""

API = "/api/v1"


async def test_list_populates_cache(client, approver_headers, fake_redis):
    r = await client.get(f"{API}/materials", headers=approver_headers)
    assert r.status_code == 200
    keys = await fake_redis.keys("materials:*")
    assert any(k.startswith("materials:list:") for k in keys)


async def test_get_item_populates_cache(client, approver_headers, seed, fake_redis):
    mid = seed["material_id"]
    r = await client.get(f"{API}/materials/{mid}", headers=approver_headers)
    assert r.status_code == 200
    cached = await fake_redis.get(f"materials:item:{mid}")
    assert cached is not None


async def test_mutation_invalidates_cache(client, approver_headers, fake_redis):
    # Populate cache.
    await client.get(f"{API}/materials", headers=approver_headers)
    assert await fake_redis.keys("materials:*")

    # Any mutation must clear the whole materials keyspace.
    r = await client.post(
        f"{API}/materials",
        headers=approver_headers,
        json={"name": "Новый", "unit": "шт", "category": "C", "base_price": "5.00"},
    )
    assert r.status_code == 201
    assert await fake_redis.keys("materials:*") == []


async def test_new_material_visible_after_invalidation(client, approver_headers, fake_redis):
    before = (await client.get(f"{API}/materials", headers=approver_headers)).json()
    await client.post(
        f"{API}/materials",
        headers=approver_headers,
        json={"name": "Ещё один", "unit": "шт", "category": "C", "base_price": "5.00"},
    )
    after = (await client.get(f"{API}/materials", headers=approver_headers)).json()
    assert len(after) == len(before) + 1
