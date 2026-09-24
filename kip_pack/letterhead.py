import os
from dataclasses import dataclass
from typing import Dict, Any, Optional


@dataclass
class LetterheadConfig:
    company_name: str
    registration_number: str
    header_title: str
    footer_text: str
    theme_color: str
    bank_display_name: str
    logo_path: Optional[str] = None
    header_bar_color: Optional[str] = None
    accent_color: Optional[str] = None
    font_family: Optional[str] = None
    body_font_size: int = 9
    heading_font_size: int = 14
    footer_font_size: int = 8
    slip_layout: bool = False
    header_compact: bool = True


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
            registration_number=d.get(
                "registration_number", DEFAULT_LETTERHEAD.registration_number
            ),
            header_title=d.get("header_title", DEFAULT_LETTERHEAD.header_title),
            footer_text=d.get("footer_text", DEFAULT_LETTERHEAD.footer_text),
            theme_color=d.get("theme_color", DEFAULT_LETTERHEAD.theme_color),
            bank_display_name=d.get(
                "bank_display_name", DEFAULT_LETTERHEAD.bank_display_name
            ),
            logo_path=d.get("logo_path"),
            header_bar_color=d.get("header_bar_color"),
            accent_color=d.get("accent_color"),
            font_family=d.get("font_family"),
            body_font_size=int(
                d.get("body_font_size", DEFAULT_LETTERHEAD.body_font_size)
            ),
            heading_font_size=int(
                d.get("heading_font_size", DEFAULT_LETTERHEAD.heading_font_size)
            ),
            footer_font_size=int(
                d.get("footer_font_size", DEFAULT_LETTERHEAD.footer_font_size)
            ),
            slip_layout=bool(d.get("slip_layout", DEFAULT_LETTERHEAD.slip_layout)),
            header_compact=bool(
                d.get("header_compact", DEFAULT_LETTERHEAD.header_compact)
            ),
        )
    except Exception:
        return DEFAULT_LETTERHEAD


def get_letterhead(config_name: str | None) -> LetterheadConfig:
    if not config_name:
        return DEFAULT_LETTERHEAD
    return load_bank_template(config_name)
