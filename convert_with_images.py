#!/usr/bin/env python3
"""
Convert Word documents to Markdown with images extracted to a separate folder.
This ensures the Markdown file is readable and images are properly referenced.
"""

import sys
import os
import re
import subprocess
import hashlib
import base64
from pathlib import Path
from zipfile import ZipFile
import shutil

def natural_sort_key(filename):
    """
    Sort key for natural sorting of filenames with numbers.
    e.g., image1, image2, image10 instead of image1, image10, image2
    """
    return [int(c) if c.isdigit() else c.lower() for c in re.split(r'(\d+)', filename)]

def find_libreoffice():
    """Find LibreOffice executable on the system"""
    possible_paths = [
        '/Applications/LibreOffice.app/Contents/MacOS/soffice',
        '/usr/bin/soffice',
        '/usr/local/bin/soffice',
        shutil.which('soffice'),
        shutil.which('libreoffice'),
    ]
    for path in possible_paths:
        if path and os.path.exists(path):
            return path
    return None

def convert_wmf_emf_to_png(image_path, output_dir):
    """
    Convert WMF/EMF files to PNG using LibreOffice.
    Returns the new filename if converted, or original filename if not needed.
    """
    filename = os.path.basename(image_path)
    name, ext = os.path.splitext(filename)

    # Only convert WMF and EMF files
    if ext.lower() not in ['.wmf', '.emf']:
        return filename

    soffice = find_libreoffice()
    if not soffice:
        print(f"  ⚠ LibreOffice not found, keeping {filename} as-is", file=sys.stderr)
        return filename

    try:
        # Use LibreOffice to convert to PNG
        cmd = [
            soffice,
            '--headless',
            '--convert-to', 'png',
            '--outdir', output_dir,
            image_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)

        new_filename = f"{name}.png"
        new_path = os.path.join(output_dir, new_filename)

        if os.path.exists(new_path):
            # Remove original WMF/EMF file
            os.remove(image_path)
            return new_filename
        else:
            print(f"  ⚠ Failed to convert {filename}", file=sys.stderr)
            return filename

    except Exception as e:
        print(f"  ⚠ Error converting {filename}: {e}", file=sys.stderr)
        return filename

def get_markitdown_image_hashes(docx_path):
    """
    Run markitdown with --keep-data-uris to get full base64 images,
    then extract their hashes in order. This tells us which images
    markitdown actually converted and in what order.
    """
    try:
        cmd = ['uvx', '--from', 'markitdown[all]', 'markitdown',
               '--keep-data-uris', docx_path]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

        if result.returncode != 0:
            return None

        # Find all base64 images
        pattern = r'!\[\]\(data:image/([^;]+);base64,([A-Za-z0-9+/=]+)\)'
        matches = re.findall(pattern, result.stdout)

        hashes = []
        for img_type, b64_data in matches:
            try:
                img_data = base64.b64decode(b64_data)
                img_hash = hashlib.md5(img_data).hexdigest()
                hashes.append(img_hash)
            except:
                hashes.append(None)

        return hashes
    except Exception as e:
        print(f"Warning: Could not get markitdown image hashes: {e}", file=sys.stderr)
        return None


def get_docx_image_hashes(docx_path, excluded_images):
    """
    Get MD5 hashes of all images in docx (excluding header/footer).
    Returns dict mapping hash -> filename.
    """
    hash_to_filename = {}
    try:
        with ZipFile(docx_path, 'r') as z:
            for name in z.namelist():
                if name.startswith('word/media/'):
                    filename = name.split('/')[-1]
                    if filename and filename not in excluded_images:
                        img_data = z.read(name)
                        img_hash = hashlib.md5(img_data).hexdigest()
                        hash_to_filename[img_hash] = filename
    except Exception as e:
        print(f"Warning: Could not get docx image hashes: {e}", file=sys.stderr)
    return hash_to_filename


def get_header_footer_images(docx_path):
    """
    Get list of images used in headers/footers (typically watermarks/logos).
    These should be excluded from document content images.
    """
    header_footer_images = set()
    try:
        with ZipFile(docx_path, 'r') as z:
            # Check all header and footer relationship files
            for name in z.namelist():
                if '_rels/header' in name or '_rels/footer' in name:
                    try:
                        rels_xml = z.read(name).decode('utf-8')
                        for match in re.finditer(r'Target="media/(image[^"]+)"', rels_xml):
                            header_footer_images.add(match.group(1))
                    except:
                        pass
    except Exception as e:
        print(f"Warning: Could not check header/footer images: {e}", file=sys.stderr)
    return header_footer_images


