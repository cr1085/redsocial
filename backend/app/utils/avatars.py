"""
Avatar generation utilities for creating dynamic default avatars.

This module provides functionality to generate SVG-based default avatars
when profile pictures or group pictures are missing.
"""

import hashlib
import re
from typing import Tuple


def generate_color_from_text(text: str) -> str:
    """
    Generate a deterministic color from text using hash.

    Args:
        text: Input text to generate color from

    Returns:
        Hex color string (e.g., "#3498db")
    """
    # Create hash from text
    hash_object = hashlib.md5(text.encode())
    hash_hex = hash_object.hexdigest()

    # Use first 6 characters as color, but adjust to ensure good contrast
    # We want colors that are vibrant but not too bright or too dark
    r = int(hash_hex[0:2], 16)
    g = int(hash_hex[2:4], 16)
    b = int(hash_hex[4:6], 16)

    # Normalize to a good range (60-200 to avoid too dark or too light)
    r = 60 + (r % 140)
    g = 60 + (g % 140)
    b = 60 + (b % 140)

    return f"#{r:02x}{g:02x}{b:02x}"


def get_initials(text: str, max_chars: int = 2) -> str:
    """
    Extract initials from text.

    Args:
        text: Text to extract initials from (e.g., "John Doe")
        max_chars: Maximum number of characters to return

    Returns:
        Uppercase initials (e.g., "JD")
    """
    if not text:
        return "?"

    # Clean text: remove special characters except spaces and hyphens
    cleaned = re.sub(r'[^a-zA-Z0-9\s\-]', '', text)

    # Split by spaces or hyphens
    words = re.split(r'[\s\-]+', cleaned.strip())

    # Filter out empty strings
    words = [w for w in words if w]

    if not words:
        # Fallback to first character of original text
        return text[0].upper()

    # Get first letter of each word, up to max_chars
    initials = ''.join(word[0].upper() for word in words[:max_chars])

    return initials if initials else "?"


def get_contrast_color(bg_color: str) -> str:
    """
    Calculate if we need white or black text for good contrast.

    Args:
        bg_color: Background color in hex format (e.g., "#3498db")

    Returns:
        "#ffffff" for white or "#000000" for black
    """
    # Remove # if present
    color = bg_color.lstrip('#')

    # Convert to RGB
    r = int(color[0:2], 16)
    g = int(color[2:4], 16)
    b = int(color[4:6], 16)

    # Calculate luminance using relative luminance formula
    # https://www.w3.org/TR/WCAG20/#relativeluminancedef
    luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255

    # Return white for dark backgrounds, black for light backgrounds
    return "#ffffff" if luminance < 0.5 else "#000000"


def generate_avatar_svg(
    text: str,
    background_color: str = None,
    size: int = 200,
    font_size: int = None
) -> str:
    """
    Generate an SVG avatar with initials.

    This function creates a circular avatar with the user's or group's initials
    centered on a colored background. The color is deterministically generated
    from the text if not provided.

    Args:
        text: Name to extract initials from (e.g., "John Doe" → "JD")
        background_color: Hex color for background (auto-generated if None)
        size: Size of the avatar in pixels (default: 200x200)
        font_size: Font size in pixels (default: size * 0.4)

    Returns:
        SVG string ready to be served as image/svg+xml

    Examples:
        >>> svg = generate_avatar_svg("John Doe")
        >>> svg = generate_avatar_svg("BadMen Group", background_color="#3498db")
        >>> svg = generate_avatar_svg("A", size=100)
    """
    # Get initials
    initials = get_initials(text)

    # Generate or use provided background color
    if background_color is None:
        background_color = generate_color_from_text(text)

    # Calculate font size if not provided (40% of avatar size)
    if font_size is None:
        font_size = int(size * 0.4)

    # Get contrasting text color
    text_color = get_contrast_color(background_color)

    # Calculate center point
    center = size // 2

    # Create SVG
    svg = f'''<svg width="{size}" height="{size}" xmlns="http://www.w3.org/2000/svg">
    <circle cx="{center}" cy="{center}" r="{center}" fill="{background_color}"/>
    <text
        x="50%"
        y="50%"
        font-family="Arial, sans-serif"
        font-size="{font_size}"
        font-weight="bold"
        fill="{text_color}"
        text-anchor="middle"
        dominant-baseline="central"
    >{initials}</text>
</svg>'''

    return svg


def generate_group_avatar_svg(
    name: str,
    background_color: str = None,
    size: int = 200
) -> str:
    """
    Generate an SVG avatar specifically for groups.

    This is a convenience wrapper around generate_avatar_svg with
    group-specific styling if needed in the future.

    Args:
        name: Group name
        background_color: Hex color for background (auto-generated if None)
        size: Size of the avatar in pixels (default: 200x200)

    Returns:
        SVG string ready to be served as image/svg+xml
    """
    return generate_avatar_svg(name, background_color, size)
