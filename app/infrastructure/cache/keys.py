def board_version_key(board_id: int) -> str:
    return f"board:{board_id}:version"


def board_cache_key(board_id: int, version: int) -> str:
    return f"board:{board_id}:v{version}"


def posts_version_key(board_id: int) -> str:
    return f"board:{board_id}:posts:version"


def post_version_key(post_id: int) -> str:
    return f"post:{post_id}:version"


def post_cache_key(post_id: int, version: int) -> str:
    return f"post:{post_id}:v{version}"


def post_list_key(board_id: int, version: int, limit: int, offset: int) -> str:
    return f"board:{board_id}:posts:v{version}:{limit}:{offset}"
