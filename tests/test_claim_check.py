"""Offline tests for ClaimCheck v2 logic.

Mocks the genlayer module so reconciliation, extraction sanitising and
the case state machine can be tested without GenVM. Run:
    python3 -m pytest tests/ -q   (or plain python3 tests/test_claim_check.py)
"""
import importlib.util
import json
import sys
import types


def _install_genlayer_mock():
    gl = types.ModuleType("genlayer")

    class _VM:
        class UserError(Exception):
            pass

        class Return:
            def __init__(self, calldata):
                self.calldata = calldata

        @staticmethod
        def run_nondet_unsafe(leader_fn, validator_fn):
            result = leader_fn()
            assert validator_fn(_VM.Return(result)) is True
            return result

    class _Public:
        @staticmethod
        def write(fn):
            return fn

        @staticmethod
        def view(fn):
            return fn

    class _Contract:
        pass

    class _Nondet:
        class web:
            @staticmethod
            def get(url):
                return types.SimpleNamespace(
                    body=b"<html>Evidence page about the claim.</html>"
                )

        # Tests override exec_prompt per scenario via STANCES_QUEUE.
        queue = []

        @staticmethod
        def exec_prompt(prompt, response_format="json"):
            stances = _Nondet.queue.pop(0)
            return {
                "sources": [
                    {
                        "stance": s,
                        "headline": "Headline " + s,
                        "key_facts": ["fact one", "fact two", "fact three", "extra"],
                        "dates": ["2026-12-13"],
                        "numbers": ["42"],
                    }
                    for s in stances
                ]
            }

    gl.gl = types.SimpleNamespace(
        Contract=_Contract,
        public=_Public,
        vm=_VM,
        nondet=_Nondet,
        message=types.SimpleNamespace(sender_address="0xABC0000000000000000000000000000000000001"),
        message_raw={"datetime": "2026-12-13T16:00:00Z"},
    )
    gl.Address = str
    gl.u256 = int
    gl.TreeMap = dict
    gl.DynArray = list
    gl.allow_storage = lambda cls: cls
    sys.modules["genlayer"] = gl
    return gl


_install_genlayer_mock()
_spec = importlib.util.spec_from_file_location(
    "claim_check",
    __file__.rsplit("/tests/", 1)[0] + "/contracts/claim_check.py",
)
cc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cc)


def _fresh():
    contract = cc.ClaimCheck.__new__(cc.ClaimCheck)
    contract.cases = {}
    contract.case_ids = []
    contract.total_checks = 0
    contract.next_case_id = 1
    contract.last_claim = contract.last_source = ""
    contract.last_verdict = "UNCLEAR"
    contract.owner = "0xabc0000000000000000000000000000000000001"
    return contract


def test_reconcile():
    assert cc.reconcile(["SUPPORTS", "SUPPORTS"])[0] == "SUPPORTED"
    assert cc.reconcile(["SUPPORTS", "SUPPORTS"])[1] == 100
    assert cc.reconcile(["REFUTES", "NEUTRAL"])[0] == "REFUTED"
    assert cc.reconcile(["SUPPORTS", "REFUTES"])[0] == "UNCLEAR"
    assert cc.reconcile(["SUPPORTS", "REFUTES"])[5] is True  # conflict
    assert cc.reconcile(["NEUTRAL", "NEUTRAL"]) == ("UNCLEAR", 0, 0, 0, 2, False)
    verdict, conf, *_ = cc.reconcile(["SUPPORTS", "SUPPORTS", "REFUTES"])
    assert verdict == "SUPPORTED" and conf == 66


def test_sanitise_rejects_bad_stance():
    try:
        cc.sanitise_extraction({"sources": [{"stance": "MAYBE"}]}, ["https://a.example"])
        raise AssertionError("should have raised")
    except Exception as exc:
        assert "stance" in str(exc)


def test_case_lifecycle_supported():
    contract = _fresh()
    case_id = contract.create_case("GenLayer contracts are written in Python")
    assert case_id == "case-1"
    contract.add_evidence(case_id, "https://docs.genlayer.com/a")
    contract.add_evidence(case_id, "https://example.com/b")
    cc.gl.nondet.queue = [["SUPPORTS", "SUPPORTS"], ["SUPPORTS", "SUPPORTS"]]
    assert contract.verify_case(case_id) == "SUPPORTED"
    case = json.loads(contract.get_case(case_id))
    assert case["status"] == "VERIFIED"
    assert case["confidence"] == 100
    assert case["supports"] == 2 and case["conflict"] is False
    assert len(case["extraction"]) == 2
    assert case["extraction"][0]["key_facts"] == ["fact one", "fact two", "fact three"]
    assert [h["event"] for h in case["history"]] == [
        "CREATED", "EVIDENCE_ADDED", "EVIDENCE_ADDED", "VERIFIED",
    ]
    assert contract.finalize_case(case_id) == "FINALIZED"
    try:
        contract.add_evidence(case_id, "https://example.com/c")
        raise AssertionError("finalized case must lock evidence")
    except Exception as exc:
        assert "locked" in str(exc)


def test_case_refuted_and_legacy_wrapper():
    contract = _fresh()
    cc.gl.nondet.queue = [["REFUTES"], ["REFUTES"]]
    assert contract.check_claim("The moon is made of cheese", "https://example.com/moon") == "REFUTED"
    assert contract.get_total() == 1
    assert contract.get_last() == "REFUTED"
    assert json.loads(contract.list_cases()) == ["case-1"]
    verdict = json.loads(contract.get_verdict("case-1"))
    assert verdict["verdict"] == "REFUTED" and verdict["confidence"] == 100


def test_validation():
    contract = _fresh()
    for bad in (lambda: contract.create_case("hi"),
                lambda: contract.add_evidence("case-9", "https://x.example")):
        try:
            bad()
            raise AssertionError("should have raised")
        except Exception:
            pass
    case_id = contract.create_case("A perfectly valid claim here")
    try:
        contract.verify_case(case_id)
        raise AssertionError("verify without evidence must fail")
    except Exception as exc:
        assert "evidence" in str(exc)


if __name__ == "__main__":
    test_reconcile()
    test_sanitise_rejects_bad_stance()
    test_case_lifecycle_supported()
    test_case_refuted_and_legacy_wrapper()
    test_validation()
    print("all ClaimCheck v2 offline tests passed")
