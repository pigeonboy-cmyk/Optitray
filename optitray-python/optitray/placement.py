"""Where to put the popup next to the tray icon. Pure function, physical pixels."""

from __future__ import annotations

Rect = tuple[int, int, int, int]  # left, top, right, bottom


def popup_position(icon: Rect | None, cursor: tuple[int, int], work: Rect,
                   size: tuple[int, int], margin: int = 8) -> tuple[int, int]:
    """Top-left corner for a popup of `size` anchored at the tray icon (or the cursor).

    The taskbar can sit on any edge, so the popup is placed inside the work area on the
    side nearest the icon and clamped so it never leaves the screen.
    """
    w, h = size
    left, top, right, bottom = work
    if icon and icon[2] > icon[0]:
        px, py = (icon[0] + icon[2]) // 2, (icon[1] + icon[3]) // 2
    else:
        px, py = cursor

    x = px - w // 2
    y = bottom - h - margin if py > (top + bottom) // 2 else top + margin
    if px > right - w // 2 or px >= right:
        x = right - w - margin  # taskbar on the right edge
    if px < left:
        x = left + margin       # taskbar on the left edge
    x = max(left + margin, min(x, right - w - margin))
    y = max(top + margin, min(y, bottom - h - margin))
    return x, y
