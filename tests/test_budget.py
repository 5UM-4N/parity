from types import SimpleNamespace

import pytest

from parity.agent.budget import Budget, BudgetExceeded


def usage(inp=0, out=0, write=0, read=0):
    return SimpleNamespace(input_tokens=inp, output_tokens=out,
                           cache_creation_input_tokens=write, cache_read_input_tokens=read)


def test_charge():
    b = Budget("claude-opus-5-5", max_usd=1, max_steps=10)
    assert b.charge(usage(inp=1_000_000)) == pytest.approx(4.0)
    assert b.charge(usage(out=100_000, read=1_000_000)) == pytest.approx(2.2)
    assert b.steps == 2


def test_check_usd():
    b = Budget("claude-opus-5-5", max_usd=0.01, max_steps=10)
    b.check()
    b.charge(usage(out=1000))
    with pytest.raises(BudgetExceeded, match="spent"):
        b.check()


def test_check_steps():
    b = Budget("claude-opus-5-5", max_usd=10, max_steps=1)
    b.charge(usage())
    with pytest.raises(BudgetExceeded, match="steps"):
        b.check()
