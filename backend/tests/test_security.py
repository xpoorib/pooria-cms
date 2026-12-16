"""Tests for the Argon2 password hasher."""

from __future__ import annotations

import pytest

from app.security.passwords import PasswordHasher


@pytest.fixture
def hasher():
    # Use low cost for test speed but still Argon2id.
    return PasswordHasher(time_cost=1, memory_cost=8192, parallelism=1)


def test_hash_and_verify_roundtrip(hasher):
    h = hasher.hash("correct horse battery staple")
    assert h != "correct horse battery staple"
    assert h.startswith("$argon2id$")
    assert hasher.verify(h, "correct horse battery staple") is True


def test_verify_rejects_wrong_password(hasher):
    h = hasher.hash("right password")
    assert hasher.verify(h, "wrong password") is False


def test_verify_rejects_empty_inputs(hasher):
    assert hasher.verify("", "x") is False
    assert hasher.verify(hasher.hash("x"), "") is False


def test_hash_rejects_empty_password(hasher):
    with pytest.raises(ValueError):
        hasher.hash("")


def test_verify_handles_malformed_hash(hasher):
    # Garbage instead of a real hash -> False, never raises.
    assert hasher.verify("not-a-hash", "x") is False


def test_needs_rehash_detects_weak_params(hasher):
    weak = PasswordHasher(time_cost=1, memory_cost=8192, parallelism=1)
    strong = PasswordHasher(time_cost=2, memory_cost=16384, parallelism=2)
    h = weak.hash("pw")
    assert strong.needs_rehash(h) is True
    # A hash made with the same params does not need rehash.
    assert weak.needs_rehash(weak.hash("pw")) is False
