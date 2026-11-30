"""Shared ElGamal mathematics. Toy groups are for education only."""
from dataclasses import dataclass
import secrets

@dataclass(frozen=True)
class Group:
    name: str
    p: int
    g: int
    order: int
    toy: bool

# Full multiplicative groups for the game's deliberately weak challenges.
BEGINNER = Group('beginner', 23, 5, 22, True)
INTERMEDIATE = Group('intermediate', 467, 2, 466, True)
# Level 3: safe prime 65063 = 2 * 32531 + 1; generator of order 65062.
ADVANCED = Group('advanced', 65063, 5, 65062, True)

# RFC 7919 Appendix A.2: safe prime, generator 2 of order (p-1)/2.
_P = int('''FFFFFFFF FFFFFFFF ADF85458 A2BB4A9A AFDC5620 273D3CF1
D8B9C583 CE2D3695 A9E13641 146433FB CC939DCE 249B3EF9
7D2FE363 630C75D8 F681B202 AEC4617A D3DF1ED5 D5FD6561
2433F51F 5F066ED0 85636555 3DED1AF3 B557135E 7F57C935
984F0C70 E0E68B77 E2A689DA F3EFE872 1DF158A1 36ADE735
30ACCA4F 483A797A BC0AB182 B324FB61 D108A94B B2C8E3FB
B96ADAB7 60D7F468 1D4F42A3 DE394DF4 AE56EDE7 6372BB19
0B07A7C8 EE0A6D70 9E02FCE1 CDF7E2EC C03404CD 28342F61
9172FE9C E98583FF 8E4F1232 EEF28183 C3FE3B1B 4C6FAD73
3BB5FCBC 2EC22005 C58EF183 7D1683B2 C6F34A26 C1B2EFFA
886B4238 611FCFDC DE355B3B 6519035B BC34F4DE F99C0238
61B46FC9 D6E6C907 7AD91D26 91F7F7EE 598CB0FA C186D91C
AEFE1309 85139270 B4130C93 BC437944 F4FD4452 E2D74DD3
64F2E21E 71F54BFF 5CAE82AB 9C9DF69E E86D2BC5 22363A0D
ABC52197 9B0DEADA 1DBF9A42 D5C4484E 0ABCD06B FA53DDEF
3C1B20EE 3FD59D7C 25E41D2B 66C62E37 FFFFFFFF FFFFFFFF'''.replace(' ', '').replace('\n', ''), 16)
FFDHE3072 = Group('ffdhe3072', _P, 2, (_P-1)//2, False)
GROUPS = (BEGINNER, INTERMEDIATE, ADVANCED, FFDHE3072)

@dataclass(frozen=True)
class PublicKey:
    group: Group
    y: int

@dataclass(frozen=True)
class PrivateKey:
    group: Group
    x: int


def validate_group(group):
    if not isinstance(group, Group) or group not in GROUPS:
        raise ValueError('Choose a predefined group.')


def validate_element(group, value, *, allow_identity=False):
    """Reject out-of-range elements and elements outside the selected group."""
    validate_group(group)
    if type(value) is not int or not 1 <= value < group.p:
        raise ValueError('Invalid group element.')
    if value == 1 and not allow_identity:
        raise ValueError('Identity is not allowed here.')
    if not group.toy and pow(value, group.order, group.p) != 1:
        raise ValueError('Element is not in the prime-order subgroup.')


def validate_private_key(private_key):
    if not isinstance(private_key, PrivateKey):
        raise TypeError('Expected PrivateKey.')
    validate_group(private_key.group)
    if type(private_key.x) is not int or not 1 <= private_key.x < private_key.group.order:
        raise ValueError('Invalid private exponent.')


def public_from_private(private_key):
    validate_private_key(private_key)
    group = private_key.group
    return PublicKey(group, pow(group.g, private_key.x, group.p))


def generate_keys(group=BEGINNER, *, x=None):
    """Return (public_key, private_key). Explicit x is for toy puzzles only."""
    validate_group(group)
    if x is None:
        x = secrets.randbelow(group.order - 1) + 1
    elif not group.toy:
        raise ValueError('Explicit private keys are only allowed in toy puzzles.')
    private_key = PrivateKey(group, x)
    return public_from_private(private_key), private_key


def ephemeral_secret(public_key, *, k=None):
    """Shared sender step: return c1 = g^k and Z = y^k (mod p)."""
    if not isinstance(public_key, PublicKey):
        raise TypeError('Expected PublicKey.')
    group = public_key.group
    validate_element(group, public_key.y)
    if k is None:
        k = secrets.randbelow(group.order - 1) + 1
    elif not group.toy:
        raise ValueError('Explicit k is only allowed in toy puzzles.')
    if type(k) is not int or not 1 <= k < group.order:
        raise ValueError('Invalid ephemeral exponent.')
    return pow(group.g, k, group.p), pow(public_key.y, k, group.p)


def recover_secret(private_key, c1):
    """Shared receiver step: Z = c1^x mod p."""
    validate_private_key(private_key)
    validate_element(private_key.group, c1)
    return pow(c1, private_key.x, private_key.group.p)


def digit_to_element(group, digit):
    """Reversible integer digit encoding for the optional classical text API."""
    validate_group(group)
    if type(digit) is not int or not 0 <= digit < group.order:
        raise ValueError('Invalid digit.')
    a = digit + 1
    # For this safe prime p = 3 mod 4, exactly one of a and -a is a square.
    if not group.toy and pow(a, group.order, group.p) != 1:
        a = group.p - a
    return a


def element_to_digit(group, element):
    validate_element(group, element, allow_identity=True)
    return (element if group.toy else min(element, group.p - element)) - 1
