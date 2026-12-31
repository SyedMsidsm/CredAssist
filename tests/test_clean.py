import pytest

from credassist.clean import MessageTooLong, clean_message, mask_private


@pytest.mark.parametrize("raw, masked", [
    ("My PAN is ABCDE1234F ok", "My PAN is [PAN hidden] ok"),
    ("pan abcde1234f", "pan [PAN hidden]"),
    ("Aadhaar 2345 6789 0123", "Aadhaar [number hidden]"),
    ("card 4111-1111-1111-1111", "card [number hidden]"),
    ("account 123456789012", "account [number hidden]"),
    ("A/C123456789012", "A/C[number hidden]"),
    ("card 3782 822463 10005", "card [number hidden]"),
    ("1234.5678.9012", "[number hidden]"),
    ("1234  5678  9012", "[number hidden]"),
    ("call +91 98765 43210", "call [number hidden]"),
    ("PAN ABCDE 1234 F", "PAN [PAN hidden]"),
])
def test_masks_private_numbers(raw, masked):
    assert mask_private(raw) == masked
    assert mask_private(masked) == masked


@pytest.mark.parametrize("text", [
    "My score went 640 650 700 710", "Loan of ₹25,00,000", "Paid on 30-12-2026", "I owe ₹90000", "about 5000 a month",
])
def test_leaves_normal_numbers(text):
    assert mask_private(text) == text


def test_length_limit():
    assert clean_message("  hi  ") == "hi"
    assert len(clean_message("a" * 1000)) == 1000
    with pytest.raises(MessageTooLong):
        clean_message("a" * 1001)


def test_characters_a_database_cannot_store_are_dropped():
    assert clean_message("hi\x00 there\ud800") == "hi there"