def get_image_order_from_docx(docx_path, exclude_header_footer=True):
    """
    Parse docx XML to get the order in which images appear in the document.
    Returns a list of image filenames in document order.
    Optionally excludes images from headers/footers (watermarks).
    """
    try:
        # Get header/footer images to exclude (watermarks/logos)
        excluded_images = set()
        if exclude_header_footer:
            excluded_images = get_header_footer_images(docx_path)
            if excluded_images:
                print(f"  Excluding {len(excluded_images)} header/footer images (watermarks)")

        with ZipFile(docx_path, 'r') as z:
            # Parse relationships file to map rId -> image filename
            rels_xml = z.read('word/_rels/document.xml.rels').decode('utf-8')

            rid_to_image = {}
            for match in re.finditer(r'Id="(rId\d+)"[^>]*Target="media/(image[^"]+)"', rels_xml):
                rid, img = match.groups()
                rid_to_image[rid] = img

            # Parse document.xml to get image references in order
            doc_xml = z.read('word/document.xml').decode('utf-8')

            # Find all rId references (both r:embed and r:id) in document order
            all_refs = re.findall(r'r:(?:embed|id)="(rId\d+)"', doc_xml)

            # Get images in document order (deduplicated, excluding header/footer images)
            doc_order_images = []
            seen = set()
            for rid in all_refs:
                if rid in rid_to_image and rid not in seen:
                    img = rid_to_image[rid]
                    # Skip header/footer images
                    if img not in excluded_images:
                        seen.add(rid)
                        doc_order_images.append(img)

            return doc_order_images, excluded_images
    except Exception as e:
        print(f"Warning: Could not parse docx structure: {e}", file=sys.stderr)
        return None, set()


def extract_images_from_docx(docx_path, output_dir):
    """Extract images from a .docx file to a directory and convert WMF/EMF to PNG.
    Excludes header/footer images (watermarks/logos).
    Uses content hash matching to ensure correct image order."""
    images_extracted = []

    # Create output directory
    os.makedirs(output_dir, exist_ok=True)

    try:
        # Get excluded images (header/footer)
        excluded_images = get_header_footer_images(docx_path)
        if excluded_images:
            print(f"  Excluding {len(excluded_images)} header/footer images (watermarks)")

        # Get hash -> filename mapping from docx
        hash_to_filename = get_docx_image_hashes(docx_path, excluded_images)

        # Extract all non-excluded images
        with ZipFile(docx_path, 'r') as zip_ref:
            for file in zip_ref.namelist():
                if file.startswith('word/media/'):
                    filename = os.path.basename(file)
                    if filename and filename not in excluded_images:
                        source = zip_ref.open(file)
                        target_path = os.path.join(output_dir, filename)
                        with open(target_path, 'wb') as target:
                            shutil.copyfileobj(source, target)
                        images_extracted.append(filename)

        # Convert WMF/EMF to PNG and update mappings
        wmf_emf_count = sum(1 for f in images_extracted if f.lower().endswith(('.wmf', '.emf')))
        conversion_map = {}
        if wmf_emf_count > 0:
            print(f"  Converting {wmf_emf_count} WMF/EMF files to PNG...")
            for img in images_extracted:
                img_path = os.path.join(output_dir, img)
                new_name = convert_wmf_emf_to_png(img_path, output_dir)
                conversion_map[img] = new_name
            images_extracted = [conversion_map.get(img, img) for img in images_extracted]

        # Update hash_to_filename with converted filenames
        updated_hash_to_filename = {}
        for h, fname in hash_to_filename.items():
            updated_hash_to_filename[h] = conversion_map.get(fname, fname)

        # Try content-based matching using markitdown hashes
        print("  Analyzing markitdown image order...")
        markitdown_hashes = get_markitdown_image_hashes(docx_path)

        if markitdown_hashes:
            # Build list of images in markitdown order
            markitdown_order = []
            for h in markitdown_hashes:
                if h and h in updated_hash_to_filename:
                    markitdown_order.append(updated_hash_to_filename[h])
                else:
                    markitdown_order.append(None)

            valid_count = sum(1 for img in markitdown_order if img is not None)
            print(f"  Matched {valid_count}/{len(markitdown_hashes)} images via content hash")

            if valid_count == len(markitdown_hashes) and valid_count > 0:
                print(f"  Using content-hash matched order for {valid_count} images")
                return markitdown_order

        # Fall back to document XML order
        doc_order, _ = get_image_order_from_docx(docx_path, exclude_header_footer=True)
        if doc_order:
            doc_order = [conversion_map.get(img, img) for img in doc_order]
            if len(doc_order) == len(images_extracted):
                print(f"  Using document XML order for {len(doc_order)} images")
                return doc_order

        # Final fallback: natural sort
        print(f"  Falling back to natural sort order")
        return sorted(images_extracted, key=natural_sort_key)

    except Exception as e:
        print(f"Error extracting images: {e}", file=sys.stderr)
        return []

