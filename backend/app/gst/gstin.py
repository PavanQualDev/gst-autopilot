import re

from app.gst.states import state_name

CHARSET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
PAN_RE = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")
PAN_HOLDER_TYPES = set("PCHFATBLJG")
ENTITY_CODE_RE = re.compile(r"^[A-Z0-9]$")


class GstinParse:
    def __init__(
        self,
        gstin: str,
        format_valid: bool,
        checksum_valid: bool,
        problems: list[str],
        state_code: str | None = None,
        pan: str | None = None,
    ) -> None:
        self.gstin = gstin
        self.format_valid = format_valid
        self.checksum_valid = checksum_valid
        self.problems = problems
        self.state_code = state_code
        self.pan = pan

    @property
    def ok(self) -> bool:
        return self.format_valid and self.checksum_valid and not self.problems

    @property
    def state_name(self) -> str | None:
        return state_name(self.state_code) if self.state_code else None


def checksum_char(first14: str) -> str:
    total = 0
    for index, char in enumerate(first14):
        code = CHARSET.index(char)
        product = code * (1 if index % 2 == 0 else 2)
        total += product // 36 + product % 36
    return CHARSET[(36 - (total % 36)) % 36]


def parse_gstin(value: str) -> GstinParse:
    gstin = value.strip().upper()
    problems: list[str] = []
    if len(gstin) != 15 or any(char not in CHARSET for char in gstin):
        return GstinParse(gstin, False, False, ["GSTIN must be 15 letters or digits."])

    state_code = gstin[:2]
    pan = gstin[2:12]
    entity = gstin[12]
    default_z = gstin[13]
    check = gstin[14]
    format_ok = True

    if state_name(state_code) is None:
        problems.append("State code is not a known GST state or centre code.")
        format_ok = False
    if not PAN_RE.match(pan):
        problems.append("Characters 3 to 12 are not a PAN.")
        format_ok = False
    elif pan[3] not in PAN_HOLDER_TYPES:
        problems.append("PAN holder type (4th character) is not recognised.")
        format_ok = False
    if not ENTITY_CODE_RE.match(entity):
        problems.append("Entity code is invalid.")
        format_ok = False
    if default_z != "Z":
        problems.append("Character 14 must be Z for a standard GSTIN.")
        format_ok = False

    expected = checksum_char(gstin[:14])
    checksum_ok = check == expected
    if not checksum_ok:
        problems.append("GSTIN checksum does not match.")

    return GstinParse(
        gstin=gstin,
        format_valid=format_ok,
        checksum_valid=checksum_ok,
        problems=problems,
        state_code=state_code if state_name(state_code) else None,
        pan=pan if PAN_RE.match(pan) else None,
    )


def validate_pan(value: str | None) -> str | None:
    if value is None or value == "":
        return None
    pan = value.strip().upper()
    if not PAN_RE.match(pan) or pan[3] not in PAN_HOLDER_TYPES:
        raise ValueError("PAN format is invalid.")
    return pan
