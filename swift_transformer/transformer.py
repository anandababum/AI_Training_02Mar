"""
Swift MT103 → ISO 20022 pacs.008.001.09 Transformer
Uses only Python standard library.

MT103 field mapping:
  :20:  Transaction Reference  → GrpHdr/MsgId, PmtId/InstrId + EndToEndId + TxId
  :23B: Bank Operation Code    → (credit transfer indicator, not mapped directly)
  :32A: Value Date/CCY/Amount  → IntrBkSttlmAmt, IntrBkSttlmDt
  :33B: Instructed Amount      → InstdAmt
  :50K: Ordering Customer      → Dbtr, DbtrAcct
  :52A: Ordering Institution   → DbtrAgt
  :53A: Sender's Correspondent → IntrmyAgt1
  :57A: Account with Inst.     → CdtrAgt
  :59:  Beneficiary Customer   → Cdtr, CdtrAcct
  :70:  Remittance Info        → RmtInf/Ustrd
  :71A: Details of Charges     → ChrgBr
"""

import re
import uuid
from datetime import datetime, timezone
import xml.etree.ElementTree as ET
from xml.dom.minidom import parseString

NS = 'urn:iso:std:iso:20022:tech:xsd:pacs.008.001.09'
ET.register_namespace('', NS)

CHARGE_MAP = {'SHA': 'SHAR', 'OUR': 'DEBT', 'BEN': 'CRED'}


# ─── XML helpers ──────────────────────────────────────────────────────────────

def _tag(name: str) -> str:
    return f'{{{NS}}}{name}'


def _sub(parent, tag: str, text: str = None, **attrs) -> ET.Element:
    elem = ET.SubElement(parent, _tag(tag), **attrs)
    if text is not None:
        elem.text = text
    return elem


# ─── MT103 parser ─────────────────────────────────────────────────────────────

def parse_mt103(content: str) -> dict:
    """Parse raw MT103 SWIFT message into a structured dict.

    Returns:
        {
          'sender_bic':   str | None,
          'receiver_bic': str | None,
          'mur':          str | None,
          'fields':       {tag: value, ...}
        }
    """
    result = {}

    # Block 1 — {1:F01ADCBAEAAXXX0000000000}
    m = re.search(r'\{1:F\d+([A-Z0-9]{8,11})\d+\}', content)
    if m:
        bic = m.group(1)
        result['sender_bic'] = bic if len(bic) == 11 else bic[:8] + 'XXX'

    # Block 2 — {2:I103DEUTDEFFXXXXN}  or  {2:O103...}
    m = re.search(r'\{2:[IO]\d+([A-Z0-9]{8,11})', content)
    if m:
        bic = m.group(1)
        result['receiver_bic'] = bic if len(bic) == 11 else bic[:8] + 'XXX'

    # Block 3 MUR — {108:...}
    m = re.search(r'\{108:([^}]+)\}', content)
    result['mur'] = m.group(1) if m else None

    # Block 4 — {4:\n...\n-}
    m = re.search(r'\{4:\r?\n?(.*?)\r?\n?-\}', content, re.DOTALL)
    if not m:
        raise ValueError("Block 4 not found in MT103 message")
    block4 = m.group(1)

    fields: dict[str, str] = {}
    current_tag: str | None = None
    current_lines: list[str] = []

    for line in block4.splitlines():
        line = line.rstrip('\r')
        tag_m = re.match(r':(\d{2}[A-Z]?):(.*)', line)
        if tag_m:
            if current_tag is not None:
                fields[current_tag] = '\n'.join(current_lines).strip()
            current_tag = tag_m.group(1)
            current_lines = [tag_m.group(2)]
        elif line == '-':
            break
        elif current_tag is not None:
            current_lines.append(line)

    if current_tag is not None:
        fields[current_tag] = '\n'.join(current_lines).strip()

    result['fields'] = fields
    return result


# ─── Field parsers ────────────────────────────────────────────────────────────

def _parse_party(value: str) -> dict:
    """Parse 50K / 59 party field.

    Format:
      /account          (optional)
      Name
      Address line 1
      Address line 2
    """
    lines = value.splitlines()
    account = None
    name = None
    address = []
    idx = 0

    if lines and lines[0].startswith('/'):
        raw = lines[0][1:]
        if raw.startswith('/'):      # strip /CC// prefix
            raw = raw[1:]
        account = raw.strip() or None
        idx = 1

    if idx < len(lines) and lines[idx].strip():
        name = lines[idx].strip()
        idx += 1

    for ln in lines[idx:]:
        if ln.strip():
            address.append(ln.strip())

    return {'account': account, 'name': name, 'address': address}


