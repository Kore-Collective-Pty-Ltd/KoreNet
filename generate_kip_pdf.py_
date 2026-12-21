#!/usr/bin/env python3
"""
KIP Payment Pack PDF Generator
Generates a professional PDF from the KIP payment pack markdown
"""

import markdown
import datetime
from pathlib import Path


def generate_kip_pdf():
    # Read the KIP payment pack markdown
    md_file = r"c:\Users\bryan\OneDrive - Kore Collective Pty Ltd\4 ONE 7 CONTENT\Documents 1\GitHub\KoreNet\KIP_Comprehensive_20m_Liquidity_Payment_Pack_20250925.md"

    try:
        with open(md_file, "r", encoding="utf-8") as f:
            md_content = f.read()
    except FileNotFoundError:
        print(f"Error: Could not find markdown file: {md_file}")
        return False

    # Convert markdown to HTML
    html_content = markdown.markdown(md_content, extensions=["tables"])

    # Add CSS styling for PDF
    css_style = """
        body { 
            font-family: Arial, sans-serif; 
            margin: 40px; 
            line-height: 1.6;
        }
        h1 { 
            color: #2c3e50; 
            border-bottom: 3px solid #3498db; 
            padding-bottom: 10px;
        }
        h2 { 
            color: #34495e; 
            border-bottom: 1px solid #bdc3c7; 
            padding-bottom: 5px;
        }
        table { 
            width: 100%; 
            border-collapse: collapse; 
            margin: 20px 0; 
            font-size: 12px;
        }
        th, td { 
            border: 1px solid #ddd; 
            padding: 12px; 
            text-align: left; 
        }
        th { 
            background-color: #3498db; 
            color: white; 
            font-weight: bold;
        }
        tr:nth-child(even) { 
            background-color: #f9f9f9; 
        }
        .signature { 
            margin-top: 30px; 
            font-style: italic; 
            border-top: 1px solid #ddd;
            padding-top: 20px;
        }
        .release-codes {
            background-color: #e8f5e8;
            padding: 15px;
            border-left: 4px solid #27ae60;
            margin: 20px 0;
        }
        .certificate {
            background-color: #fef9e7;
            padding: 15px;
            border: 2px solid #f39c12;
            margin: 20px 0;
            border-radius: 5px;
        }
    """

    # Create full HTML document
    full_html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>KIP Comprehensive Payment Pack - {datetime.datetime.now().strftime('%Y-%m-%d')}</title>
    <style>{css_style}</style>
</head>
<body>
{html_content}
<div class="signature">
    <p><strong>Generated:</strong> {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
    <p><strong>System:</strong> KoreNet Global Settlement Network</p>
    <p><strong>Document Type:</strong> KIP Payment Pack with Metadata and Release Certificate</p>
</div>
</body>
</html>"""

    # Try to generate PDF using weasyprint
    try:
        from weasyprint import HTML

        pdf_path = r"c:\Users\bryan\OneDrive - Kore Collective Pty Ltd\4 ONE 7 CONTENT\Documents 1\GitHub\KoreNet\KIP_Payment_Pack_20250925.pdf"
        HTML(string=full_html).write_pdf(pdf_path)
        print(f"✅ KIP Payment Pack PDF generated successfully: {pdf_path}")
        return True

    except ImportError:
        # Fallback: save as HTML if weasyprint not available
        html_path = r"c:\Users\bryan\OneDrive - Kore Collective Pty Ltd\4 ONE 7 CONTENT\Documents 1\GitHub\KoreNet\KIP_Payment_Pack_20250925.html"
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(full_html)
        print(f"⚠️  WeasyPrint not available. HTML generated instead: {html_path}")
        print("Install WeasyPrint with: pip install weasyprint")
        return True

    except Exception as e:
        print(f"❌ Error generating PDF: {e}")
        # Save HTML as fallback
        html_path = r"c:\Users\bryan\OneDrive - Kore Collective Pty Ltd\4 ONE 7 CONTENT\Documents 1\GitHub\KoreNet\KIP_Payment_Pack_20250925.html"
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(full_html)
        print(f"📄 HTML fallback generated: {html_path}")
        return True


if __name__ == "__main__":
    generate_kip_pdf()
