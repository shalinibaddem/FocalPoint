from __future__ import annotations

from io import BytesIO
from decimal import Decimal

from backend.integrations.soap_adapter import SoapAdapter, SessionExpired


class SoapResponse:
    def __init__(self, xml: bytes) -> None:
        self.xml = xml

    def __enter__(self) -> "SoapResponse":
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def read(self) -> bytes:
        return self.xml


LOGIN_XML = b'''<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/" xmlns:core="http://starrhealth.example/core/v1"><soap:Body><core:LoginResponse><core:SessionToken>test-token</core:SessionToken><core:ExpiresInSeconds>300</core:ExpiresInSeconds></core:LoginResponse></soap:Body></soap:Envelope>'''

POLICY_XML = b'''<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/" xmlns:core="http://starrhealth.example/core/v1"><soap:Body><core:GetPolicyResponse><core:Policy><core:PolicyNumber>STH2400074</core:PolicyNumber><core:Plan>SMART</core:Plan><core:MemberName>Geeta Menon</core:MemberName><core:Age>52</core:Age><core:Gender>F</core:Gender><core:DateOfBirth>1974-03-09</core:DateOfBirth><core:SumInsured>500000</core:SumInsured><core:FirstPolicyStartDate>2024-01-20</core:FirstPolicyStartDate></core:Policy></core:GetPolicyResponse></soap:Body></soap:Envelope>'''

SESSION_EXPIRED_XML = b'''<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/" xmlns:core="http://starrhealth.example/core/v1"><soap:Body><soap:Fault><faultcode>soap:Server</faultcode><faultstring>SESSION_EXPIRED</faultstring></soap:Fault></soap:Body></soap:Envelope>'''


class SequenceOpener:
    def __init__(self, responses: list[bytes]) -> None:
        self.responses = responses
        self.calls = 0

    def __call__(self, request: object, timeout: float) -> SoapResponse:
        del timeout
        index = self.calls
        self.calls += 1
        if index >= len(self.responses):
            raise AssertionError("unexpected extra SOAP call")
        return SoapResponse(self.responses[index])


def test_login_and_get_policy() -> None:
    opener = SequenceOpener([LOGIN_XML, POLICY_XML])
    adapter = SoapAdapter(
        "http://example.test/core",
        "sandbox",
        "test-password",
        opener=opener,
    )

    policy = adapter.get_policy("STH2400074")

    assert policy.policy_number == "STH2400074"
    assert policy.plan == "SMART"
    assert policy.age == 52
    assert policy.sum_insured == Decimal("500000")
    assert opener.calls == 2


def test_session_expiry_renews_session_and_retries() -> None:
    opener = SequenceOpener([SESSION_EXPIRED_XML, LOGIN_XML, POLICY_XML])
    adapter = SoapAdapter(
        "http://example.test/core",
        "sandbox",
        "test-password",
        opener=opener,
    )
    adapter.session_token = "expired-token"

    policy = adapter.get_policy("STH2400074")

    assert policy.policy_number == "STH2400074"
    assert opener.calls == 3


def test_invalid_decision_is_rejected_before_submission() -> None:
    adapter = SoapAdapter("http://example.test/core", "sandbox", "test-password")

    try:
        adapter.submit_claim_decision("CLM001", "PENDING", Decimal("100"), "test")
    except ValueError:
        return

    raise AssertionError("invalid decision was accepted")