def _parse_32a(value: str) -> tuple[str, str, str]:
    """Parse :32A: YYMMDDCCCNNNNN,NN → (date_iso, currency, amount)."""
    m = re.match(r'(\d{6})([A-Z]{3})([\d,]+)', value)
    if not m:
        raise ValueError(f"Invalid :32A: value: {value!r}")
    date_iso = datetime.strptime(m.group(1), '%y%m%d').strftime('%Y-%m-%d')
    currency = m.group(2)
    amount = m.group(3).replace(',', '.')
    if '.' not in amount:
        amount += '.00'
    return date_iso, currency, amount


def _parse_33b(value: str) -> tuple[str | None, str | None]:
    """Parse :33B: CCCNNNNN,NN → (currency, amount)."""
    m = re.match(r'([A-Z]{3})([\d,]+)', value)
    if not m:
        return None, None
    currency = m.group(1)
    amount = m.group(2).replace(',', '.')
    if '.' not in amount:
        amount += '.00'
    return currency, amount


def _parse_bic_field(value: str) -> str:
    """Extract BIC from 52A / 53A / 57A field (first non-slash-only line)."""
    for line in value.splitlines():
        line = line.strip()
        if line and not line.startswith('/'):
            return line[:11]
    first = value.splitlines()[0].strip().lstrip('/') if value.strip() else ''
    return first[:11]


def _is_iban(s: str) -> bool:
    return bool(re.match(r'^[A-Z]{2}\d{2}[A-Z0-9]{4,}', s))


# ─── pacs.008.001.09 builder ──────────────────────────────────────────────────

