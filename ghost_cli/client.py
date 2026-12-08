import logging
import requests
import urllib

from typing import Iterator, Union, Any, Tuple, List, Optional
from requests import Response

from .models import Post, Tag
from .tokener import Tokener


logger = logging.getLogger(__file__)

DEFAULT_LIMIT = 15
MAX_LIMIT = 100  # Ghost 6.x caps list requests at 100 items per page


def _safe_json(res: Response) -> Any:
    try:
        return res.json()
    except Exception:
        return None


class HttpCli(object):
    def __init__(self, url: str, headers: dict, timeout: float = 30):
        self.url = url
        self.headers = headers
        self.timeout = timeout

    def _request(self, method: str, url: str, **kwargs) -> Union[Response, None]:
        logger.debug(f"{method} {url}")
        send = getattr(requests, method.lower())  # resolved at call time so mocks apply
        try:
            return send(url, headers=self.headers, timeout=self.timeout, **kwargs)
        except Exception as e:
            logger.error(f"Exception: {e}")
            return None

    def get(self, path: str, filter: str) -> Union[Response, None]:
        url = f"{self.url}/{path}?{filter}"
        return self._request("GET", url)

    def post(self, path: str, data: dict, params: Optional[dict] = None) -> Union[Response, None]:
        url = f"{self.url}/{path}/"
        return self._request("POST", url, json=data, params=params)

    def put(self, path: str, data: dict, params: Optional[dict] = None) -> Union[Response, None]:
        url = f"{self.url}/{path}/"
        return self._request("PUT", url, json=data, params=params)

    def delete(self, path: str) -> Union[Response, None]:
        url = f"{self.url}/{path}/"
        return self._request("DELETE", url)


