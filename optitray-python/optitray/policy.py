"""Offline policy: which URLs the popup may load. Pure functions, testable on any OS.

Paths are compared as Windows paths (ntpath) regardless of the OS running the tests.
"""

from __future__ import annotations

import ntpath
from urllib.parse import unquote, urlsplit


def file_url_to_path(url: str) -> str | None:
    """Convert a local file:// URL to a normalised, case-folded Windows path, or None."""
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    if parts.scheme.lower() != 'file':
        return None
    if parts.netloc and parts.netloc.lower() != 'localhost':
        return None  # UNC / network share: never allowed
    path = unquote(parts.path)
    if len(path) >= 3 and path[0] == '/' and path[2] == ':':
        path = path[1:]  # /C:/x -> C:/x
    if len(path) < 2 or path[1] != ':':
        return None
    return ntpath.normcase(ntpath.normpath(path))


def _under(path: str, root: str) -> bool:
    root = ntpath.normcase(ntpath.normpath(root))
    return path == root or path.startswith(root.rstrip('\\') + '\\')


def is_allowed_request(url: str, web_root: str) -> bool:
    """Sub-resource requests: bundled files under web_root, and inline data: images."""
    if url[:5].lower() == 'data:':
        return True
    path = file_url_to_path(url)
    return path is not None and _under(path, web_root)


def is_allowed_navigation(url: str, page: str) -> bool:
    """Top-level navigation: only the bundled popup page itself."""
    path = file_url_to_path(url.split('#', 1)[0].split('?', 1)[0])
    return path is not None and path == ntpath.normcase(ntpath.normpath(page))
