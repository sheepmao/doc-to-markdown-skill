---
name: doc-to-markdown
description: Convert Word documents (.doc/.docx) to Markdown format with images extracted to separate folders for better readability and AI compatibility (project)
allowed-tools: [Bash, Read, Write, Glob, Grep]
---

# Word Document to Markdown Converter

## Overview

This skill enables Claude to convert Microsoft Word documents (.doc and .docx files) into clean, well-structured Markdown format with two image handling modes:

### Mode 1: External Images (Default)

- **AI-readable output**: Markdown files remain small and readable by Claude
- **Proper image references**: Images stored separately with relative paths
- **Better organization**: Images grouped in dedicated folders
- **Full content preservation**: All text, formatting, tables, and images preserved

### Mode 2: Embedded Base64 Images (`--embedded` flag)

- **Self-contained files**: Images embedded directly as base64 data URIs
- **Single-file distribution**: No external dependencies
- **Larger file size**: ~4x larger than original Word document
- **Use case**: When portability is more important than file size

## When to Use This Skill

Claude will automatically activate this skill when you ask to:
- Convert Word documents to Markdown
- Extract content from .doc or .docx files
- Transform documentation from Word format to Markdown
- Batch convert multiple Word files to Markdown
- Create AI-readable specification documents from Word files

## Key Advantages

### Why Extract Images Separately?

1. **AI Compatibility**:
   - Base64-embedded images create massive files (771KB for a 522KB document)
   - Large files exceed Claude's token limits (183K+ tokens)
   - Separate images keep Markdown files small and readable

2. **Better Organization**:
   - Images in dedicated folders (`document_images/`)
   - Easy to view, manage, and reference
   - Claude can read images when needed using the Read tool

3. **Human Readable**:
   - Clean Markdown without huge base64 strings
   - Proper image references like `![](document_images/image1.png)`
   - Works in any Markdown viewer

### Automatic Content Cleanup

The conversion automatically removes redundant content from Word documents:

**Word Comment Markers** (removed):
- `[///txt]`, `[/***]`, `[***/]`, `[txt///]`
- These are Word document internal markers with no meaning in Markdown

**Revision History** (removed):
- `~~strikethrough text~~` - Old content marked for deletion
- `(removed)` - Explicit removal markers
- Keeps only current, active content

**Word TOC Links** (removed):
- `[1 Arc 4](#_Toc200457262)` - Word-generated table of contents
- These links don't work properly in standard Markdown

**Result**: ~35% file size reduction with cleaner, more readable content

## Technical Details

### Conversion Process

This skill uses a Python script that performs 4 steps:
1. **Extracts images** from .docx files (stored as ZIP archives)
2. **Converts to Markdown** using markitdown CLI tool
3. **Replaces references** to point to extracted image files (using content-hash matching)
4. **Cleans up redundant content** automatically

**Main Script**: `.claude/skills/doc-to-markdown/convert_word_to_markdown.py`

**Commands**:

```bash
# External images mode (default) - images saved to separate folder
python3 convert_word_to_markdown.py <word-file>

# Embedded base64 mode - images embedded in markdown file
python3 convert_word_to_markdown.py --embedded <word-file>
```

**Supports**: Both `.doc` (legacy) and `.docx` (modern) formats

### Smart Image Handling

The converter includes several intelligent image processing features:

**1. Header/Footer Watermark Exclusion**:
- Automatically detects images in document headers/footers
- Excludes company logos and watermarks from conversion
- Only extracts content-relevant images

**2. Content-Hash Based Image Matching**:
- Uses MD5 hash matching to ensure correct image order
- Solves the problem where markitdown's image order differs from document XML order
- Guarantees Figure 1 maps to the correct image, Figure 2 to its image, etc.

**3. WMF/EMF to PNG Conversion**:
- Automatically converts Windows Metafile formats to PNG
- Uses LibreOffice headless mode for conversion
- Ensures images are viewable in all Markdown viewers

### How It Works

```python
# Step 1: Extract images from .docx (ZIP format)
# - Extracts from word/media/ directory
# - Excludes header/footer images (watermarks/logos)
# - Converts WMF/EMF to PNG using LibreOffice
# - Saves to <basename>_images/ folder

# Step 2: Analyze markitdown image order
# - Runs markitdown with --keep-data-uris to get full base64
# - Computes MD5 hash of each image
# - Matches hashes to extracted image files
# - Ensures correct image-to-reference mapping

# Step 3: Convert to Markdown
# - Uses: uvx --from 'markitdown[all]' markitdown
# - Creates Markdown with truncated image refs

# Step 4: Replace image references
# - Replaces: ![](data:image/png;base64...)
# - With: ![](document_images/imageX.png)
# - Uses content-hash matched order for accuracy

# Step 5: Clean up redundant content
# - Removes: [///txt], [/***], [***/], [txt///] (Word comment markers)
# - Removes: ~~strikethrough~~ text (revision history)
# - Removes: [1 Arc 4](#_Toc200457262) (Word TOC links)
# - Removes: (removed) markers
# - Reduces file by ~35% (e.g., 142 lines → 92 lines)
```

### Output Format

