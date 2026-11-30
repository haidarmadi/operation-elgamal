"""Operation ElGamal: bridge for Alice's and Bob's missions in the web version,
and for Eve's tampering demo at the end of Giant Numbers.

Like bridge.py, this file does no cryptography of its own. Every number comes
from the group's backend, unchanged: generate_keys and recover_secret
(key_generation.py), encrypt and encrypt_text (encryption.py), decrypt and
decrypt_text (decryption.py), maul_ciphertext (attacker.py). Results are returned as JSON strings, and big
numbers are sent as strings because JavaScript numbers lose precision beyond
2^53.

    toy_encrypt(8, 9, 3)  ->  '{"c1": 10, "c2": 8}'
"""
import json
import time

from attacker import maul_ciphertext
from decryption import decrypt, decrypt_text
from encryption import encrypt, encrypt_text
from key_generation import (BEGINNER, FFDHE3072, PrivateKey, PublicKey,
                            generate_keys, recover_secret)

TOY = BEGINNER          # the small clock: p = 23, g = 5
_real = {}              # Bob's real-size keys and the last letter sent with them


def _ms(start):
    return round((time.perf_counter() - start) * 1000, 1)


# -- the small clock (p = 23), worked out step by step by the player --------
def toy_keys(x):
    """Bob's key pair for the private key x the player picked."""
    public, private = generate_keys(TOY, x=int(x))
    return json.dumps({'p': TOY.p, 'g': TOY.g, 'x': private.x, 'y': public.y})


def toy_encrypt(y, m, k):
    """Alice locks the number m with Bob's public key y and her random k."""
    c1, c2 = encrypt(int(m), PublicKey(TOY, int(y)), k=int(k))
    return json.dumps({'c1': c1, 'c2': c2})


def toy_decrypt(x, c1, c2):
    """Bob opens (c1, c2) with his private key x. Also returns the mask Z."""
    private = PrivateKey(TOY, int(x))
    z = recover_secret(private, int(c1))
    m = decrypt((int(c1), int(c2)), private)
    return json.dumps({'z': z, 'z_inv': pow(z, -1, TOY.p), 'm': m})


# -- real-size keys (RFC 7919 ffdhe3072), text messages ----------------------
def real_keys():
    """Bob makes a fresh 3072-bit key pair."""
    start = time.perf_counter()
    public, private = generate_keys(FFDHE3072)
    ms = _ms(start)
    _real.clear()
    _real.update(public=public, private=private)
    return json.dumps({'ms': ms, 'g': FFDHE3072.g, 'bits': FFDHE3072.p.bit_length(),
                       'p': str(FFDHE3072.p), 'p_digits': len(str(FFDHE3072.p)),
                       'y': str(public.y), 'y_digits': len(str(public.y))})


def real_encrypt(text):
    """Alice locks a text message with Bob's real public key."""
    if 'public' not in _real:
        real_keys()
    start = time.perf_counter()
    ciphertext = encrypt_text(str(text), _real['public'])
    ms = _ms(start)
    _real['ciphertext'] = ciphertext
    c1, c2 = ciphertext[0]
    return json.dumps({'ms': ms, 'count': len(ciphertext), 'c1': str(c1), 'c2': str(c2),
                       'digits': len(str(c1))})


def real_decrypt():
    """Bob opens the last letter with his real private key."""
    start = time.perf_counter()
    text = decrypt_text(_real['ciphertext'], _real['private'])
    return json.dumps({'ms': _ms(start), 'text': text})


# -- Giant Numbers: Eve can't read the letter, but she can still change it ---
_pay = {}


def _mission_keys():
    """Bob's real key pair from the mission being played (bridge.py's engine)."""
    import bridge
    level = bridge.engine.level
    if level.public_key is None or level.group.toy:
        return generate_keys(FFDHE3072)
    return level.public_key, level.private_key


def payment_send(amount):
    """Alice locks a number (an amount of coins) with Bob's real public key."""
    public, private = _mission_keys()
    block = encrypt(int(amount), public)
    _pay.clear()
    _pay.update(public=public, private=private, sent=block, received=block)
    c1, c2 = block
    return json.dumps({'c1': str(c1), 'c2': str(c2), 'digits': len(str(c2))})


def payment_maul(factor):
    """Eve multiplies c2 by factor on the way. She uses no key at all."""
    changed = maul_ciphertext(_pay['sent'], int(factor), _pay['public'].group)
    _pay['received'] = changed
    return json.dumps({'c1': str(changed[0]), 'c2': str(changed[1]),
                       'c1_same': changed[0] == _pay['sent'][0]})


def payment_open():
    """Bob decrypts whatever reached him, with his private key."""
    return json.dumps({'m': str(decrypt(_pay['received'], _pay['private']))})