def convert_to_markdown(docx_path, md_path):
    """Convert Word document to Markdown using markitdown (without embedded images)"""
    try:
        cmd = ['uvx', '--from', 'markitdown[all]', 'markitdown', docx_path, '-o', md_path]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=180)

        if result.returncode != 0:
            print(f"Error converting to markdown: {result.stderr}", file=sys.stderr)
            return False

        return True
    except subprocess.TimeoutExpired:
        print("Error: Conversion timed out after 180 seconds", file=sys.stderr)
        return False
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return False

def replace_image_references(md_path, images_dir_name, images, images_dir=None, embed_base64=False):
    """Replace base64 image placeholders with relative file paths or full base64 data.

    Args:
        md_path: Path to the markdown file
        images_dir_name: Name of the images directory (for path mode)
        images: List of image filenames in order
        images_dir: Full path to images directory (required for embed mode)
        embed_base64: If True, embed full base64 data instead of file paths
    """

    with open(md_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Count truncated image references
    truncated_refs = re.findall(r'!\[\]\(data:image/[^;]+;base64\.\.\.\)', content)

    if not truncated_refs:
        print("Warning: No truncated image references found", file=sys.stderr)
        return content

    print(f"Found {len(truncated_refs)} image references in Markdown")
    print(f"Extracted {len(images)} images from document")

    # Replace each truncated reference with actual image path or base64
    for i, img_ref in enumerate(truncated_refs):
        if i < len(images):
            img_filename = images[i]

            if embed_base64 and images_dir:
                # Read image and convert to base64
                img_path = os.path.join(images_dir, img_filename)
                try:
                    with open(img_path, 'rb') as img_file:
                        img_data = img_file.read()
                    b64_data = base64.b64encode(img_data).decode('utf-8')

                    # Determine mime type
                    ext = os.path.splitext(img_filename)[1].lower()
                    mime_types = {
                        '.png': 'image/png',
                        '.jpg': 'image/jpeg',
                        '.jpeg': 'image/jpeg',
                        '.gif': 'image/gif',
                        '.bmp': 'image/bmp',
                        '.webp': 'image/webp',
                    }
                    mime_type = mime_types.get(ext, 'image/png')

                    replacement = f"![](data:{mime_type};base64,{b64_data})"
                    content = content.replace(img_ref, replacement, 1)
                    print(f"  Embedded image {i+1}: {img_filename} ({len(b64_data)} chars)")
                except Exception as e:
                    print(f"  Warning: Could not embed {img_filename}: {e}", file=sys.stderr)
                    # Fall back to path reference
                    img_path_ref = f"{images_dir_name}/{img_filename}"
                    content = content.replace(img_ref, f"![]({img_path_ref})", 1)
            else:
                # Use relative path
                img_path_ref = f"{images_dir_name}/{img_filename}"
                content = content.replace(img_ref, f"![]({img_path_ref})", 1)
                print(f"  Replaced image {i+1}: {img_filename}")
        else:
            print(f"Warning: More image references than extracted images", file=sys.stderr)

    # Write back
    with open(md_path, 'w', encoding='utf-8') as f:
        f.write(content)

    return content

def clean_markdown_content(content, remove_strikethrough=True):
    """
    Clean up Markdown content by removing redundant markers and content.

    Removes:
    - Word comment markers: [///txt], [/***], [***/], [txt///]
    - Word TOC links: [1 Arc 4](#_Toc200457262)
    - Strikethrough revision history (optional)
    """
    lines = content.split('\n')
    cleaned_lines = []

    # Patterns to remove
    word_comment_markers = [
        r'^\[///txt\]$',
        r'^\[/\\\*\\\*\\\*\]$',
        r'^\[\\\*\\\*\\\*/\]$',
        r'^\[txt///\]$',
    ]

    skip_next_empty = False

    for i, line in enumerate(lines):
        # Skip Word comment markers
        if any(re.match(pattern, line.strip()) for pattern in word_comment_markers):
            skip_next_empty = True
            continue

        # Optionally remove strikethrough lines (revision history)
        if remove_strikethrough:
            # Remove lines that are entirely strikethrough or marked as removed
            if line.strip().startswith('~~') or '(removed)' in line.lower():
                # Also check if this is a list item with strikethrough content
                if re.match(r'^\s*\d+\.\s+\(removed\)', line.strip()):
                    continue
                if re.match(r'^~~.*~~$', line.strip()):
                    continue

        # Clean up Word TOC links
        if re.match(r'^\[.*\]\(#_Toc\d+\)$', line.strip()):
            # Skip Word-generated TOC links
            continue

        # Skip consecutive empty lines after removing markers
        if skip_next_empty and not line.strip():
            skip_next_empty = False
            continue

        skip_next_empty = False
        cleaned_lines.append(line)

    # Remove excessive blank lines (more than 2 consecutive)
    result = []
    blank_count = 0
    for line in cleaned_lines:
        if not line.strip():
            blank_count += 1
            if blank_count <= 2:
                result.append(line)
        else:
            blank_count = 0
            result.append(line)

    return '\n'.join(result)

def main():
    import argparse

    parser = argparse.ArgumentParser(
        description='Convert Word documents to Markdown with images'
    )
    parser.add_argument('docx_file', help='Path to the Word document')
    parser.add_argument('--embedded', action='store_true',
                        help='Embed images as base64 instead of external files')

    args = parser.parse_args()

    docx_path = args.docx_file
    embed_base64 = args.embedded

    if not os.path.exists(docx_path):
        print(f"Error: File not found: {docx_path}", file=sys.stderr)
        sys.exit(1)

    if not docx_path.lower().endswith(('.docx', '.doc')):
        print(f"Error: Not a Word document: {docx_path}", file=sys.stderr)
        sys.exit(1)

    # Determine output paths
    base_name = os.path.splitext(docx_path)[0]
    md_path = f"{base_name}.md"
    images_dir = f"{base_name}_images"
    images_dir_name = os.path.basename(images_dir)

    mode_str = "embedded base64" if embed_base64 else "external files"
    print(f"Converting: {docx_path}")
    print(f"Output MD: {md_path}")
    print(f"Image mode: {mode_str}")
    if not embed_base64:
        print(f"Images dir: {images_dir}")
    print()

    # Step 1: Extract images
    print("Step 1: Extracting images...")
    images = extract_images_from_docx(docx_path, images_dir)

    if images:
        print(f"✓ Extracted {len(images)} images to {images_dir}/")
        for img in images:
            img_path = os.path.join(images_dir, img)
            img_size = os.path.getsize(img_path)
            print(f"  - {img} ({img_size:,} bytes)")
    else:
        print("⚠ No images found in document")

    print()

    # Step 2: Convert to Markdown
    print("Step 2: Converting to Markdown...")
    if not convert_to_markdown(docx_path, md_path):
        print("✗ Conversion failed", file=sys.stderr)
        sys.exit(1)

    md_size = os.path.getsize(md_path)
    print(f"✓ Created {md_path} ({md_size:,} bytes)")
    print()

    # Step 3: Replace image references
    if images:
        print("Step 3: Replacing image references...")
        replace_image_references(md_path, images_dir_name, images,
                                 images_dir=images_dir, embed_base64=embed_base64)

        final_size = os.path.getsize(md_path)
        print(f"✓ Updated {md_path} ({final_size:,} bytes)")
    else:
        print("Step 3: Skipped (no images to reference)")

    print()

    # Step 4: Clean up redundant content
    print("Step 4: Cleaning up redundant content...")
    with open(md_path, 'r', encoding='utf-8') as f:
        original_content = f.read()

    original_lines = len(original_content.splitlines())
    cleaned_content = clean_markdown_content(original_content, remove_strikethrough=True)
    cleaned_lines = len(cleaned_content.splitlines())

    with open(md_path, 'w', encoding='utf-8') as f:
        f.write(cleaned_content)

    final_size = os.path.getsize(md_path)
    removed_lines = original_lines - cleaned_lines

    print(f"✓ Removed {removed_lines} redundant lines")
    print(f"  - Word comment markers ([///txt], [/***], etc.)")
    print(f"  - Revision history (strikethrough text)")
    print(f"  - Word TOC links")
    print(f"✓ Final {md_path} ({final_size:,} bytes, {cleaned_lines} lines)")

    # Step 5: Clean up images folder if embedded mode
    if embed_base64 and images and os.path.exists(images_dir):
        print()
        print("Step 5: Cleaning up temporary images folder...")
        shutil.rmtree(images_dir)
        print(f"✓ Removed {images_dir}/")

    print()
    print("=" * 60)
    print("✓ Conversion complete!")
    print(f"  Markdown: {md_path} ({cleaned_lines} lines, {final_size:,} bytes)")
    if images and not embed_base64:
        print(f"  Images: {images_dir}/ ({len(images)} files)")
    elif images and embed_base64:
        print(f"  Images: {len(images)} embedded as base64")
    print("=" * 60)

if __name__ == "__main__":
    main()
