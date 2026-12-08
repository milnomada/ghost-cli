import sys
import os

import pytest

sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from slugify import slugify
from ghost_cli import GhostCli
from ghost_cli.models import Post
from unittest.mock import Mock, MagicMock


response = Mock()


def _resp(payload, status_code=200):
    r = Mock()
    r.json = MagicMock(return_value=payload)
    r.status_code = status_code
    return r


class TestClient():

    def test_post_model(self):
        post_title = "Hello World"
        post_slug = slugify(post_title)

        my_post = {
            "title": post_title,
            "slug": post_slug,
            "non_existent": 3
        }
        p = Post(**my_post)
        assert p.title == post_title
        assert p.slug == post_slug
        with pytest.raises(AttributeError):
            print(p.non_existent, flush=False)

    def test_get_post(self, mocker):
        post_title = "Hello World"
        post_slug = slugify(post_title)
        my_posts = {'posts': [{
            "title": post_title,
            "slug": post_slug
        }]}
        response.json = MagicMock(return_value=my_posts)
        mocker.patch('requests.get', return_value=response)

        cli = GhostCli("http://localhost", "")
        post, _ = cli.get_post('slug', post_slug)
        assert post.title == post_title
        assert post.slug == post_slug

    def test_get_post_fail(self, mocker):
        post_title = "Hello World"
        post_slug = slugify(post_title)
        my_posts = {'posts': [{
            "title": post_title,
            "slug": post_slug
        }]}
        response.json = MagicMock(return_value=my_posts)
        mocker.patch('requests.get', side_effect=Exception("my exception"))
        cli = GhostCli("http://localhost", "")
        post, _ = cli.get_post('slug', post_slug)
        assert post is None

    def test_get_post_fail_json(self, mocker):
        post_title = "Hello World"
        post_slug = slugify(post_title)
        response.json = MagicMock(side_effect=Exception("my exception"))
        mocker.patch('requests.get', return_value=response)
        cli = GhostCli("http://localhost", "")
        post, _ = cli.get_post('slug', post_slug)
        assert post is None

    def test_get_post_fail_errors(self, mocker):
        post_title = "Hello World"
        post_slug = slugify(post_title)
        my_error = {'errors': [{
            "message": "my error message"
        }]}
        response.json = MagicMock(return_value=my_error)
        mocker.patch('requests.get', return_value=response)
        cli = GhostCli("http://localhost", "")
        post, _ = cli.get_post('slug', post_slug)
        assert post is None

    def test_get_post_by_title(self, mocker):
        post_title = "Hello World"
        post_slug = slugify(post_title)
        my_posts = {'posts': [{
            "title": post_title,
            "slug": post_slug
        }]}
        response.json = MagicMock(return_value=my_posts)
        mocker.patch('requests.get', return_value=response)
        cli = GhostCli("http://localhost", "")
        post, _ = cli.get_post_by_title(post_title)
        assert post.title == post_title
        assert post.slug == post_slug

    def test_get_posts(self, mocker):
        post_title = "Hello World"
        post_slug = slugify(post_title)
        post_title_2 = "Hello World Two"
        post_slug_2 = slugify(post_title_2)

        my_posts = {'posts': [{
            "title": post_title,
            "slug": post_slug
        }, {
            "title": post_title_2,
            "slug": post_slug_2
        }]}

        response.json = MagicMock(return_value=my_posts)
        mocker.patch('requests.get', return_value=response)

        cli = GhostCli("http://localhost", "")
        posts, _ = cli.get_posts()
        post_1 = posts[0]
        assert len(posts) == 2
        assert post_1.title == post_title
        assert post_1.slug == post_slug

    def test_get_posts_default_order_is_valid(self, mocker):
        mock_get = mocker.patch('requests.get', return_value=_resp({'posts': []}))
        cli = GhostCli("http://localhost", "")
        cli.get_posts()
        url = mock_get.call_args.args[0]
        assert 'published_at' in url
        assert 'publisihed' not in url

    def test_get_posts_limit_is_capped_at_100(self, mocker):
        mock_get = mocker.patch('requests.get', return_value=_resp({'posts': []}))
        cli = GhostCli("http://localhost", "")
        cli.get_posts(limit=500)
        url = mock_get.call_args.args[0]
        assert 'limit=100' in url

    def test_get_all_posts_follows_pagination(self, mocker):
        page_1 = _resp({
            'posts': [{"title": "One", "slug": "one"}],
            'meta': {'pagination': {'next': 2}}
        })
        page_2 = _resp({
            'posts': [{"title": "Two", "slug": "two"}],
            'meta': {'pagination': {'next': None}}
        })
        mocker.patch('requests.get', side_effect=[page_1, page_2])
        cli = GhostCli("http://localhost", "")
        posts = cli.get_all_posts()
        assert [p.title for p in posts] == ["One", "Two"]

    def test_create_post(self, mocker):
        post_title = "Hello World"
        post_slug = slugify(post_title)
        my_post = {
            "title": post_title,
            "slug": post_slug
        }
        response.status_code = 201
        mocker.patch('ghost_cli.client.HttpCli.post', return_value=response)
        cli = GhostCli("http://localhost", "")
        status, _ = cli.create_post(**my_post)
        assert status == True

    def test_create_post_requests(self, mocker):
        post_title = "Hello World"
        post_slug = slugify(post_title)
        my_post = {
            "title": post_title,
            "slug": post_slug
        }
        response.status_code = 201
        mocker.patch('requests.post', return_value=response)
        cli = GhostCli("http://localhost", "")
        status, _ = cli.create_post(**my_post)
        assert status == True

    def test_create_post_html_sends_source_param(self, mocker):
        mock_post = mocker.patch('requests.post', return_value=_resp({}, 201))
        cli = GhostCli("http://localhost", "")
        status, _ = cli.create_post(title="Hi", html="<p>Hi</p>")
        assert status == True
        assert mock_post.call_args.kwargs['params'] == {'source': 'html'}

    def test_create_post_without_html_has_no_source_param(self, mocker):
        mock_post = mocker.patch('requests.post', return_value=_resp({}, 201))
        cli = GhostCli("http://localhost", "")
        cli.create_post(title="Hi")
        assert mock_post.call_args.kwargs['params'] is None

    def test_create_post_failed(self, mocker):
        post_title = "Hello World"
        post_slug = slugify(post_title)
        my_post = {
            "title": post_title,
            "slug": post_slug
        }
        response.status_code = 400
        mocker.patch('requests.post', side_effect=Exception("my exception"))
        cli = GhostCli("http://localhost", "")
        status, _ = cli.create_post(**my_post)
        assert status == False

    def test_update_post(self, mocker):
        post_id = 1
        post_title = "New Hello World"
        my_post = {
            "title": post_title,
            "updated_at": "2022-06-05T20:52:37.000Z",
        }
        response.status_code = 200
        mocker.patch('ghost_cli.client.HttpCli.put', return_value=response)
        cli = GhostCli("http://localhost", "")
        status, _ = cli.update_post(post_id, **my_post)
        assert status == True

    def test_update_post_requests(self, mocker):
        post_id = 1
        post_title = "New Hello World"
        my_post = {
            "title": post_title,
            "updated_at": "2022-06-05T20:52:37.000Z",
        }
        response.status_code = 200
        mocker.patch('requests.put', return_value=response)
        cli = GhostCli("http://localhost", "")
        status, _ = cli.update_post(post_id, **my_post)
        assert status == True

    def test_update_post_fetches_updated_at_when_missing(self, mocker):
        mocker.patch('requests.get', return_value=_resp(
            {'posts': [{"id": "1", "updated_at": "2022-06-05T20:52:37.000Z"}]}
        ))
        mock_put = mocker.patch('requests.put', return_value=_resp({}, 200))
        cli = GhostCli("http://localhost", "")
        status, _ = cli.update_post(1, title="New Hello World")
        assert status == True
        sent = mock_put.call_args.kwargs['json']['posts'][0]
        assert sent['updated_at'] == "2022-06-05T20:52:37.000Z"

    def test_update_post_fails_when_updated_at_unavailable(self, mocker):
        mocker.patch('requests.get', side_effect=Exception("my exception"))
        mock_put = mocker.patch('requests.put', return_value=_resp({}, 200))
        cli = GhostCli("http://localhost", "")
        status, _ = cli.update_post(1, title="New Hello World")
        assert status == False
        mock_put.assert_not_called()

    def test_update_post_failed(self, mocker):
        post_id = 1
        post_title = "New Hello World"
        my_post = {
            "title": post_title,
            "updated_at": "2022-06-05T20:52:37.000Z",
        }
        mocker.patch('requests.put', side_effect=Exception("my exception"))
        cli = GhostCli("http://localhost", "")
        status, _ = cli.update_post(post_id, **my_post)
        assert status == False

    def test_delete_post(self, mocker):
        post_id = 1
        response.status_code = 204
        mocker.patch('ghost_cli.client.HttpCli.delete', return_value=response)
        cli = GhostCli("http://localhost", "")
        status, _ = cli.delete_post(post_id)
        assert status == True

    def test_delete_post_request(self, mocker):
        post_id = 1
        response.status_code = 204
        mocker.patch('requests.delete', return_value=response)
        cli = GhostCli("http://localhost", "")
        status, _ = cli.delete_post(post_id)
        assert status == True
