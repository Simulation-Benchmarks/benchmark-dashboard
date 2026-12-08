import unittest
from io import BytesIO
from urllib.error import URLError
from unittest.mock import patch

from app import services


class LoadRunsTests(unittest.TestCase):
    def tearDown(self):
        services._cache = None

    def test_runs_without_resolved_named_graph_are_excluded(self):
        published = [
            {"run_id": "https://example.org/valid", "benchmark_url": "https://example.org/benchmark"},
            {"run_id": "https://example.org/empty", "benchmark_url": "https://example.org/benchmark"},
        ]
        graphs = [
            {"run_id": "https://example.org/valid", "graph": "https://example.org/graph", "source": "linked"}
        ]

        with patch.object(services, "_sparql", side_effect=[published, graphs, []]) as sparql, patch.object(
            services, "_graph_has_content", return_value=True
        ):
            runs = services.load_runs(force=True)

        self.assertEqual([run["run_id"] for run in runs], ["https://example.org/valid"])
        self.assertEqual(runs[0]["graph"], "https://example.org/graph")
        self.assertEqual(sparql.call_count, 3)
        self.assertNotIn("https://example.org/empty", sparql.call_args_list[2].args[0])

    def test_graph_returning_none_is_excluded(self):
        published = [{"run_id": "https://example.org/run", "benchmark_url": "https://example.org/benchmark"}]
        graphs = [{"run_id": "https://example.org/run", "graph": "https://example.org/graph"}]

        with patch.object(services, "_sparql", side_effect=[published, graphs]), patch.object(
            services, "urlopen", return_value=BytesIO(b"None\n")
        ):
            self.assertEqual(services.load_runs(force=True), [])

    def test_graph_with_content_is_included(self):
        with patch.object(services, "urlopen", return_value=BytesIO(b"@prefix ex: <https://example.org/> .")):
            self.assertTrue(services._graph_has_content("https://example.org/graph"))

    def test_inaccessible_graph_does_not_fail_the_runs_table(self):
        published = [
            {"run_id": "https://example.org/valid", "benchmark_url": "https://example.org/benchmark"},
            {"run_id": "https://example.org/inaccessible", "benchmark_url": "https://example.org/benchmark"},
        ]
        graphs = [
            {"run_id": "https://example.org/valid", "graph": "https://example.org/valid.ttl"},
            {"run_id": "https://example.org/inaccessible", "graph": "https://example.org/inaccessible.ttl"},
        ]

        def fetch(request, timeout):
            if request.full_url.endswith("inaccessible.ttl"):
                raise URLError("Graph could not be fetched")
            return BytesIO(b"@prefix ex: <https://example.org/> .")

        with patch.object(services, "_sparql", side_effect=[published, graphs, []]), patch.object(
            services, "urlopen", side_effect=fetch
        ), self.assertLogs(services.logger, level="WARNING"):
            runs = services.load_runs(force=True)

        self.assertEqual([run["run_id"] for run in runs], ["https://example.org/valid"])


if __name__ == "__main__":
    unittest.main()
