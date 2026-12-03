import pytest

from app.history.f1db import verify_sha256

ABC = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
NAME = "f1db-sql-postgresql.zip"


def _file(tmp_path):
    p = tmp_path / NAME
    p.write_bytes(b"abc")
    return p


def test_verify_sha256_accepts_matching_file(tmp_path):
    verify_sha256(_file(tmp_path), f"{ABC}  {NAME}\n")


def test_verify_sha256_rejects_mismatch(tmp_path):
    with pytest.raises(ValueError):
        verify_sha256(_file(tmp_path), f"{'0' * 64}  {NAME}\n")


def test_verify_sha256_rejects_missing_entry(tmp_path):
    with pytest.raises(ValueError):
        verify_sha256(_file(tmp_path), f"{ABC}  other.zip\n")
