#!/usr/bin/env python3
"""
Test script for avatar generation system.

This script tests the avatar generation functionality without requiring
the full application to be running. It can be executed inside the Docker
container to verify the system works correctly.

Usage:
    python test_avatar_system.py
"""

from app.utils.avatars import (
    generate_avatar_svg,
    generate_group_avatar_svg,
    get_initials,
    generate_color_from_text,
    get_contrast_color
)


def test_initials():
    """Test initial extraction from various inputs."""
    print("=" * 60)
    print("Testing Initials Extraction")
    print("=" * 60)

    test_cases = [
        ("John Doe", "JD"),
        ("Alice", "A"),
        ("Bob-Smith", "BS"),
        ("María García López", "MG"),
        ("X", "X"),
        ("", "?"),
        ("123 Test", "1T"),
        ("  Spaces  Around  ", "SA"),
    ]

    for input_text, expected in test_cases:
        result = get_initials(input_text)
        status = "✓" if result == expected else "✗"
        print(f"{status} '{input_text}' -> '{result}' (expected: '{expected}')")

    print()


def test_color_generation():
    """Test deterministic color generation."""
    print("=" * 60)
    print("Testing Color Generation (Deterministic)")
    print("=" * 60)

    test_names = ["John Doe", "Alice", "BadMen Group", "admin"]

    for name in test_names:
        color1 = generate_color_from_text(name)
        color2 = generate_color_from_text(name)
        status = "✓" if color1 == color2 else "✗"
        print(f"{status} '{name}' -> {color1} (consistent: {color1 == color2})")

    print()


def test_contrast_color():
    """Test contrast color calculation."""
    print("=" * 60)
    print("Testing Contrast Color Calculation")
    print("=" * 60)

    test_cases = [
        ("#000000", "#ffffff"),  # Black bg -> white text
        ("#ffffff", "#000000"),  # White bg -> black text
        ("#3498db", "#ffffff"),  # Blue bg -> white text
        ("#f1c40f", "#000000"),  # Yellow bg -> black text
    ]

    for bg_color, expected in test_cases:
        result = get_contrast_color(bg_color)
        status = "✓" if result == expected else "✗"
        print(f"{status} BG: {bg_color} -> Text: {result} (expected: {expected})")

    print()


def test_svg_generation():
    """Test SVG avatar generation."""
    print("=" * 60)
    print("Testing SVG Avatar Generation")
    print("=" * 60)

    test_cases = [
        {"text": "John Doe", "size": 200},
        {"text": "Alice", "size": 100},
        {"text": "Test User", "background_color": "#3498db", "size": 150},
    ]

    for kwargs in test_cases:
        text = kwargs.get("text", "Unknown")
        svg = generate_avatar_svg(**kwargs)

        # Verify SVG structure
        has_svg_tag = "<svg" in svg
        has_circle = "<circle" in svg
        has_text = "<text" in svg
        initials = get_initials(text)
        has_initials = initials in svg

        status = "✓" if all([has_svg_tag, has_circle, has_text, has_initials]) else "✗"

        print(f"{status} Generated SVG for '{text}':")
        print(f"    - Size: {len(svg)} chars")
        print(f"    - Has <svg> tag: {has_svg_tag}")
        print(f"    - Has <circle> tag: {has_circle}")
        print(f"    - Has <text> tag: {has_text}")
        print(f"    - Contains initials '{initials}': {has_initials}")

    print()


def test_group_avatar():
    """Test group avatar generation."""
    print("=" * 60)
    print("Testing Group Avatar Generation")
    print("=" * 60)

    group_name = "BadMen Developers"
    svg = generate_group_avatar_svg(group_name)

    initials = get_initials(group_name)
    has_initials = initials in svg

    status = "✓" if has_initials else "✗"
    print(f"{status} Generated group avatar for '{group_name}':")
    print(f"    - Initials: {initials}")
    print(f"    - Contains initials: {has_initials}")
    print(f"    - SVG length: {len(svg)} chars")

    print()


def test_edge_cases():
    """Test edge cases and error handling."""
    print("=" * 60)
    print("Testing Edge Cases")
    print("=" * 60)

    edge_cases = [
        "",
        "   ",
        "123",
        "!@#$%",
        "中文",  # Chinese characters
        "🚀",  # Emoji
        "a" * 100,  # Very long name
    ]

    for test_input in edge_cases:
        try:
            svg = generate_avatar_svg(test_input)
            status = "✓"
            result = f"Generated ({len(svg)} chars)"
        except Exception as e:
            status = "✗"
            result = f"Error: {e}"

        display_input = test_input if len(test_input) <= 20 else test_input[:20] + "..."
        print(f"{status} '{display_input}' -> {result}")

    print()


def main():
    """Run all tests."""
    print("\n" + "=" * 60)
    print(" AVATAR GENERATION SYSTEM - TEST SUITE")
    print("=" * 60 + "\n")

    test_initials()
    test_color_generation()
    test_contrast_color()
    test_svg_generation()
    test_group_avatar()
    test_edge_cases()

    print("=" * 60)
    print(" ALL TESTS COMPLETED")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()
