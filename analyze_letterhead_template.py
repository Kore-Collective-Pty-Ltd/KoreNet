#!/usr/bin/env python3
"""
Analyze Kore Collective letterhead template to understand formatting
"""

import zipfile
import xml.etree.ElementTree as ET
import os

def analyze_docx_template():
    """Analyze the DOCX template structure"""
    docx_path = '/home/ubuntu/attachments/a308c3c6-0bb7-4862-8ebd-7027d7c1eeb1/Kore_Collective_Template_Final.docx'
    
    if not os.path.exists(docx_path):
        print('❌ Template file not found')
        return
    
    print('📄 ANALYZING KORE COLLECTIVE LETTERHEAD TEMPLATE')
    print('=' * 60)
    
    try:
        with zipfile.ZipFile(docx_path, 'r') as docx:
            print('✅ Successfully opened DOCX file')
            
            print('\n📁 Files in DOCX:')
            for name in docx.namelist():
                print(f'  - {name}')
            
            if 'word/document.xml' in docx.namelist():
                document_xml = docx.read('word/document.xml')
                print('\n📋 Document structure extracted successfully')
                
                root = ET.fromstring(document_xml)
                print(f'Root element: {root.tag}')
                
                print('\n📝 Text content found:')
                text_count = 0
                for elem in root.iter():
                    if elem.text and elem.text.strip():
                        text_content = elem.text.strip()
                        if len(text_content) > 3:  # Skip very short text
                            print(f'  - {text_content[:100]}')
                            text_count += 1
                            if text_count > 20:  # Limit output
                                print('  - ... (more content)')
                                break
                
                if 'word/styles.xml' in docx.namelist():
                    styles_xml = docx.read('word/styles.xml')
                    styles_root = ET.fromstring(styles_xml)
                    print(f'\n🎨 Styles document found: {styles_root.tag}')
                
                header_files = [f for f in docx.namelist() if 'header' in f]
                footer_files = [f for f in docx.namelist() if 'footer' in f]
                
                if header_files:
                    print(f'\n📄 Header files found: {header_files}')
                if footer_files:
                    print(f'\n📄 Footer files found: {footer_files}')
                
            else:
                print('❌ No document.xml found in DOCX')
                
    except Exception as e:
        print(f'❌ Error analyzing template: {e}')

if __name__ == "__main__":
    analyze_docx_template()
