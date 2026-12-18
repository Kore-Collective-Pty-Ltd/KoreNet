#!/usr/bin/env python3
"""
Extract detailed letterhead information from Kore Collective template
"""

import zipfile
import xml.etree.ElementTree as ET
import os
import base64


def extract_letterhead_details():
    """Extract header, footer, and image details from the template"""
    docx_path = "/home/ubuntu/attachments/a308c3c6-0bb7-4862-8ebd-7027d7c1eeb1/Kore_Collective_Template_Final.docx"

    if not os.path.exists(docx_path):
        print("❌ Template file not found")
        return

    print("🔍 EXTRACTING KORE COLLECTIVE LETTERHEAD DETAILS")
    print("=" * 60)

    try:
        with zipfile.ZipFile(docx_path, "r") as docx:

            if "word/header1.xml" in docx.namelist():
                print("\n📄 HEADER CONTENT:")
                header_xml = docx.read("word/header1.xml")
                header_root = ET.fromstring(header_xml)

                for elem in header_root.iter():
                    if elem.text and elem.text.strip():
                        text_content = elem.text.strip()
                        if len(text_content) > 1:
                            print(f"  - {text_content}")

            if "word/footer1.xml" in docx.namelist():
                print("\n📄 FOOTER CONTENT:")
                footer_xml = docx.read("word/footer1.xml")
                footer_root = ET.fromstring(footer_xml)

                for elem in footer_root.iter():
                    if elem.text and elem.text.strip():
                        text_content = elem.text.strip()
                        if len(text_content) > 1:
                            print(f"  - {text_content}")

            if "word/document.xml" in docx.namelist():
                print("\n📋 MAIN DOCUMENT CONTENT:")
                document_xml = docx.read("word/document.xml")
                root = ET.fromstring(document_xml)

                namespaces = {
                    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
                }

                for t_elem in root.findall(".//w:t", namespaces):
                    if t_elem.text and t_elem.text.strip():
                        print(f"  - {t_elem.text.strip()}")

                for p_elem in root.findall(".//w:p", namespaces):
                    para_text = "".join(
                        [t.text or "" for t in p_elem.findall(".//w:t", namespaces)]
                    )
                    if para_text.strip():
                        print(f"  - Paragraph: {para_text.strip()}")

            if "word/media/image1.png" in docx.namelist():
                print("\n🖼️ LOGO IMAGE FOUND:")
                image_data = docx.read("word/media/image1.png")
                print(f"  - Image size: {len(image_data)} bytes")
                print(f"  - Image type: PNG")

                with open("/tmp/kore_collective_logo.png", "wb") as img_file:
                    img_file.write(image_data)
                print("  - Logo saved to: /tmp/kore_collective_logo.png")

            if "word/fontTable.xml" in docx.namelist():
                print("\n🔤 FONT INFORMATION:")
                font_xml = docx.read("word/fontTable.xml")
                font_root = ET.fromstring(font_xml)

                namespaces = {
                    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
                }
                for font in font_root.findall(".//w:font", namespaces):
                    font_name = font.get(
                        "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}name"
                    )
                    if font_name:
                        print(f"  - Font: {font_name}")

            if "word/styles.xml" in docx.namelist():
                print("\n🎨 STYLE INFORMATION:")
                styles_xml = docx.read("word/styles.xml")
                styles_root = ET.fromstring(styles_xml)

                namespaces = {
                    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
                }
                for style in styles_root.findall(".//w:style", namespaces):
                    style_id = style.get(
                        "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}styleId"
                    )
                    style_type = style.get(
                        "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}type"
                    )

                    name_elem = style.find(".//w:name", namespaces)
                    style_name = (
                        name_elem.get(
                            "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val"
                        )
                        if name_elem is not None
                        else "Unknown"
                    )

                    if style_id and style_type:
                        print(
                            f"  - Style: {style_name} (ID: {style_id}, Type: {style_type})"
                        )

                        color_elem = style.find(".//w:color", namespaces)
                        if color_elem is not None:
                            color_val = color_elem.get(
                                "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val"
                            )
                            if color_val:
                                print(f"    Color: #{color_val}")

                        sz_elem = style.find(".//w:sz", namespaces)
                        if sz_elem is not None:
                            size_val = sz_elem.get(
                                "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val"
                            )
                            if size_val:
                                print(f"    Font Size: {int(size_val)//2}pt")

    except Exception as e:
        print(f"❌ Error extracting details: {e}")
        import traceback

        traceback.print_exc()


if __name__ == "__main__":
    extract_letterhead_details()
