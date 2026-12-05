from importlib.metadata import version

import missing_premise


def test_package_is_installed():
    assert missing_premise.__doc__
    assert version("missing-premise")
