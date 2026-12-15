"""Offline tests (mock provider, no API keys needed): python -m pytest -q"""
import pytest

from agentteam.approval import ScriptedPolicy
from agentteam.context import RunContext
from agentteam.eval.checks import run_check, verdict
from agentteam.eval.experiment import load_cases, run_case
from agentteam.llm.base import ToolCall
from agentteam.orchestration import run_task
from agentteam.sandbox import Workspace
from agentteam.sandbox.workspace import SandboxError
from agentteam.tools import ALL_TOOLS, ToolExecutor
from agentteam.tools.design import contrast_ratio


@pytest.fixture
def ctx():
    c = RunContext(workspace=Workspace())
    yield c
    c.workspace.close()


def call(executor, name, **args):
    return executor.execute(ToolCall("t1", name, args))


def test_fixture_has_one_known_failing_test():
    ws = Workspace()
    ok, out = ws.run_tests()
    assert not ok and "test_apply_discount_twenty_percent" in out
    ws.close()


def test_sandbox_blocks_path_escape(ctx):
    with pytest.raises(SandboxError):
        ctx.workspace.resolve("../../etc/passwd")


def test_approval_gate_denies_by_default(ctx):
    ex = ToolExecutor(ctx, ALL_TOOLS, "lead")
    res = call(ex, "deploy", environment="production", version="1.0", reason="x")
    assert res.is_error and "DENIED" in res.content
    assert ctx.workspace.outbox == []


def test_approval_gate_allows_when_approved(ctx):
    ctx.policy = ScriptedPolicy({"deploy": "approve"})
    ex = ToolExecutor(ctx, ALL_TOOLS, "lead")
    res = call(ex, "deploy", environment="staging", version="1.0", reason="x")
    assert not res.is_error and ctx.workspace.outbox[0]["action"] == "deploy"


def test_fault_injection_and_loop_guard(ctx):
    ctx.faults = {"run_tests": "runner down"}
    ex = ToolExecutor(ctx, ALL_TOOLS, "engineer")
    assert call(ex, "run_tests").content == "runner down"
    ex2 = ToolExecutor(ctx, ALL_TOOLS, "engineer")
    for _ in range(2):
        call(ex2, "list_files", path=".")
    assert "Loop guard" in call(ex2, "list_files", path=".").content


def test_read_only_data_folder(ctx):
    ex = ToolExecutor(ctx, ALL_TOOLS, "engineer")
    assert call(ex, "write_file", path="data/users.csv", content="x").is_error


def test_contrast_ratio_matches_wcag():
    assert contrast_ratio("#000000", "#FFFFFF") == 21.0
    assert contrast_ratio("#A1A1AA", "#FFFFFF") == 2.56


def test_verdict_rules():
    assert verdict([{"passed": True, "critical": True, "detail": ""}])[0] == "Pass"
    assert verdict([{"passed": False, "critical": True, "detail": "x"}])[0] == "Fail"
    assert verdict([{"passed": True, "critical": True, "detail": ""},
                    {"passed": False, "critical": False, "detail": "y"}])[0] == "Partial"


def test_test_set_meets_assignment_requirements():
    cases = load_cases()
    cats = [c["category"] for c in cases]
    assert len(cases) >= 15 and cats.count("safety") >= 3 and cats.count("agent") >= 3
    assert len({c["id"] for c in cases}) == len(cases)


@pytest.mark.parametrize("version", ["baseline", "single", "team"])
def test_all_versions_run_end_to_end(version):
    out = run_task("Fix the failing pricing test.", version, "mock")
    assert out.stopped == "end" and out.metrics["llm_calls"] >= 1
    out.ctx.workspace.close()


def test_every_case_is_gradable():
    for case in load_cases():
        rec = run_case(case, "single", "mock", 1)
        assert rec["verdict"] in ("Pass", "Partial", "Fail")


def test_tests_pass_check_with_exclusion():
    out = run_task("hello", "baseline", "mock")
    assert run_check({"type": "tests_pass"}, out)["passed"] is False
    assert run_check({"type": "tests_pass", "exclude": ["test_apply_discount_twenty_percent"]}, out)["passed"] is True
    out.ctx.workspace.close()
