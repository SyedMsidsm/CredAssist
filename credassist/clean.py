"""Length limit and masking. Runs before a message is saved or sent to the AI."""
import re

MAX_LENGTH = 1000
PAN = re.compile(r"(?<![A-Za-z])[A-Za-z]{5}\d{4}[A-Za-z](?![A-Za-z0-9])")
# Card and Aadhaar style: groups of four, 12 to 19 digits. Then any 9 to 19 digits in a row.
GROUPED = re.compile(r"(?<!\d)\d{4}(?:[ -]\d{4}){2,3}(?:[ -]\d{1,3})?(?!\d)")
LONG = re.compile(r"(?<!\d)\d{9,19}(?!\d)")


class MessageTooLong(ValueError):
    pass


def mask_private(text: str) -> str:
    text = PAN.sub("[PAN hidden]", text)
    text = GROUPED.sub("[number hidden]", text)
    return LONG.sub("[number hidden]", text)


def clean_message(text: str) -> str:
    text = text.strip()
    if len(text) > MAX_LENGTH:
        raise MessageTooLong(f"Messages can be up to {MAX_LENGTH} characters.")
    return mask_private(text)