Converted Markdown files will include:
- Proper heading hierarchy (# ## ###)
- Markdown tables for Word tables
- Image references with relative paths
- Preserved lists and formatting (bold, italic, strikethrough)
- Clean, readable structure
- Chinese and English text fully preserved

### File Organization

Default output structure:
```
original-document.docx           # Original Word file
original-document.md             # Clean Markdown (2-3KB)
original-document_images/        # Extracted images folder
  ├── image1.png                 # ~155KB
  ├── image2.emf
  ├── image3.emf
  └── ...
```

## Usage Instructions

### Single File Conversion

When you ask to convert a Word document:
1. Claude runs the conversion script
2. Images are extracted to `<basename>_images/` folder
3. Markdown file is created with proper image references
4. Summary shows number of images and file sizes

### Batch Conversion

For multiple files:
1. Claude identifies all Word documents in the specified directory
2. Processes each file using the conversion script
3. Creates corresponding .md files and image folders
4. Provides detailed conversion summary

## Examples

### Example 1: Single Document Conversion
**User Request**: "Convert AV2_VE_DAMR_OPFL_arch_spec.docx to Markdown"

**Claude Actions**:
```bash
python3 .claude/skills/doc-to-markdown/convert_with_images.py AV2_VE_DAMR_OPFL_arch_spec.docx
```

**Result**:
```
Step 1: Extracting images...
✓ Extracted 13 images to AV2_VE_DAMR_OPFL_arch_spec_images/

Step 2: Converting to Markdown...
✓ Created AV2_VE_DAMR_OPFL_arch_spec.md (2,480 bytes)

Step 3: Replacing image references...
✓ Replaced 13 image references

Step 4: Cleaning up redundant content...
✓ Removed 50 redundant lines
  - Word comment markers
  - Revision history (strikethrough text)
  - Word TOC links
✓ Final AV2_VE_DAMR_OPFL_arch_spec.md (2,121 bytes, 92 lines)

✓ Conversion complete!
  Markdown: AV2_VE_DAMR_OPFL_arch_spec.md (92 lines)
  Images: AV2_VE_DAMR_OPFL_arch_spec_images/ (13 files)
```

### Example 2: Batch Conversion
**User Request**: "Convert all VE architecture documents to Markdown"

**Claude Actions**:
1. Find all matching .doc/.docx files
2. Convert each using the script
3. Create organized output structure
4. Report conversion statistics

### Example 3: Reading Converted Documents
**User Request**: "Analyze the DAMR/OPFL specification"

**Claude Actions**:
1. Read the Markdown file (small, readable)
2. Read referenced images when needed
3. Understand architecture with both text and diagrams

## Best Practices

1. **Original Files**: Original Word documents are never modified
2. **Image Folders**: One folder per document (`<name>_images/`)
3. **Relative Paths**: Images referenced with relative paths
4. **Quality Check**: Verify image count matches document
5. **Large Documents**: Conversion handles documents with many images efficiently
6. **Timeout**: 180-second timeout for large conversions

## Supported Formats

### Document Formats
- `.docx` (Office 2007+)
- `.doc` (legacy Office formats)

### Image Formats
- PNG (Portable Network Graphics)
- JPG/JPEG (JPEG images)
- EMF (Enhanced Metafile - Windows vector graphics)
- BMP, GIF, and other embedded formats

## Troubleshooting

**Issue**: Conversion fails with "MissingDependencyException"
- **Solution**: Ensure using `uvx --from 'markitdown[all]' markitdown` to include all dependencies

**Issue**: Image count mismatch
- **Solution**: This is normal - markitdown may skip some image formats
- **Solution**: The converter uses content-hash matching to ensure correct order for converted images

**Issue**: Images not displaying in Markdown viewer
- **Solution**: Ensure image folder is in the same directory as the .md file
- **Solution**: WMF/EMF files are automatically converted to PNG

**Issue**: Wrong image order (Figure 1 shows wrong diagram)
- **Solution**: The converter now uses content-hash matching to solve this
- **Solution**: Re-run conversion with the latest script version

**Issue**: Watermarks/logos appearing in converted images
- **Solution**: Header/footer images are now automatically excluded
- **Solution**: Check if logo is embedded in document body instead of header

**Issue**: Conversion fails for .doc files
- **Solution**: Requires LibreOffice installed (`brew install --cask libreoffice`)
- **Solution**: .doc files are automatically converted to .docx first

**Issue**: .doc conversion fails with "output file not found" (COMMON!)

- **Cause**: LibreOffice GUI is already running - headless mode cannot start
- **Solution**: Close all LibreOffice windows and quit the application
- **Solution**: Or run `killall soffice` before conversion
- **Verify**: Run `pgrep -lf soffice` - if it shows a process, LibreOffice is running

**Issue**: Python script not found
- **Solution**: Ensure script exists at `.claude/skills/doc-to-markdown/convert_with_images.py`

**Issue**: WMF/EMF conversion fails
- **Solution**: Install LibreOffice: `brew install --cask libreoffice`
- **Solution**: Check LibreOffice path in script matches your installation

## Limitations

- Complex Word formatting (custom styles, special fonts) may be simplified
- Embedded objects (like Excel charts) are converted to images
- Some advanced Word features may not have Markdown equivalents
- EMF files (vector graphics) may not display in all Markdown viewers
- Conversion quality depends on the complexity of the original document

## Additional Notes

- This skill works with both legacy (.doc) and modern (.docx) formats
- Converted files are UTF-8 encoded
- Markdown follows CommonMark specification with GitHub Flavored Markdown extensions
- Images retain their original format and quality
- Supports Chinese and English text content
- First run may take longer as dependencies are downloaded and cached by uvx
- Image extraction is fast (< 1 second even for many images)
- Claude can read both the Markdown and images for complete understanding
