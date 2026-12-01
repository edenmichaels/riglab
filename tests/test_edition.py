"""Eden (Dec 2026): "Any versions that I release from now on are going to be a developer use version ... I have full
access to everything until I say otherwise. Do not push a free tier or a pro tier release yet."
This test stops a Free / Pro (public) build slipping out. Only change it when Eden says to release the public version."""
from riglab.core import config, license as lic


def test_releases_are_developer_builds_until_eden_says_otherwise():
    assert config.EDITION == "developer", "Eden hasn't approved a public Free / Pro release yet"
    assert lic.edition() == "developer"
