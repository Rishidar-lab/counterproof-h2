"""Reviewer-facing read-only presentation of frozen Counterproof evidence.

This package renders a *static* site. It has no endpoints, no write path, no
signer and no network access, so it cannot spend, cannot be made to spend, and
cannot alter the evidence it displays. Every value it shows is read out of a
sealed bundle at build time and carries the artifact path it came from.
"""

from counterproof.reviewer.model import build_model
from counterproof.reviewer.render import render_site

__all__ = ["build_model", "render_site"]
