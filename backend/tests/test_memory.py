from concurrent.futures import ThreadPoolExecutor

from conftest import post


def card(client, word="resilient"):
    return post(client, "/vocabulary", {"word": word, "meaning": "有韧性的"})


def review(client, item, grade=5, key=None, status=201):
    return post(
        client,
        "/reviews",
        {"card_id": item["id"], "version": item["version"], "grade": grade},
        key=key,
        status=status,
    )


def test_schedule_first_second_and_adaptive_interval(client, clock):
    item = card(client)
    assert client.get("/api/v1/reviews/due").json()["total"] == 1
    item = review(client, item)["card"]
    assert item["interval_days"] == 1 and item["repetitions"] == 1
    clock.advance(86400)
    item = review(client, item, grade=4)["card"]
    assert item["interval_days"] == 6 and item["repetitions"] == 2
    clock.advance(6 * 86400)
    item = review(client, item)["card"]
    assert item["interval_days"] == 16 and item["repetitions"] == 3


def test_failure_resets_schedule_and_same_day_practice_cannot_inflate_it(client):
    item = card(client)
    failure = review(client, item, grade=1)
    assert failure["card"]["repetitions"] == 0
    assert failure["card"]["ease_factor"] >= 1.3
    assert client.get("/api/v1/reviews/mistakes").json()["total"] == 1
    recovered = review(client, failure["card"])
    assert recovered["review"]["is_practice"] is True
    assert recovered["card"]["repetitions"] == 0
    assert recovered["card"]["due_at"] == failure["card"]["due_at"]
    assert client.get("/api/v1/reviews/mistakes").json()["total"] == 0
    assert client.get("/api/v1/reviews/mistakes?ever_failed=true").json()["total"] == 1


def test_review_idempotency_and_stale_version_conflict(client):
    item = card(client)
    a = review(client, item, key="review-once")
    assert review(client, item, key="review-once") == a
    review(client, item, status=409)
    assert client.get("/api/v1/reports/daily").json()["review_count"] == 1


def test_parallel_reviews_cannot_both_advance_card(client):
    item = card(client)
    payload = {"card_id": item["id"], "version": item["version"], "grade": 5}
    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(
            pool.map(lambda _: client.post("/api/v1/reviews", json=payload).status_code, range(2))
        )
    assert sorted(statuses) == [201, 409]
    assert client.get("/api/v1/reports/daily").json()["review_count"] == 1


def test_unicode_normalized_duplicate_word_is_rejected(client):
    card(client, "Learn")
    post(client, "/vocabulary", {"word": "ＬＥＡＲＮ", "meaning": "学习"}, status=409)


def test_search_wildcards_are_literal_and_review_grade_is_validated(client):
    item = card(client, "percent%")
    card(client, "other")
    assert client.get("/api/v1/vocabulary", params={"q": "%"}).json()["total"] == 1
    review(client, item, grade=6, status=422)
