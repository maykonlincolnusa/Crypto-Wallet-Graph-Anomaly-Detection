from app.ops.doctor import run_doctor


def test_doctor_core_checks_pass() -> None:
    assert run_doctor() == 0
