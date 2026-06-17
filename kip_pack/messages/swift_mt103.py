from dataclasses import dataclass
from datetime import datetime
from typing import Dict


@dataclass
class MT103Data:
    trn: str
    amount: float
    ccy: str
    value_date: datetime
    ordering_customer: str
    ordering_bic: str
    receiver_bic: str
    beneficiary_name: str
    beneficiary_account: str
    remittance_lines: list[str]
    uetr: str


def format_32a(dt: datetime, ccy: str, amount: float) -> str:
    return f"{dt.strftime('%y%m%d')}{ccy}{amount:.2f}"


def join_lines(lines: list[str]) -> str:
    return "\n".join(lines)


def build_mt103_text(d: MT103Data) -> str:
    b70 = join_lines(d.remittance_lines)
    txt = []
    txt.append(f":20:{d.trn}")
    txt.append(":23B:CRED")
    txt.append(f":32A:{format_32a(d.value_date, d.ccy, d.amount)}")
    txt.append(f":50K:{d.ordering_customer}")
    txt.append(f":52A:{d.ordering_bic}")
    txt.append(f":57A:{d.receiver_bic}")
    txt.append(f":59:/{d.beneficiary_account}\n{d.beneficiary_name}")
    txt.append(f":70:{b70}")
    txt.append(":71A:OUR")
    txt.append(":72:/ACK/REQUEST ACKNOWLEDGMENT")
    txt.append(f":121:{d.uetr}")
    return "\n".join(txt)


def build_mt103_fields(d: MT103Data) -> Dict[str, str]:
    return {
        "20": d.trn,
        "23B": "CRED",
        "32A": format_32a(d.value_date, d.ccy, d.amount),
        "50K": d.ordering_customer,
        "52A": d.ordering_bic,
        "57A": d.receiver_bic,
        "59": f"/{d.beneficiary_account}\n{d.beneficiary_name}",
        "70": join_lines(d.remittance_lines),
        "71A": "OUR",
        "72": "/ACK/REQUEST ACKNOWLEDGMENT",
        "121": d.uetr,
    }
