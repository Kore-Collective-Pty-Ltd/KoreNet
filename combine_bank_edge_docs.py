#!/usr/bin/env python3
"""Combine all bank_edge_docs outputs into ONE folder organised by
continent -> 'Country Name (CC)' -> 'Bank Name (SWIFTBIC)'.

Sources (idempotent copies; originals untouched):
  bank_edge_docs_20261030_100423   (UG ZA NL GB US CA AU)
  bank_edge_docs_20261030_104002   (CD NA BW SZ LS)
  bank_edge_docs_20261030_144359/PH
  bank_edge_docs_global_20261030_151733
  macquarie_confirmations_statements_bank_edge_<ts> -> Australia (AU)

Output: bank_edge_docs_all/<CONTINENT>/<Country (CC)>/<Bank (BIC)>/...
"""

import json
import os
import re
import shutil

REPO = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(REPO, "bank_edge_docs_all")

ISO = {}
for pair in (
    "AD=Andorra|AE=United Arab Emirates|AF=Afghanistan|AG=Antigua and Barbuda|"
    "AI=Anguilla|AL=Albania|AM=Armenia|AO=Angola|AR=Argentina|AS=American Samoa|"
    "AT=Austria|AU=Australia|AW=Aruba|AZ=Azerbaijan|BA=Bosnia and Herzegovina|"
    "BB=Barbados|BD=Bangladesh|BE=Belgium|BF=Burkina Faso|BG=Bulgaria|"
    "BH=Bahrain|BI=Burundi|BJ=Benin|BL=Saint Barthelemy|BM=Bermuda|"
    "BN=Brunei|BO=Bolivia|BQ=Caribbean Netherlands|BR=Brazil|BS=Bahamas|"
    "BT=Bhutan|BW=Botswana|BY=Belarus|BZ=Belize|CA=Canada|"
    "CD=Democratic Republic of the Congo|CF=Central African Republic|"
    "CG=Congo|CH=Switzerland|CI=Ivory Coast|CK=Cook Islands|CL=Chile|"
    "CM=Cameroon|CN=China|CO=Colombia|CR=Costa Rica|CU=Cuba|CV=Cabo Verde|"
    "CW=Curacao|CY=Cyprus|CZ=Czechia|DE=Germany|DJ=Djibouti|DK=Denmark|"
    "DM=Dominica|DO=Dominican Republic|DZ=Algeria|EC=Ecuador|EE=Estonia|"
    "EG=Egypt|ER=Eritrea|ES=Spain|ET=Ethiopia|FI=Finland|FJ=Fiji|"
    "FK=Falkland Islands|FM=Micronesia|FO=Faroe Islands|FR=France|GA=Gabon|"
    "GB=United Kingdom|GD=Grenada|GE=Georgia|GF=French Guiana|GG=Guernsey|"
    "GH=Ghana|GI=Gibraltar|GL=Greenland|GM=Gambia|GN=Guinea|GP=Guadeloupe|"
    "GQ=Equatorial Guinea|GR=Greece|GT=Guatemala|GU=Guam|GW=Guinea-Bissau|"
    "GY=Guyana|HK=Hong Kong|HN=Honduras|HR=Croatia|HT=Haiti|HU=Hungary|"
    "ID=Indonesia|IE=Ireland|IL=Israel|IM=Isle of Man|IN=India|IQ=Iraq|"
    "IR=Iran|IS=Iceland|IT=Italy|JE=Jersey|JM=Jamaica|JO=Jordan|JP=Japan|"
    "KE=Kenya|KG=Kyrgyzstan|KH=Cambodia|KI=Kiribati|KM=Comoros|"
    "KN=Saint Kitts and Nevis|KP=North Korea|KR=South Korea|KW=Kuwait|"
    "KY=Cayman Islands|KZ=Kazakhstan|LA=Laos|LB=Lebanon|LC=Saint Lucia|"
    "LI=Liechtenstein|LK=Sri Lanka|LR=Liberia|LS=Lesotho|LT=Lithuania|"
    "LU=Luxembourg|LV=Latvia|LY=Libya|MA=Morocco|MC=Monaco|MD=Moldova|"
    "ME=Montenegro|MF=Saint Martin|MG=Madagascar|MH=Marshall Islands|"
    "MK=North Macedonia|ML=Mali|MM=Myanmar|MN=Mongolia|MO=Macau|"
    "MP=Northern Mariana Islands|MQ=Martinique|MR=Mauritania|MS=Montserrat|"
    "MT=Malta|MU=Mauritius|MV=Maldives|MW=Malawi|MX=Mexico|MY=Malaysia|"
    "MZ=Mozambique|NA=Namibia|NC=New Caledonia|NE=Niger|NG=Nigeria|"
    "NI=Nicaragua|NL=Netherlands|NO=Norway|NP=Nepal|NR=Nauru|NU=Niue|"
    "NZ=New Zealand|OM=Oman|PA=Panama|PE=Peru|PF=French Polynesia|"
    "PG=Papua New Guinea|PH=Philippines|PK=Pakistan|PL=Poland|"
    "PR=Puerto Rico|PS=Palestine|PT=Portugal|PW=Palau|PY=Paraguay|QA=Qatar|"
    "RE=Reunion|RO=Romania|RS=Serbia|RU=Russia|RW=Rwanda|SA=Saudi Arabia|"
    "SB=Solomon Islands|SC=Seychelles|SD=Sudan|SE=Sweden|SG=Singapore|"
    "SI=Slovenia|SK=Slovakia|SL=Sierra Leone|SM=San Marino|SN=Senegal|"
    "SO=Somalia|SR=Suriname|SS=South Sudan|ST=Sao Tome and Principe|"
    "SV=El Salvador|SX=Sint Maarten|SY=Syria|SZ=Eswatini|"
    "TC=Turks and Caicos Islands|TD=Chad|TG=Togo|TH=Thailand|TJ=Tajikistan|"
    "TL=Timor-Leste|TM=Turkmenistan|TN=Tunisia|TO=Tonga|TR=Turkiye|"
    "TT=Trinidad and Tobago|TV=Tuvalu|TW=Taiwan|TZ=Tanzania|UA=Ukraine|"
    "UG=Uganda|US=United States|UY=Uruguay|UZ=Uzbekistan|VA=Vatican City|"
    "VC=Saint Vincent and the Grenadines|VE=Venezuela|"
    "VG=British Virgin Islands|VI=US Virgin Islands|VN=Vietnam|VU=Vanuatu|"
    "WS=Samoa|XK=Kosovo|YE=Yemen|ZA=South Africa|ZM=Zambia|ZW=Zimbabwe"
).split("|"):
    k, v = pair.split("=", 1)
    ISO[k] = v

