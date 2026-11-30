"""Recover the shared secret and authenticate/decrypt the AES-GCM message."""
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from key_generation import FFDHE3072, public_from_private, recover_secret
from hybrid_encryption import HybridCiphertext, derive_key


def hybrid_decrypt(packet, private_key):
    """Return plaintext bytes; raise InvalidTag on authentication failure."""
    if private_key.group != FFDHE3072:
        raise ValueError('Hybrid mode requires FFDHE3072.')
    if not isinstance(packet, HybridCiphertext):
        raise TypeError('Expected HybridCiphertext.')
    if not isinstance(packet.nonce, bytes) or len(packet.nonce) != 12:
        raise ValueError('Invalid AES-GCM nonce.')
    if not isinstance(packet.ciphertext, bytes) or len(packet.ciphertext) < 16:
        raise ValueError('Missing AES-GCM authentication tag.')
    z = recover_secret(private_key, packet.c1)
    public_key = public_from_private(private_key)
    key, context = derive_key(public_key, packet.c1, z)
    return AESGCM(key).decrypt(packet.nonce, packet.ciphertext, context)


def hybrid_decrypt_text(packet, private_key):
    return hybrid_decrypt(packet, private_key).decode('utf-8')
