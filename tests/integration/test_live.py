import os
import time
import pytest


from ghost_cli.client import GhostCli, Tokener

pytestmark = pytest.mark.integration

GHOST_URL = os.environ.get("GHOST_URL", "http://localhost:2368")
GHOST_KEY = os.environ.get("GHOST_KEY")

RUN_ID = time.strftime("%Y%m%d%H%M%S")
TAG_NAME = f"Runbook Tag {RUN_ID}"
TAG_SLUG = f"runbook-tag-{RUN_ID}"
POST_TITLE = f"Runbook Post {RUN_ID}"
POST_SLUG = f"runbook-post-{RUN_ID}"
POST_TITLE_UPDATED = f"{POST_TITLE} (updated)"

requires_key = pytest.mark.skipif(not GHOST_KEY, reason="GHOST_KEY not set")

def expect(ok, res, label):
    if not ok:
        code = res.status_code if res is not None else "no response"
        body = res.text[:300] if res is not None else ""
        raise SystemExit(f"{label} failed: HTTP {code} {body}")


@pytest.fixture(scope="session")
def client():
    return GhostCli(GHOST_URL, Tokener(GHOST_KEY).generate())


@pytest.fixture
def temp_post(client):
    s, res = client.create_post(**{"title": "pytest integration", "html": "<p>test</p>"})
    print(res.json())
    post = res.json()["posts"][0]
    yield post
    client.delete_post(post["id"])  # cleanup even if the test fails
 
@pytest.fixture
def temp_tag(client):
    print("\n>> create tag")
    ok, res = client.create_tag(name=TAG_NAME, slug=TAG_SLUG)
    expect(ok, res, "create tag")
    tag = res.json()["tags"][0]
    yield tag
    print(f"created tag {tag['id']}")


@requires_key
class TestPosts:

    def test_create_post(self, client, temp_tag):
        print("\n>> create post")
        tag_id = temp_tag['id']
        ok, res = client.create_post(
            title=POST_TITLE,
            slug=POST_SLUG,
            status="draft",
            html="<p>Runbook post created by ghost_cli.</p>",
            tags=[{"id": tag_id}],
        )
        expect(ok, res, "create post")
        post_id = res.json()["posts"][0]["id"]
        print(f"created post {post_id}")

    def test_update_post(self, client):
        print("\n>> update post")
        post, res = client.get_post_by_title(POST_TITLE)
        ok, res = client.update_post(post.id, title=POST_TITLE_UPDATED)
        expect(ok, res, "update post")
        print("title updated")

    def test_delete_post(self, client):
        print("\n>> delete post")
        post, res = client.get_post_by_title(POST_TITLE)
        if not post:
            post, res = client.get_post_by_title(POST_TITLE_UPDATED)

        ok, res = client.delete_post(post.id)
        expect(ok, res, "delete post")
        print("post deleted")

    def test_delete_tag(self, client):
        print("\n>> delete tag")
        tag, res = client.get_tag_by_name(TAG_NAME)
        ok, res = client.delete_tag(tag.id)
        expect(ok, res, "delete tag")
        print("tag deleted")

    def test_update_post_round_trip(self, client, temp_post):
        _, res = client.update_post(temp_post["id"], **{"title": "updated"})
        assert res.json()["posts"][0]["title"] == "updated"