C2C = {}
for c in "ZA UG CD NA BW SZ LS ZW NG GH KE TZ MZ ZM MW AO CM CI SN ML BF NE TD SD ER ET DJ SO MG MU SC KM CV ST GQ GA CG CF BI RW TG BJ LR SL GN GW MR DZ MA TN LY EG SS".split():
    C2C[c] = "AFRICA"
for c in "GB IE FR DE NL BE LU CH AT LI MC AD SM IT ES PT MT GR CY PL CZ SK HU RO BG HR SI RS BA ME MK AL XK EE LV LT FI SE NO DK IS UA MD BY GI GG JE IM FO VA".split():
    C2C[c] = "EUROPE"
for c in "US CA MX DO AG VG AI KN LC VC BB GD TT JM HT BS BZ CR PA NI HN SV GT CU DM PR AW CW SX BM KY TC VI GP MQ BL MF MS BQ".split():
    C2C[c] = "AMERICAS"
for c in "BR AR CO PE CL UY PY VE EC BO GY SR GF FK".split():
    C2C[c] = "AMERICAS"
for c in "BH OM AE QA KW SA YE IQ IL JO LB SY TR PS".split():
    C2C[c] = "MIDDLE_EAST"
for c in "LK MV BD NP PK AF IN SG ID MY TH VN KH LA MM PH TL HK MO CN TW JP KR MN KZ UZ KG TJ TM".split():
    C2C[c] = "ASIA"