class GhostCli(HttpCli):
    def __init__(self, url: str, token: str, timeout: float = 30):
        url = url[:-1] if url.endswith("/") else url
        url = f"{url}/ghost/api/admin"
        headers = {'Authorization': 'Ghost {}'.format(token)}
        super().__init__(url, headers, timeout)
        logger.info(f"GhostCli started at {url}")

    # ----- helpers -----

    @staticmethod
    def _clamp_limit(limit: int) -> int:
        if limit > MAX_LIMIT:
            logger.warning(f"limit {limit} exceeds Ghost max of {MAX_LIMIT}, using {MAX_LIMIT}")
            return MAX_LIMIT
        return max(1, limit)

    def _get_payload(self, res: Optional[Response]) -> Union[Any, None]:
        payload = _safe_json(res) if res is not None else None
        if not isinstance(payload, dict):
            logger.error("Missing or non-JSON response body")
            return None
        if 'errors' in payload:
            logger.error(payload['errors'])
            return None
        for key, value in payload.items():
            if key != 'meta':
                return value
        return None

    @staticmethod
    def _get_meta(res: Optional[Response]) -> dict:
        payload = _safe_json(res) if res is not None else None
        if isinstance(payload, dict):
            return payload.get('meta') or {}
        return {}

    def _find_one(self, path: str, attr: str, value: Any, quote_value: bool, model):
        expr = f"'{value}'" if quote_value else f"{value}"
        query = urllib.parse.urlencode({'filter': f"{attr}:{expr}", 'limit': 1})
        res = self.get(path, query)
        data = self._get_payload(res) or []
        return (model(**data[0]) if len(data) > 0 else None), res

    def _iter_all(self, fetch, limit: int) -> Iterator:
        page = 1
        while True:
            items, res = fetch(page=page, limit=limit)
            if not items:
                break
            yield from items
            pagination = self._get_meta(res).get('pagination') or {}
            next_page = pagination.get('next')
            if not next_page:
                break
            page = next_page

    @staticmethod
    def _source_params(kwargs: dict) -> Optional[dict]:
        # Ghost converts HTML to its internal format only when source=html is sent
        return {'source': 'html'} if 'html' in kwargs else None

    # ----- posts -----

    def get_post_by_title(self, title: str) -> Tuple[Union[Post, None], Response]:
        return self._find_one('posts', 'title', title, True, Post)

    def get_post(self, attr: str, value: Any) -> Tuple[Union[Post, None], Response]:
        logger.debug(f"{attr}: {value}")
        return self._find_one('posts', attr, value, attr == "title", Post)

    def get_posts(
        self,
        page: int = 1,
        limit: int = DEFAULT_LIMIT,
        formats: str = "html",
        order: str = "published_at desc",
    ) -> Tuple[Union[List[Post], None], Response]:
        q = {
            'include': 'tags',
            'status': 'all',
            'formats': formats,
            'page': page,
            'limit': self._clamp_limit(limit),
            'order': order,
        }
        res = self.get('posts', urllib.parse.urlencode(q))
        data = self._get_payload(res)
        data = None if data is None else [Post(**d) for d in data]
        return data, res

    def get_all_posts(self, limit: int = MAX_LIMIT, **kwargs) -> List[Post]:
        """Fetch every post, following pagination. Extra kwargs go to get_posts."""
        return list(self._iter_all(
            lambda page, limit: self.get_posts(page=page, limit=limit, **kwargs),
            self._clamp_limit(limit),
        ))

    def create_post(self, **kwargs) -> Tuple[bool, Response]:
        body = {'posts': [kwargs]}
        res = self.post('posts', body, params=self._source_params(kwargs))
        result = res is not None and res.status_code == 201
        return result, res
    
    def _fetch_updated_at(self, id: str) -> Optional[str]:
        res = self.get(f'posts/{id}', 'formats=html')
        data = self._get_payload(res)
        if not data:
            return None
        return data[0].get('updated_at')

    def update_post(self, id: str, **kwargs) -> Tuple[bool, Response]:
        # Ghost rejects PUT /posts without updated_at (it guards against overwriting
        # concurrent edits), so fetch the current value unless the caller supplied one.
        if 'updated_at' not in kwargs:
            updated_at = self._fetch_updated_at(id)
            if updated_at is None:
                logger.error(f"Could not read updated_at for post {id}")
                return False, None
            kwargs['updated_at'] = updated_at
        body = {'posts': [kwargs]}
        res = self.put(f'posts/{id}', body, params=self._source_params(kwargs))
        result = res is not None and res.status_code == 200
        return result, res

    def delete_post(self, id: str) -> Tuple[bool, Response]:
        res = self.delete(f'posts/{id}')
        result = res is not None and res.status_code == 204
        return result, res

    # ----- tags -----

    def get_tag_by_name(self, name: str) -> Tuple[Union[Tag, None], Response]:
        return self._find_one('tags', 'name', name, True, Tag)

    def get_tag(self, attr: str, value: Any) -> Tuple[Union[Tag, None], Response]:
        logger.debug(f"{attr}: {value}")
        return self._find_one('tags', attr, value, attr == "name", Tag)

    def get_tags(self, page: int = 1, limit: int = DEFAULT_LIMIT) -> Tuple[Union[List[Tag], None], Response]:
        q = {
            'status': 'all',
            'page': page,
            'limit': self._clamp_limit(limit),
        }
        res = self.get('tags', urllib.parse.urlencode(q))
        data = self._get_payload(res)
        data = None if data is None else [Tag(**d) for d in data]
        return data, res

    def get_all_tags(self, limit: int = MAX_LIMIT) -> List[Tag]:
        """Fetch every tag, following pagination."""
        return list(self._iter_all(self.get_tags, self._clamp_limit(limit)))

    def create_tag(self, **kwargs) -> Tuple[bool, Response]:
        body = {'tags': [kwargs]}
        res = self.post('tags', body)
        result = res is not None and res.status_code == 201
        return result, res

    def delete_tag(self, id: str) -> Tuple[bool, Response]:
        res = self.delete(f'tags/{id}')
        result = res is not None and res.status_code == 204
        return result, res

    # ----- authors -----
    # Verify these against 6.70.0: I don't believe the Admin API exposes
    # POST/DELETE on /authors (users are added through invites).

    def create_author(self, **kwargs) -> Tuple[bool, Response]:
        body = {'authors': [kwargs]}
        res = self.post('authors', body)
        result = res is not None and res.status_code == 201
        return result, res

    def delete_author(self, id: str) -> Tuple[bool, Response]:
        res = self.delete(f'authors/{id}')
        result = res is not None and res.status_code == 204
        return result, res


class GhostPy(object):
    def __init__(self, url: str, t: Tokener):
        url = url[:-1] if url.endswith("/") else url
        self.endpoint = f"{url}/ghost/api/admin"
        self.tokener = t
        self.headers = {'Authorization': 'Ghost {}'.format(t.generate())}

    def auth(self):
        self.headers = {'Authorization': 'Ghost {}'.format(self.tokener.generate())}
