#  <img src="https://d33wubrfki0l68.cloudfront.net/9a4849ff454e5eaa1b2f5ff885049b494f4f739a/5a3b4/assets/images/tool-icons/ghost.png" alt="drawing" align="top" height="35px"/> &nbsp;Ghost Cli



A Python client for [Ghost](https://ghost.org/docs/)

> See [Supported versions](#ghost-versions) for compatibility.

![Cov](./assets/cov.svg)
![GitHub tag](https://img.shields.io/github/v/tag/milnomada/ghost-cli)

## About

Ghost-cli is a mininal client library for Ghost, thought to ease the management of Ghost resources for programmatic tasks.  
It makes use of client credentials from a [Custom Integration](https://ghost.org/integrations/custom-integrations/) that must be created to configure the client.

Ghost-cli implements CRUD operations on the following models:
| Name     | Doc                                          |
|----------|----------------------------------------------|
| Post     | https://ghost.org/docs/admin-api/#posts      |
| Tag      | https://ghost.org/docs/content-api/#tags     |
| Author   | https://ghost.org/docs/content-api/#authors  |

Integration with Newsletters, Members or other resources of Ghost are not available.


## Configuration

Create a Custom Integration as explained [here](https://ghost.org/docs/admin-api/#token-authentication).  
The Integration will provide the Admin API Key, use it as value to create the `GHOST_KEY` environment variable:
```
export GHOST_KEY="633391e30a8cba0bc1e96f20:a12bc792cd9ed482d4a7d1da2c045e5261feae2117fab4d8dad0d93f7e34bc82"
```

The `Tokener` class loads the `GHOST_KEY` by default, unless a key is provided. 
To provide the key otherwise, it is possible instantiate the `Tokener` class providing the `key` parameter.

## Install

```bash
pip install git+https://github.com/milnomada/ghost-cli.git#egg=ghost-cli
```

## Usage


### Configure the Client
```python
import os
from ghost_cli import GhostCli, Tokener

tokener = Tokener()
token = tokener.generate(expire=30)

# or
my_key = os.environ.get("MY_ENV_KEY", None)
tokener = Tokener(key=my_key)
token = tokener.generate()

cli = GhostCli("http://my.ghost.io", token)
```

### Create a post
```python
cli.create_post(title="hello world")

# or
tag = cli.get_tag("name", "Philosophy")
my_post = {
    "title": "hello world"
    "created_at": "2022-11-26T02:31:12.000Z",
    "published_at": "2022-11-26T02:43:15.000Z",
    "tags": [tag.__dict__]
}
cli.create_post(**my_post)
```

### Find a post
```python
post = cli.get_post_by_title("hello world")
print(f"{post.title}, {post.slug}, {post.published_at}, {post.created_at}")
post = cli.get_post("slug", "hello-world")
```

### Update a post
```python
post = cli.get_post("slug", "hello-world")
updated = cli.update_post(post.id, title="Hello World Auth", updated_at=post.updated_at)

# or
my_update = {
    "title": "Hello World Auth",
    "slug": "hello-world-auth",
    "updated_at": post.updated_at,
}
updated = cli.update_post(post.id, **my_update)

print(f"updated: {updated}")
```

### Delete a post
```python
post = cli.get_post("slug", "hello-world")
deleted = cli.delete_post(post.id)
print(f"deleted: {deleted}")
```


## Test

Use the pytest commands:
```
pytest
```

In order to test `ghost-cli` against your ghost instance, load `GHOST_URL` and `GHOST_KEY` (*custom integration admin key*) into your environment,
and run the integration tests using the command:
```
pytest -m integration
```

## Ghost Versions

Ghost-cli is compatible with the latest Ghost versions:
- ~~[Version 4.x](https://github.com/TryGhost/Ghost/releases)~~ *It may work with these older versions, not tested*
- [Version 5.x](https://github.com/TryGhost/Ghost/releases)
- [Version 6.x](https://github.com/TryGhost/Ghost/releases)
