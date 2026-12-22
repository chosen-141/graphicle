"""The service lists sources by connector then id. Memory.get_all promises document-id order."""
import unittest
from unittest.mock import patch

from graphicle_sdk import Client, GraphicleError, Memory, Project
from graphicle_sdk.memory import SCHEMA


class SessionOrderTests(unittest.TestCase):
    def setUp(self):
        client = Client("http://localhost:8854", "ws", "test")
        self.memory = Memory(client)
        self.project = Project(client, "project")

    def test_limit_applies_to_distinct_sessions_in_document_order_across_connectors(self):
        a, b, c = ["project." + letter * 32 for letter in "abc"]
        rows = [{"id": f"connector:{connector}:{doc}"} for connector, doc in
                [("first", b), ("first", c), ("second", a), ("second", b)]]
        seen = []

        def read(source):
            seen.append(source)
            return {"content": source, "metadata": {"schema": SCHEMA, "user_id": "alice"}}

        with patch.object(self.memory.client, "find_project", return_value=self.project), patch.object(
            Project, "sources", return_value=rows
        ), patch.object(Project, "read_document", side_effect=read):
            result = self.memory.get_all(user_id="alice", top_k=2)
            self.assertEqual([r["id"] for r in result["results"]], [a, b])
            self.assertEqual(seen, [f"connector:second:{a}", f"connector:first:{b}"])
            result = self.memory.get_all(user_id="alice", top_k=4)
            self.assertEqual([r["id"] for r in result["results"]], [a, b, c])

    def test_missing_or_filtered_copy_does_not_hide_a_match(self):
        key = "project." + "a" * 32
        rows = [{"id": f"connector:{i}:{key}"} for i in range(3)]
        replies = [GraphicleError(409, "changed"),
                   {"content": "other", "metadata": {"schema": SCHEMA, "user_id": "alice"}},
                   {"content": "match", "metadata": {"schema": SCHEMA, "user_id": "alice", "run_id": "r"}}]
        with patch.object(self.memory.client, "find_project", return_value=self.project), patch.object(
            Project, "sources", return_value=rows
        ), patch.object(Project, "read_document", side_effect=replies):
            result = self.memory.get_all(user_id="alice", run_id="r", top_k=1)
        self.assertEqual([r["memory"] for r in result["results"]], ["match"])
