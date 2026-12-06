"""Minimal stand-in for the `proxy_tools` package (last released 2014, source-only).

pywebview imports only `module_property` from it, and uses it for a few deprecated
module attributes (webview.OPEN_DIALOG, webview.screens, ...) that OptiTray never reads.
Shipping this shim avoids building an unmaintained sdist with unpinned build tools.
"""


def module_property(func):
    return func
