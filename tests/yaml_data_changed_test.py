from __future__ import annotations

import importlib.util
import os
from typing import TYPE_CHECKING
from typing import Protocol
from typing import cast

if TYPE_CHECKING:
    from collections.abc import Callable


class YamlDataChanged(Protocol):
    data_changed: Callable[[str | None, str | None], bool]


def load() -> YamlDataChanged:
    path = os.path.join(os.path.dirname(__file__), "..", "scripts", "yaml_data_changed.py")
    spec = importlib.util.spec_from_file_location("yaml_data_changed", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return cast("YamlDataChanged", module)


CONFIG = """\
# A comment
repos:
  - repo: https://example.com/hooks
    rev: v1.0.0  # pinned
    hooks:
      - id: lint
"""


def test_comment_and_formatting_changes_dont_count() -> None:
    changed = load().data_changed
    reformatted = CONFIG.replace("# A comment", "# Another comment").replace(
        "rev: v1.0.0  # pinned", "rev: 'v1.0.0'"
    )
    assert not changed(CONFIG, reformatted)


def test_data_changes_count() -> None:
    changed = load().data_changed
    assert changed(CONFIG, CONFIG.replace("v1.0.0", "v1.1.0"))


def test_added_or_removed_file_counts() -> None:
    changed = load().data_changed
    assert changed(None, CONFIG)
    assert changed(CONFIG, None)
    assert not changed(None, None)
