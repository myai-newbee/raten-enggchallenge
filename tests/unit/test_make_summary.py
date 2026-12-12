import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import make_summary as ms  # noqa: E402


ISSUE = {
    "title": "Daily golden numbers",
    "body": "### Goal\nEach day 25 numbers are golden.\n\n### Out of scope\nScoring.",
    "createdAt": "2026-12-13T10:00:00Z",
    "comments": [],
}


class ParseAgentTagTests(unittest.TestCase):
    def test_known_agent_tag_is_returned(self):
        self.assertEqual(ms.parse_agent_tag("Done. [agent: qa]"), "qa")

    def test_unknown_agent_name_is_ignored(self):
        self.assertIsNone(ms.parse_agent_tag("[agent: root-shell]"))

    def test_missing_tag_returns_none(self):
        self.assertIsNone(ms.parse_agent_tag("no tag here"))
        self.assertIsNone(ms.parse_agent_tag(None))


class ExtractGoalTests(unittest.TestCase):
    def test_reads_form_heading(self):
        self.assertEqual(ms.extract_goal(ISSUE["body"]), "Each day 25 numbers are golden.")

    def test_reads_hand_written_heading(self):
        self.assertEqual(ms.extract_goal("## Goal\nA thing.\n## Out of scope\nX"), "A thing.")

    def test_empty_body_gives_empty_goal(self):
        self.assertEqual(ms.extract_goal(""), "")


class BuildEventsTests(unittest.TestCase):
    def test_tagged_comment_is_attributed_to_agent(self):
        comments = [{"body": "Requirements written. [agent: engineering-manager]",
                     "createdAt": "2026-12-13T10:01:00Z"}]
        events = ms.build_events(ISSUE, comments, [], None)
        actors = [e["actor"] for e in events]
        self.assertIn("engineering-manager", actors)

    def test_untagged_comment_is_not_attributed(self):
        comments = [{"body": "Looks good to me", "createdAt": "2026-12-13T10:01:00Z"}]
        events = ms.build_events(ISSUE, comments, [], None)
        self.assertEqual([e["actor"] for e in events], ["human"])

    def test_untagged_commit_is_marked_inferred(self):
        commits = [{"messageHeadline": "test: add acceptance tests",
                    "messageBody": "", "authoredDate": "2026-12-13T10:05:00Z"}]
        events = ms.build_events(ISSUE, [], commits, None)
        commit_event = events[-1]
        self.assertEqual(commit_event["actor"], "qa")
        self.assertTrue(commit_event["inferred"])

    def test_tagged_commit_is_not_inferred(self):
        commits = [{"messageHeadline": "feat: add game",
                    "messageBody": "[agent: engineer]", "authoredDate": "2026-12-13T10:06:00Z"}]
        events = ms.build_events(ISSUE, [], commits, None)
        self.assertEqual(events[-1]["actor"], "engineer")
        self.assertFalse(events[-1]["inferred"])

    def test_events_are_sorted_by_time(self):
        comments = [{"body": "[agent: qa] tests done", "createdAt": "2026-12-13T11:00:00Z"}]
        commits = [{"messageHeadline": "feat: x", "messageBody": "",
                    "authoredDate": "2026-12-13T10:30:00+00:00"}]
        events = ms.build_events(ISSUE, comments, commits, None)
        times = [e["time"] for e in events]
        self.assertEqual(times, sorted(times, key=lambda t: ms._parse_time(t)))


class RenderChangePageTests(unittest.TestCase):
    def setUp(self):
        self.meta = {"number": 7, "title": "Daily golden numbers",
                     "description": "Each day 25 numbers are golden.",
                     "pr_number": 9, "merged": True}
        self.events = ms.build_events(ISSUE, [], [], None)

    def test_page_names_the_issue_and_status(self):
        page = ms.render_change_page(self.meta, self.events, [])
        self.assertIn("Issue #7", page)
        self.assertIn("PR #9", page)
        self.assertIn("Merged", page)

    def test_hostile_title_is_escaped(self):
        meta = dict(self.meta, title='<script>alert("x")</script>')
        page = ms.render_change_page(meta, self.events, [])
        self.assertNotIn("<script>alert", page)
        self.assertIn("&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;", page)

    def test_hostile_check_name_is_escaped(self):
        checks = [{"name": "<img src=x onerror=1>", "state": "SUCCESS"}]
        page = ms.render_change_page(self.meta, self.events, checks)
        self.assertNotIn("<img src=x", page)

    def test_inferred_note_appears_only_when_inferred(self):
        plain = ms.render_change_page(self.meta, self.events, [])
        self.assertNotIn("(inferred)", plain)
        commits = [{"messageHeadline": "feat: x", "messageBody": "",
                    "authoredDate": "2026-12-13T10:05:00Z"}]
        events = ms.build_events(ISSUE, [], commits, None)
        page = ms.render_change_page(self.meta, events, [])
        self.assertIn("(inferred)", page)

    def test_tally_counts_steps_per_actor(self):
        events = ms.build_events(ISSUE, [], [
            {"messageHeadline": "test: a", "messageBody": "", "authoredDate": "2026-12-13T10:05:00Z"},
            {"messageHeadline": "test: b", "messageBody": "", "authoredDate": "2026-12-13T10:06:00Z"},
        ], None)
        self.assertEqual(dict(ms.tally_events(events)), {"human": 1, "qa": 2})


class RenderFrameworkPageTests(unittest.TestCase):
    def test_empty_index_says_no_changes(self):
        self.assertIn("No changes delivered yet.", ms.render_framework_page([]))

    def test_index_links_each_change(self):
        page = ms.render_framework_page([{"number": 1, "title": "Number guessing game", "pr_number": 2}])
        self.assertIn('href="summary/1.html"', page)
        self.assertIn("Number guessing game", page)

    def test_index_title_is_escaped(self):
        page = ms.render_framework_page([{"number": 3, "title": "<b>x</b>", "pr_number": None}])
        self.assertNotIn("<b>x</b>", page)


if __name__ == "__main__":
    unittest.main()
