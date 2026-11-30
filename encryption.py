"""Classical ElGamal: encrypt a number or UTF-8 text."""
from key_generation import ephemeral_secret, validate_element, digit_to_element


def encrypt(message, public_key, *, k=None):
    """Encrypt a group element; return the pair (c1, c2).
    A supplied k is allowed only for deterministic educational challenges.
    Normal encryption always draws a fresh random k.
    """
    group = public_key.group
    validate_element(group, message, allow_identity=True)
    c1, z = ephemeral_secret(public_key, k=k)
    c2 = message * z % group.p
    return c1, c2


def encrypt_text(text, public_key):
    """Encode UTF-8 into group digits and encrypt each with fresh randomness.
    This simple educational format is NOT authenticated.
    """
    if not isinstance(text, str):
        raise TypeError('Expected text string.')
    group = public_key.group
    # A leading 1 preserves empty strings and leading zero bytes.
    value = int.from_bytes(b'\x01' + text.encode('utf-8'), 'big')
    blocks = []
    while value:
        value, digit = divmod(value, group.order)
        blocks.append(encrypt(digit_to_element(group, digit), public_key))
    return tuple(reversed(blocks))
