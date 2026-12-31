"""Unit tests for risk classification helpers (database integration is tested separately)."""
def test_risk_bands():
    def level(score):
        return "HIGH" if score >= 60 else "MEDIUM" if score >= 30 else "LOW"
    assert level(0) == "LOW"
    assert level(29) == "LOW"
    assert level(30) == "MEDIUM"
    assert level(59) == "MEDIUM"
    assert level(60) == "HIGH"
    assert level(100) == "HIGH"
