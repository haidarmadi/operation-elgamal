"""Optional hashed ElGamal mode: HKDF-SHA256 + AES-256-GCM."""
from dataclasses import dataclass
import secrets
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from key_generation import FFDHE3072, ephemeral_secret, validate_element

@dataclass(frozen=True)
class HybridCiphertext:
    c1: int
    nonce: bytes
    ciphertext: bytes  # cryptography appends the 16-byte authentication tag


def derive_key(public_key, c1, z):
    """Common HKDF and context for both hybrid encryption and decryption."""
    if public_key.group != FFDHE3072:
        raise ValueError('Hybrid mode requires FFDHE3072.')
    validate_element(FFDHE3072, c1)
    width = (FFDHE3072.p.bit_length() + 7) // 8
    # Bind the scheme version, recipient public key and ephemeral public key.
    context = (b'EECE455-Hybrid-ElGamal-v1\x00' +
               public_key.y.to_bytes(width, 'big') + c1.to_bytes(width, 'big'))
    key = HKDF(algorithm=hashes.SHA256(), length=32, salt=None,
               info=context).derive(z.to_bytes(width, 'big'))
    return key, context


def hybrid_encrypt(message, public_key):
    """Encrypt bytes or a UTF-8 string, using a fresh random k and nonce."""
    if public_key.group != FFDHE3072:
        raise ValueError('Hybrid mode requires FFDHE3072; generate separate keys.')
    if isinstance(message, str):
        message = message.encode('utf-8')
    if not isinstance(message, bytes):
        raise TypeError('Expected bytes or string.')
    c1, z = ephemeral_secret(public_key)
    key, context = derive_key(public_key, c1, z)
    nonce = secrets.token_bytes(12)
    ciphertext = AESGCM(key).encrypt(nonce, message, context)
    return HybridCiphertext(c1, nonce, ciphertext)
