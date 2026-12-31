"""Length limit and masking. Runs before a message is saved or sent to the AI."""
import re

MAX_LENGTH = 1000
PAN = re.compile(r"(?<![A-Za-z])(?:[A-Za-z]{5}\d{4}[A-Za-z]|[A-Z]{5} \d{4} [A-Z])(?![A-Za-z0-9])")
# Indian mobile numbers written in two halves
PHONE = re.compile(r"(?<!\d)(?:\+91[ -]?[6-9]\d{4}[ -]?\d{5}|[6-9]\d{4} \d{5})(?!\d)")
AMEX = re.compile(r"(?<!\d)\d{4}[ .-]{1,3}\d{6}[ .-]{1,3}\d{5}(?!\d)")
# Card and Aadhaar style: groups of four, 12 to 19 digits. Then any 9 to 19 digits in a row.
GROUPED = re.compile(r"(?<!\d)\d{4}(?:[ .-]{1,3}\d{4}){2,3}(?:[ .-]{1,3}\d{1,3})?(?!\d)")
LONG = re.compile(r"(?<!\d)\d{9,19}(?!\d)")


class MessageTooLong(ValueError):
    pass


def mask_private(text: str) -> str:
    text = PAN.sub("[PAN hidden]", text)
    for pattern in (PHONE, AMEX, GROUPED, LONG):
        text = pattern.sub("[number hidden]", text)
    return text


def tidy(text: str) -> str:
    """Trims, and drops characters a database cannot store."""
    return text.replace("\x00", "").encode("utf-8", "ignore").decode("utf-8").strip()


def clean_message(text: str) -> str:
    text = tidy(text)
    if len(text) > MAX_LENGTH:
        raise MessageTooLong(f"Messages can be up to {MAX_LENGTH} characters.")
    return mask_private(text)
