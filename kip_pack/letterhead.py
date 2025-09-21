import os
from dataclasses import dataclass
from typing import Dict, Any

@dataclass
class LetterheadConfig:
    company_name: str
    registration_number: str
    header_title: str
    footer_text: str
    theme_color: str
    bank_display_name: str

DEFAULT_LETTERHEAD = LetterheadConfig(
    company_name="Kore Collective Pty Ltd",
    registration_number="2020/118214/07",
    header_title="KIP Transaction Report Pack",
    footer_text="Confidential. Digital signatures and blockchain anchoring applied.",
    theme_color="#0b3d91",
    bank_display_name="Kore Collective Institutional Banking",
)

def load_bank_template(name: str) -> LetterheadConfig:
    templates_dir = os.path.join(os.path.dirname(__file__), "templates")
    p = os.path.join(templates_dir, f"{name}.json")
    if not os.path.exists(p):
        return DEFAULT_LETTERHEAD
    try:
        import json
        with open(p) as f:
            d = json.load(f)
        return LetterheadConfig(
            company_name=d.get("company_name", DEFAULT_LETTERHEAD.company_name),
            registration_number=d.get("registration_number", DEFAULT_LETTERHEAD.registration_number),
            header_title=d.get("header_title", DEFAULT_LETTERHEAD.header_title),
            footer_text=d.get("footer_text", DEFAULT_LETTERHEAD.footer_text),
            theme_color=d.get("theme_color", DEFAULT_LETTERHEAD.theme_color),
            bank_display_name=d.get("bank_display_name", DEFAULT_LETTERHEAD.bank_display_name),
        )
    except Exception:
        return DEFAULT_LETTERHEAD

def get_letterhead(config_name: str | None) -> LetterheadConfig:
    if not config_name:
        return DEFAULT_LETTERHEAD
    return load_bank_template(config_name)
