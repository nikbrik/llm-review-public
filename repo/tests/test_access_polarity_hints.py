"""Tests for access DEF/USE polarity hints."""

import sys
import unittest
from pathlib import Path

_BUNDLE_ROOT = Path(__file__).resolve().parents[2] / "llm_auto_review"
if str(_BUNDLE_ROOT) not in sys.path:
    sys.path.insert(0, str(_BUNDLE_ROOT))

from llm_git_utils.context.access_polarity import (  # noqa: E402
    find_access_polarity_mismatches,
    render_access_polarity_hints_md,
)
from llm_git_utils.git.diff_format import DiffHunk, DiffLine, FileChange  # noqa: E402


def _file_with_added(path: str, added_lines: list[str]) -> FileChange:
    lines = [DiffLine(type="added", content=ln, new_lineno=i + 10) for i, ln in enumerate(added_lines)]
    hunk = DiffHunk(new_start=10, new_count=len(lines), lines=lines)
    return FileChange(path=path, hunks=[hunk], lines_added=len(lines))


class TestAccessPolarityHints(unittest.TestCase):
    def test_detects_def_true_use_negated(self):
        fc = _file_with_added(
            "GrowthDeepLinkInterceptor.kt",
            [
                "val accessCondition = isSubscriptionAllowsAccessUseCase.execute()",
                "val isAvailableForPremium = accessCondition && COMPETITIVE_POSITION_PREMIUM.isEnabled()",
                "if (!isAvailableForPremium) { showPaywall() }",
            ],
        )
        mismatches = find_access_polarity_mismatches([fc])
        self.assertGreaterEqual(len(mismatches), 1)
        self.assertTrue(any(m.var == "isAvailableForPremium" for m in mismatches))

    def test_render_empty_when_no_mismatch(self):
        fc = _file_with_added(
            "Ok.kt",
            [
                "val hasAccess = loadEntitlement()",
                "if (hasAccess) { openContent() }",
            ],
        )
        self.assertEqual(render_access_polarity_hints_md([fc]), "")

    def test_render_md_contains_def_use(self):
        fc = _file_with_added(
            "X.kt",
            [
                "val accessCondition = true",
                "if (!accessCondition) return",
            ],
        )
        md = render_access_polarity_hints_md([fc])
        self.assertIn("DEF vs USE", md)
        self.assertIn("accessCondition", md)


if __name__ == "__main__":
    unittest.main()