def build_pacs008(parsed: dict) -> str:
    """Build ISO 20022 pacs.008.001.09 XML from a parsed MT103 dict.

    Returns pretty-printed XML string with UTF-8 declaration.
    """
    fields = parsed.get('fields', {})

    # Reference / identity
    txn_ref = fields.get('20', f'REF{uuid.uuid4().hex[:12].upper()}')

    # :32A: value date, settlement currency, amount
    date_iso, ccy, amount = _parse_32a(fields['32A'])

    # :33B: instructed amount (optional, may differ from settlement if FX)
    instr_ccy, instr_amt = None, None
    if '33B' in fields:
        instr_ccy, instr_amt = _parse_33b(fields['33B'])

    # Parties
    dbtr = _parse_party(fields.get('50K', fields.get('50A', fields.get('50F', ''))))
    cdtr = _parse_party(fields.get('59',  fields.get('59A', fields.get('59F', ''))))

    # Charge bearer — :71A: SHA→SHAR, OUR→DEBT, BEN→CRED
    charge_bearer = CHARGE_MAP.get(fields.get('71A', 'SHA').upper(), 'SHAR')

    # Agent BICs
    dbtr_agt_bic = (
        _parse_bic_field(fields['52A']) if '52A' in fields
        else (parsed.get('sender_bic') or 'NOTPROVIDED')
    )
    cdtr_agt_bic = (
        _parse_bic_field(fields['57A']) if '57A' in fields
        else (parsed.get('receiver_bic') or 'NOTPROVIDED')
    )
    intr_agt_bic = _parse_bic_field(fields['53A']) if '53A' in fields else None

    # ─── Assemble XML ─────────────────────────────────────────────────────────
    doc  = ET.Element(_tag('Document'))
    root = ET.SubElement(doc, _tag('FIToFICstmrCdtTrf'))

    # ── Group Header ──────────────────────────────────────────────────────────
    hdr = _sub(root, 'GrpHdr')
    _sub(hdr, 'MsgId',   txn_ref)
    _sub(hdr, 'CreDtTm', datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'))
    _sub(hdr, 'NbOfTxs', '1')

    si = _sub(hdr, 'SttlmInf')
    _sub(si, 'SttlmMtd', 'CLRG')

    if parsed.get('sender_bic'):
        _sub(_sub(hdr, 'InstgAgt'), 'FinInstnId')
        # re-fetch to attach BICFI properly
        instg = list(hdr)[-1]
        fi = list(instg)[0]
        _sub(fi, 'BICFI', parsed['sender_bic'])

    if parsed.get('receiver_bic'):
        instd = _sub(hdr, 'InstdAgt')
        fi = _sub(instd, 'FinInstnId')
        _sub(fi, 'BICFI', parsed['receiver_bic'])

    # ── Credit Transfer Transaction Info ──────────────────────────────────────
    tx = _sub(root, 'CdtTrfTxInf')

    # Payment identifiers
    pid = _sub(tx, 'PmtId')
    _sub(pid, 'InstrId',     txn_ref)
    _sub(pid, 'EndToEndId',  txn_ref)
    _sub(pid, 'TxId',        txn_ref)
    _sub(pid, 'UETR',        str(uuid.uuid4()))   # unique end-to-end tracking ref

    # Interbank settlement amount & value date
    amt_elem = ET.SubElement(tx, _tag('IntrBkSttlmAmt'), Ccy=ccy)
    amt_elem.text = amount
    _sub(tx, 'IntrBkSttlmDt', date_iso)

    # Instructed amount (if present and potentially different currency)
    if instr_ccy and instr_amt:
        ia_elem = ET.SubElement(tx, _tag('InstdAmt'), Ccy=instr_ccy)
        ia_elem.text = instr_amt

    # Charge bearer
    _sub(tx, 'ChrgBr', charge_bearer)

    # Intermediary agent (:53A:)
    if intr_agt_bic:
        fi = _sub(_sub(tx, 'IntrmyAgt1'), 'FinInstnId')
        _sub(fi, 'BICFI', intr_agt_bic)

    # Debtor (:50K:)
    d = _sub(tx, 'Dbtr')
    if dbtr['name']:
        _sub(d, 'Nm', dbtr['name'])
    if dbtr['address']:
        pstl = _sub(d, 'PstlAdr')
        for ln in dbtr['address'][:3]:
            _sub(pstl, 'AdrLine', ln)

    # Debtor account (:50K: account line)
    if dbtr['account']:
        di = _sub(_sub(tx, 'DbtrAcct'), 'Id')
        if _is_iban(dbtr['account']):
            _sub(di, 'IBAN', dbtr['account'])
        else:
            _sub(_sub(di, 'Othr'), 'Id', dbtr['account'])

    # Debtor agent (:52A:)
    fi = _sub(_sub(tx, 'DbtrAgt'), 'FinInstnId')
    _sub(fi, 'BICFI', dbtr_agt_bic)

    # Creditor agent (:57A:)
    fi = _sub(_sub(tx, 'CdtrAgt'), 'FinInstnId')
    _sub(fi, 'BICFI', cdtr_agt_bic)

    # Creditor (:59:)
    c = _sub(tx, 'Cdtr')
    if cdtr['name']:
        _sub(c, 'Nm', cdtr['name'])
    if cdtr['address']:
        pstl = _sub(c, 'PstlAdr')
        for ln in cdtr['address'][:3]:
            _sub(pstl, 'AdrLine', ln)

    # Creditor account (:59: account line)
    if cdtr['account']:
        ci = _sub(_sub(tx, 'CdtrAcct'), 'Id')
        if _is_iban(cdtr['account']):
            _sub(ci, 'IBAN', cdtr['account'])
        else:
            _sub(_sub(ci, 'Othr'), 'Id', cdtr['account'])

    # Remittance information (:70:)
    if '70' in fields:
        _sub(_sub(tx, 'RmtInf'), 'Ustrd', fields['70'])

    # ─── Pretty-print ─────────────────────────────────────────────────────────
    raw    = ET.tostring(doc, encoding='unicode')
    dom    = parseString(raw)
    pretty = dom.toprettyxml(indent='  ', encoding=None)
    pretty = pretty.replace(
        '<?xml version="1.0" ?>',
        '<?xml version="1.0" encoding="UTF-8"?>'
    )
    return pretty


# ─── File-level transform ─────────────────────────────────────────────────────

def transform_file(input_path, output_dir) -> dict:
    """Transform one MT103 .txt file → pacs.008.001.09 .xml file.

    Returns a result dict with keys: status, input, output, ref, amount, error.
    """
    from pathlib import Path
    input_path  = Path(input_path)
    output_dir  = Path(output_dir)

    try:
        content  = input_path.read_text(encoding='utf-8', errors='replace')
        parsed   = parse_mt103(content)
        xml_out  = build_pacs008(parsed)
        out_name = f'PACS008_{input_path.stem}.xml'
        out_path = output_dir / out_name
        out_path.write_text(xml_out, encoding='utf-8')

        f = parsed['fields']
        date_iso, ccy, amount = _parse_32a(f.get('32A', '000101USD0,00'))
        return {
            'status':   'ok',
            'input':    input_path.name,
            'output':   out_name,
            'ref':      f.get('20', ''),
            'amount':   f'{ccy} {amount}',
            'valueDate': date_iso,
        }
    except Exception as exc:
        return {
            'status': 'error',
            'input':  input_path.name,
            'output': None,
            'error':  str(exc),
        }
