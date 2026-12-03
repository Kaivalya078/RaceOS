import pytest

from app.history.f1db import pinned_sha256, verify_sha256

ABC = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def _file(tmp_path):
    p = tmp_path / "f1db-sql-postgresql.zip"
    p.write_bytes(b"abc")
    return p


def test_verify_sha256_accepts_matching_file(tmp_path):
    verify_sha256(_file(tmp_path), ABC)


def test_verify_sha256_rejects_mismatch(tmp_path):
    with pytest.raises(ValueError):
        verify_sha256(_file(tmp_path), "0" * 64)


def test_pinned_sha256_is_kept_in_the_repo_for_the_current_release():
    from app.history import F1DB_VERSION
    assert pinned_sha256(F1DB_VERSION) == "e6a9cdbf78bea97e764e130ba11f8c37538d2e752ebdd7d03bc498ddb471c690"


def test_pinned_sha256_refuses_a_release_nobody_pinned():
    with pytest.raises(ValueError, match="pin"):
        pinned_sha256("v1999.1.0")