for c in "AU NZ FJ PG SB VU NC WS TO KI TV NR PW FM MH AS GU MP CK NU PF".split():
    C2C[c] = "OCEANIA"
C2C["CREDIT_UNIONS"] = "CREDIT_UNIONS"

BAD = re.compile(r'[<>:"/\\|?*]+')


def continent_of(country):
    return C2C.get(country.upper(), "OTHER")


def country_label(code):
    return f"{ISO.get(code.upper(), code)} ({code})"


def bank_label_map(country_dir):
    """Read manifest.json -> {bank_code: 'Name (BIC)'} for folder naming."""
    mpath = os.path.join(country_dir, "manifest.json")
    labels = {}
    if os.path.exists(mpath):
        try:
            man = json.load(open(mpath, encoding="utf-8"))
            for code, b in man.get("banks", {}).items():
                name = (b.get("bank_name") or code)
                name = re.sub(r"^Kore Collective Pty Ltd - ", "", name)
                name = BAD.sub(" ", name).strip()
                labels[code] = f"{name} ({b.get('swift', code)})"
        except Exception:
            pass
    return labels


def copy_bank_dirs(src_country_dir, dst_country_dir):
    labels = bank_label_map(src_country_dir)
    count = 0
    for entry in sorted(os.listdir(src_country_dir)):
        p = os.path.join(src_country_dir, entry)
        if os.path.isdir(p) and not entry.endswith(".zip") and entry not in (
                "letters", "confirmations", "statements", "vaults"):
            label = labels.get(entry, BAD.sub(" ", entry).strip())
            dst = os.path.join(dst_country_dir, label)
            if os.path.exists(dst):
                shutil.rmtree(dst)
            shutil.copytree(p, dst)
            count += 1
    return count


def main():
    manifest = {"continents": {}, "sources": []}
    sources = []

    for root in ("bank_edge_docs_20261030_100423",
                 "bank_edge_docs_20261030_104002",
                 "bank_edge_docs_20261030_144359",
                 "bank_edge_docs_global_20261030_151733"):
        rdir = os.path.join(REPO, root)
        if not os.path.isdir(rdir):
            continue
        for country in sorted(os.listdir(rdir)):
            cdir = os.path.join(rdir, country)
            if os.path.isdir(cdir):
                sources.append((country, cdir))

    for country, cdir in sources:
        cont = continent_of(country)
        dst = os.path.join(OUT, cont, country_label(country))
        os.makedirs(dst, exist_ok=True)
        n = copy_bank_dirs(cdir, dst)
        manifest["continents"].setdefault(cont, {}).setdefault(
            country_label(country), {"banks": 0})
        manifest["continents"][cont][country_label(country)]["banks"] += n
        manifest["sources"].append({"country": country, "from": cdir})

    # legacy Macquarie flat pack -> Australia
    for d in os.listdir(REPO):
        if d.startswith("macquarie_confirmations_statements_bank_edge_"):
            dst = os.path.join(OUT, "OCEANIA", country_label("AU"),
                               "Macquarie Bank (MACQAU2S)")
            for sub in ("confirmations", "statements", "vaults"):
                s = os.path.join(REPO, d, sub)
                if os.path.isdir(s):
                    os.makedirs(os.path.join(dst, sub), exist_ok=True)
                    for f in os.listdir(s):
                        shutil.copy2(os.path.join(s, f),
                                     os.path.join(dst, sub, f))
            manifest["continents"].setdefault("OCEANIA", {}).setdefault(
                country_label("AU"), {"banks": 0})
            manifest["continents"]["OCEANIA"][country_label("AU")]["banks"] += 1
            break

    total = sum(c["banks"] for cont in manifest["continents"].values()
                for c in cont.values())
    manifest["total_banks"] = total
    with open(os.path.join(OUT, "master_manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)
    for cont, cs in sorted(manifest["continents"].items()):
        print(f"{cont:14} {len(cs):3} countries, "
              f"{sum(c['banks'] for c in cs.values())} banks")
    print(f"\nCombined -> {OUT}  ({total} banks)")


if __name__ == "__main__":
    main()
