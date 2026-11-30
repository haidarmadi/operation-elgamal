"""Classical ElGamal: recover a number or UTF-8 text."""
from key_generation import recover_secret, validate_element, element_to_digit


def decrypt(ciphertext, private_key):
    """Recover m = c2 * inverse(c1^x) mod p."""
    c1, c2 = ciphertext
    group = private_key.group
    validate_element(group, c2, allow_identity=True)
    z = recover_secret(private_key, c1)
    return c2 * pow(z, -1, group.p) % group.p


def decrypt_text(ciphertext, private_key):
    """Undo the text encoding. Format checks are not authentication."""
    group = private_key.group
    value = 0
    if not ciphertext:
        raise ValueError('Missing ciphertext blocks.')
    for block in ciphertext:
        digit = element_to_digit(group, decrypt(block, private_key))
        value = value * group.order + digit
    raw = value.to_bytes((value.bit_length() + 7) // 8, 'big')
    if not raw.startswith(b'\x01'):
        raise ValueError('Invalid text encoding.')
    return raw[1:].decode('utf-8')
