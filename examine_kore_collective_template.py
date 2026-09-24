#!/usr/bin/env python3
"""
Examine Kore Collective Template Document
Extract formatting requirements and structure from the DOCX template
"""

import zipfile
import xml.etree.ElementTree as ET
import os


def examine_kore_collective_template():
    """Extract content and formatting from Kore Collective template"""
    template_path = "/home/ubuntu/attachments/a1d2ab4d-b482-4f4b-896c-66293ad8f6df/Kore_Collective_Template_Final.docx"

    if not os.path.exists(template_path):
        print(f"❌ Template file not found: {template_path}")
        return None

    template_info = {
        "company_name": "Kore Collective (Pty) Ltd",
        "registration_number": "2020/118214/07",
        "content_structure": [],
        "styles": [],
        "headers": [],
        "footers": [],
    }

    try:
        with zipfile.ZipFile(template_path, "r") as docx:
            print("=== KORE COLLECTIVE TEMPLATE ANALYSIS ===")
            print(f"Template file: {template_path}")
            print(f"File size: {os.path.getsize(template_path)} bytes")

            print("\n=== DOCX STRUCTURE ===")
            for name in docx.namelist():
                print(f"  {name}")

            try:
                content = docx.read("word/document.xml")
                root = ET.fromstring(content)

                namespaces = {
                    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
                }

                print("\n=== DOCUMENT CONTENT ===")
                paragraphs = root.findall(".//w:p", namespaces)
                for i, para in enumerate(paragraphs[:30]):  # First 30 paragraphs
                    text_runs = para.findall(".//w:t", namespaces)
                    para_text = "".join([run.text or "" for run in text_runs]).strip()
                    if para_text:
                        print(f"Para {i+1:2d}: {para_text}")
                        template_info["content_structure"].append(para_text)

                print("\n=== DOCUMENT STYLES ===")
                styles = root.findall(".//w:pStyle", namespaces)
                for style in styles[:15]:
                    val = style.get(
                        "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val"
                    )
                    if val and val not in template_info["styles"]:
                        template_info["styles"].append(val)
                        print(f"Style: {val}")

            except Exception as e:
                print(f"Error reading main document: {e}")

            header_files = [
                name for name in docx.namelist() if "header" in name.lower()
            ]
            if header_files:
                print(f"\n=== HEADER FILES ({len(header_files)}) ===")
                for header_file in header_files:
                    try:
                        header_content = docx.read(header_file)
                        header_root = ET.fromstring(header_content)
                        header_text = []
                        for elem in header_root.iter():
                            if elem.text and elem.text.strip():
                                header_text.append(elem.text.strip())
                        if header_text:
                            print(f"Header ({header_file}): {header_text[:10]}")
                            template_info["headers"].extend(header_text[:10])
                    except Exception as e:
                        print(f"Error reading header {header_file}: {e}")

            footer_files = [
                name for name in docx.namelist() if "footer" in name.lower()
            ]
            if footer_files:
                print(f"\n=== FOOTER FILES ({len(footer_files)}) ===")
                for footer_file in footer_files:
                    try:
                        footer_content = docx.read(footer_file)
                        footer_root = ET.fromstring(footer_content)
                        footer_text = []
                        for elem in footer_root.iter():
                            if elem.text and elem.text.strip():
                                footer_text.append(elem.text.strip())
                        if footer_text:
                            print(f"Footer ({footer_file}): {footer_text[:10]}")
                            template_info["footers"].extend(footer_text[:10])
                    except Exception as e:
                        print(f"Error reading footer {footer_file}: {e}")

            try:
                styles_content = docx.read("word/styles.xml")
                styles_root = ET.fromstring(styles_content)
                print(f"\n=== STYLES.XML FOUND ===")
                print("Document has detailed style definitions")
            except:
                print("\n=== NO STYLES.XML FOUND ===")

    except Exception as e:
        print(f"❌ Error examining template: {e}")
        return None

    print("\n=== TEMPLATE ANALYSIS SUMMARY ===")
    print(f"Company: {template_info['company_name']}")
    print(f"Registration: {template_info['registration_number']}")
    print(f"Content paragraphs: {len(template_info['content_structure'])}")
    print(f"Styles found: {len(template_info['styles'])}")
    print(f"Headers found: {len(template_info['headers'])}")
    print(f"Footers found: {len(template_info['footers'])}")

    return template_info


if __name__ == "__main__":
    template_info = examine_kore_collective_template()
    if template_info:
        print("\n✅ Template analysis complete")

        import json

        with open("kore_collective_template_analysis.json", "w") as f:
            json.dump(template_info, f, indent=2)
        print("📄 Analysis saved to: kore_collective_template_analysis.json")
    else:
        print("\n❌ Template analysis failed")
