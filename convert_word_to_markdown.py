#!/usr/bin/env python3
"""
Unified Word to Markdown converter.
Automatically handles both .doc and .docx formats with full image preservation.

Usage:
    python3 convert_word_to_markdown.py document.doc
    python3 convert_word_to_markdown.py document.docx
"""

import sys
import os
import subprocess
import tempfile
import shutil
from pathlib import Path

# Import functions from other scripts
import convert_doc_to_docx
import convert_with_images

def convert_word_to_markdown(input_file, embed_base64=False):
    """
    Convert Word document (.doc or .docx) to Markdown with images.

    Args:
        input_file: Path to .doc or .docx file
        embed_base64: If True, embed images as base64 instead of external files

    Returns:
        Tuple of (markdown_path, images_dir or None)
    """
    input_path = os.path.abspath(input_file)

    if not os.path.exists(input_path):
        raise FileNotFoundError(f"File not found: {input_path}")

    file_ext = os.path.splitext(input_path)[1].lower()

    if file_ext not in ['.doc', '.docx']:
        raise ValueError(f"Unsupported file type: {file_ext}. Only .doc and .docx are supported.")

    print("=" * 70)
    print("Word to Markdown Converter with Image Extraction")
    print("=" * 70)
    print()

    # Handle .doc files - convert to .docx first
    if file_ext == '.doc':
        print("📄 Detected legacy .doc format")
        print("   Converting to .docx to preserve images and formatting...")
        print()

        try:
            docx_path = convert_doc_to_docx.convert_doc_to_docx(input_path)
            print()
            print("✓ .doc → .docx conversion complete")
            print()
        except Exception as e:
            print(f"\n✗ Failed to convert .doc to .docx: {e}", file=sys.stderr)
            print("\nNote: .doc format requires LibreOffice.", file=sys.stderr)
            print("Install with: brew install --cask libreoffice", file=sys.stderr)
            raise
    else:
        docx_path = input_path
        print("📄 Detected .docx format")
        print()

    # Convert .docx to Markdown
    print("🔄 Converting to Markdown and extracting images...")
    print("=" * 70)
    print()

    # Determine output paths
    base_name = os.path.splitext(docx_path)[0]
    md_path = f"{base_name}.md"
    images_dir = f"{base_name}_images"

    # Call the convert_with_images main function via subprocess
    # This ensures proper output formatting
    cmd = [
        sys.executable,
        os.path.join(os.path.dirname(__file__), 'convert_with_images.py'),
        docx_path
    ]

    if embed_base64:
        cmd.append('--embedded')

    result = subprocess.run(cmd)

    if result.returncode != 0:
        raise RuntimeError("Markdown conversion failed")

    print()
    print("=" * 70)

    # Check if we created a temporary .docx from .doc
    if file_ext == '.doc' and docx_path != input_path:
        # Auto-remove temporary .docx file by default
        print(f"\n🗑️  Removing temporary .docx file: {os.path.basename(docx_path)}")
        os.remove(docx_path)
        print(f"   ✓ Removed")

    print()
    print("=" * 70)
    print("✅ ALL DONE!")
    print("=" * 70)
    print()
    print(f"📝 Markdown: {md_path}")
    if embed_base64:
        print(f"🖼️  Images: embedded as base64")
    elif os.path.exists(images_dir):
        image_count = len([f for f in os.listdir(images_dir) if os.path.isfile(os.path.join(images_dir, f))])
        print(f"🖼️  Images: {images_dir}/ ({image_count} files)")
    print()

    return md_path, images_dir if not embed_base64 else None

def main():
    import argparse

    parser = argparse.ArgumentParser(
        description='Convert Word documents (.doc or .docx) to Markdown with images.'
    )
    parser.add_argument('word_file', help='Path to the Word document')
    parser.add_argument('--embedded', action='store_true',
                        help='Embed images as base64 instead of external files')

    args = parser.parse_args()

    try:
        convert_word_to_markdown(args.word_file, embed_base64=args.embedded)
        sys.exit(0)
    except Exception as e:
        print(f"\n✗ Error: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
