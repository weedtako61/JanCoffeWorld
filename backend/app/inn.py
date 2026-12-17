from __future__ import annotations


def validate_inn(value: str) -> bool:
    inn = "".join(character for character in value if character.isdigit())
    if len(inn) == 10:
        coefficients = (2, 4, 10, 3, 5, 9, 4, 6, 8)
        checksum = sum(int(digit) * weight for digit, weight in zip(inn[:9], coefficients, strict=True)) % 11 % 10
        return checksum == int(inn[9])
    if len(inn) == 12:
        first_weights = (7, 2, 4, 10, 3, 5, 9, 4, 6, 8)
        second_weights = (3, 7, 2, 4, 10, 3, 5, 9, 4, 6, 8)
        first = sum(
            int(digit) * weight for digit, weight in zip(inn[:10], first_weights, strict=True)
        ) % 11 % 10
        second = sum(
            int(digit) * weight for digit, weight in zip(inn[:11], second_weights, strict=True)
        ) % 11 % 10
        return first == int(inn[10]) and second == int(inn[11])
    return False


def validate_bik(value: str) -> bool:
    return value.isdigit() and len(value) == 9


def validate_account(value: str) -> bool:
    return value.isdigit() and len(value) == 20
