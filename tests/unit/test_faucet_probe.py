"""Faucet probe: the body templates must survive their own JSON braces.

Regression: the templates are literal JSON (``{"address": "{address}"}``) and the
original code called ``str.format(address=...)`` on them. ``str.format`` reads the
JSON braces as format fields, so *every* candidate raised
``KeyError: '"address"'`` and the whole faucet route was dead on the live machine.
These tests pin the brace-safe substitution and the classification table.
"""

from __future__ import annotations

import json

import pytest

from counterproof.coordination import funding as F
from counterproof.coordination import taxonomy as T

ADDRESS = "0xeA426bDBfA2f10f95E56199C0360eBF254285254"


def test_original_format_call_is_brace_unsafe() -> None:
    """Documents *why* render_body_template exists, not just that it works."""
    tmpl = F.FAUCET_CANDIDATES[0].body_template
    assert tmpl is not None
    with pytest.raises(KeyError):
        tmpl.format(address=ADDRESS)


@pytest.mark.parametrize("cand", F.FAUCET_CANDIDATES, ids=lambda c: c.name)
def test_every_candidate_body_renders_to_valid_json_with_address(cand: F.FaucetProbe) -> None:
    assert cand.body_template is not None
    rendered = F.render_body_template(cand.body_template, ADDRESS)
    assert F.ADDRESS_PLACEHOLDER not in rendered
    parsed = json.loads(rendered)
    assert parsed["address"] == ADDRESS


def test_render_is_pure_and_repeatable() -> None:
    cand = F.FAUCET_CANDIDATES[0]
    assert cand.body_template is not None
    first = F.render_body_template(cand.body_template, ADDRESS)
    second = F.render_body_template(cand.body_template, ADDRESS)
    assert first == second


def test_disabled_probe_does_not_touch_the_network() -> None:
    assert F.probe_faucets(ADDRESS, enabled=False) == []


@pytest.mark.parametrize(
    ("status", "body", "expected"),
    [
        (200, '{"success":true,"txHash":"0x1"}', "ACCEPTED"),
        (200, '{"status":"failed","failedReason":"captcha token missing"}', T.CAPTCHA_REQUIRED),
        (403, '{"message":"Invalid Request"}', T.NO_MACHINE_INTERFACE),
        (429, "slow down", T.RATE_LIMIT),
        (503, "suspended", "UNAVAILABLE"),
        (200, "<html>hello</html>", "UNKNOWN_RESPONSE"),
    ],
)
def test_classification_table(status: int, body: str, expected: str) -> None:
    assert F._classify_faucet(status, body) == expected
