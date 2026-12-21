from __future__ import annotations

import os
import time
import urllib.error
import urllib.request
import uuid
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from decimal import Decimal
from typing import Callable


SOAP_NAMESPACE = "http://starrhealth.example/core/v1"
SOAP_ENV_NAMESPACE = "http://schemas.xmlsoap.org/soap/envelope/"
NS = {"soap": SOAP_ENV_NAMESPACE, "core": SOAP_NAMESPACE}


class SoapCoreError(RuntimeError):
    pass


class SessionExpired(SoapCoreError):
    pass


@dataclass(frozen=True)
class Policy:
    policy_number: str
    plan: str
    member_name: str
    age: int
    gender: str
    date_of_birth: str
    sum_insured: Decimal
    first_policy_start_date: str


@dataclass(frozen=True)
class ClaimStatus:
    status: str
    reference_number: str | None
    payable_amount: Decimal | None


class SoapAdapter:
    def __init__(
        self,
        endpoint: str,
        username: str,
        password: str,
        timeout_seconds: float = 12.0,
        max_attempts: int = 3,
        opener: Callable[..., object] | None = None,
    ) -> None:
        self.endpoint = endpoint.replace("http://", "https://", 1)
        self.username = username
        self.password = password
        self.timeout_seconds = timeout_seconds
        self.max_attempts = max_attempts
        self.opener = opener or urllib.request.urlopen
        self.session_token: str | None = None
        self.session_calls = 0

    @classmethod
    def from_environment(cls) -> "SoapAdapter":
        endpoint = os.getenv("SOAP_ENDPOINT")
        username = os.getenv("SOAP_USERNAME")
        password = os.getenv("SOAP_PASSWORD")
        if not endpoint or not username or not password:
            raise SoapCoreError("SOAP_ENDPOINT, SOAP_USERNAME and SOAP_PASSWORD are required")
        return cls(endpoint=endpoint, username=username, password=password)

    def _envelope(self, body: str) -> bytes:
        envelope = (
            '<soap:Envelope xmlns:soap="%s" xmlns:core="%s">'
            '<soap:Body>%s</soap:Body></soap:Envelope>'
        ) % (SOAP_ENV_NAMESPACE, SOAP_NAMESPACE, body)
        return envelope.encode("utf-8")

    @staticmethod
    def _xml_escape(value: object) -> str:
        return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    def _call(self, operation: str, body: str) -> ET.Element:
        payload = self._envelope(body)
        request = urllib.request.Request(
            self.endpoint,
            data=payload,
            method="POST",
            headers={
                "Content-Type": "text/xml; charset=utf-8",
                "SOAPAction": f"{SOAP_NAMESPACE}/{operation}",
                "Accept": "text/xml",
            },
        )

        last_error: Exception | None = None
        for attempt in range(1, self.max_attempts + 1):
            try:
                with self.opener(request, timeout=self.timeout_seconds) as response:
                    raw = response.read()
                root = ET.fromstring(raw)
                fault = root.find(".//soap:Fault", NS)
                if fault is not None:
                    fault_text = " ".join(fault.itertext()).strip()
                    if "SESSION_EXPIRED" in fault_text:
                        raise SessionExpired("SOAP session expired")
                    raise SoapCoreError(fault_text)
                return root
            except SessionExpired:
                raise
            except (TimeoutError, urllib.error.URLError, urllib.error.HTTPError) as exc:
                last_error = exc
                if attempt < self.max_attempts:
                    time.sleep(min(2 ** (attempt - 1), 4))

        raise SoapCoreError(f"SOAP call failed after {self.max_attempts} attempts") from last_error

    def login(self) -> str:
        root = self._call(
            "Login",
            f"<core:Login><core:Username>{self._xml_escape(self.username)}</core:Username>"
            f"<core:Password>{self._xml_escape(self.password)}</core:Password></core:Login>",
        )
        node = root.find(".//core:LoginResponse/core:SessionToken", NS)
        if node is None or not node.text:
            raise SoapCoreError("Login response did not contain a session token")
        self.session_token = node.text
        self.session_calls = 0
        return self.session_token

    def _ensure_session(self) -> str:
        if not self.session_token:
            return self.login()
        return self.session_token

    def _renew_after_expiry(self, operation: Callable[[], object]) -> object:
        try:
            return operation()
        except SessionExpired:
            self.login()
            return operation()

    def get_policy(self, policy_number: str) -> Policy:
        def operation() -> Policy:
            token = self._ensure_session()
            root = self._call(
                "GetPolicy",
                f"<core:GetPolicy><core:SessionToken>{self._xml_escape(token)}</core:SessionToken>"
                f"<core:PolicyNumber>{self._xml_escape(policy_number)}</core:PolicyNumber></core:GetPolicy>",
            )
            node = root.find(".//core:GetPolicyResponse/core:Policy", NS)
            if node is None:
                raise SoapCoreError("GetPolicy response did not contain Policy")

            def text(tag: str) -> str:
                child = node.find(f"core:{tag}", NS)
                if child is None or child.text is None:
                    raise SoapCoreError(f"GetPolicy response missing {tag}")
                return child.text

            return Policy(
                policy_number=text("PolicyNumber"),
                plan=text("Plan"),
                member_name=text("MemberName"),
                age=int(text("Age")),
                gender=text("Gender"),
                date_of_birth=text("DateOfBirth"),
                sum_insured=Decimal(text("SumInsured")),
                first_policy_start_date=text("FirstPolicyStartDate"),
            )

        return self._renew_after_expiry(operation)

    def submit_claim_decision(
        self,
        claim_id: str,
        decision: str,
        payable_amount: Decimal,
        remarks: str,
        request_id: str | None = None,
    ) -> ClaimStatus:
        normalized_decision = decision.upper()
        if normalized_decision not in {"APPROVE", "PARTIAL", "REJECT", "QUERY"}:
            raise ValueError("decision must be APPROVE, PARTIAL, REJECT or QUERY")

        stable_request_id = request_id or f"{claim_id}:{uuid.uuid4()}"

        def operation() -> ClaimStatus:
            token = self._ensure_session()
            root = self._call(
                "SubmitClaimDecision",
                f"<core:SubmitClaimDecision>"
                f"<core:SessionToken>{self._xml_escape(token)}</core:SessionToken>"
                f"<core:ClaimId>{self._xml_escape(claim_id)}</core:ClaimId>"
                f"<core:Decision>{normalized_decision}</core:Decision>"
                f"<core:PayableAmount>{payable_amount.quantize(Decimal('0.01'))}</core:PayableAmount>"
                f"<core:Remarks>{self._xml_escape(remarks)}</core:Remarks>"
                f"<core:RequestId>{self._xml_escape(stable_request_id)}</core:RequestId>"
                f"</core:SubmitClaimDecision>",
            )
            response = root.find(".//core:SubmitClaimDecisionResponse", NS)
            if response is None:
                raise SoapCoreError("SubmitClaimDecision response missing")

            def optional(tag: str) -> str | None:
                node = response.find(f"core:{tag}", NS)
                return node.text if node is not None and node.text else None

            payable_text = optional("PayableAmount")
            return ClaimStatus(
                status=optional("Status") or "UNKNOWN",
                reference_number=optional("ReferenceNumber"),
                payable_amount=Decimal(payable_text) if payable_text is not None else None,
            )

        return self._renew_after_expiry(operation)

    def get_claim_status(self, claim_id: str) -> ClaimStatus:
        def operation() -> ClaimStatus:
            token = self._ensure_session()
            root = self._call(
                "GetClaimStatus",
                f"<core:GetClaimStatus><core:SessionToken>{self._xml_escape(token)}</core:SessionToken>"
                f"<core:ClaimId>{self._xml_escape(claim_id)}</core:ClaimId></core:GetClaimStatus>",
            )
            response = root.find(".//core:GetClaimStatusResponse", NS)
            if response is None:
                raise SoapCoreError("GetClaimStatus response missing")

            def optional(tag: str) -> str | None:
                node = response.find(f"core:{tag}", NS)
                return node.text if node is not None and node.text else None

            payable_text = optional("PayableAmount")
            return ClaimStatus(
                status=optional("Status") or "UNKNOWN",
                reference_number=optional("ReferenceNumber"),
                payable_amount=Decimal(payable_text) if payable_text is not None else None,
            )

        return self._renew_after_expiry(operation)
