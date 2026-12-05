"""Regression tests for behaviors discovered during the cachetools dry run.

Each test pins a bug class that appeared live: pytest's two collect-output formats,
and single-linkage chaining through ubiquitous shared functions."""

from __future__ import annotations

from gauntlet.runners.workspace import parse_collect_output
from gauntlet.s1_sourcing.engine_a_excision import cluster_tests, rarity_filter

NODE_ID_OUTPUT = """\
tests/test_lru.py::LRUCacheTest::test_lru
tests/test_lru.py::LRUCacheTest::test_evict
tests/test_ttl.py::TTLCacheTest::test_ttl

3 tests collected in 0.12s
"""

SUMMARY_OUTPUT = """\
tests/test_cached.py: 68
tests/test_cachedmethod.py: 83
tests/test_fifo.py: 33

184 tests collected in 0.40s
"""


def test_parse_collect_output_handles_node_id_format():
    assert parse_collect_output(NODE_ID_OUTPUT) == 3


def test_parse_collect_output_handles_per_file_summary_format():
    """Seen live on cachetools: newer pytest prints 'file.py: N' lines, no node ids."""
    assert parse_collect_output(SUMMARY_OUTPUT) == 68 + 83 + 33


def test_parse_collect_output_empty_is_zero():
    assert parse_collect_output("") == 0
    assert parse_collect_output("no tests ran in 0.01s") == 0


def _chained_map() -> dict[str, set[str]]:
    """Six feature groups of 10 tests; every test also touches three ubiquitous base
    functions (df=60, over the 20% cap of 12) while each group core stays under the
    cap (df=10). Mirrors cachetools: mixin/base methods chain groups, class methods
    do not. Unfiltered Jaccard across groups is 3/5 = 0.6 -> one welded blob."""
    shared = {"base.py::Cache.get", "base.py::Cache.set", "base.py::Cache.pop"}
    out: dict[str, set[str]] = {}
    for g in range(6):
        for i in range(10):
            out[f"tests/test_g{g}.py::test_{i:02d}"] = shared | {f"g{g}.py::Feature{g}.run"}
    return out


def test_unfiltered_footprints_chain_into_one_blob():
    clusters = cluster_tests(_chained_map(), 0.6)
    assert len(clusters) == 1 and len(clusters[0]) == 60


def test_rarity_filter_breaks_mixin_chaining():
    """The live fix: functions covered by >20% of all tests leave the similarity
    footprint, so per-feature groups cluster apart (cachetools went from one
    154-test supercluster to per-class clusters)."""
    filtered = rarity_filter(_chained_map(), ubiquity_fraction=0.20)
    clusters = cluster_tests(filtered, 0.6)
    assert len(clusters) == 6
    assert sorted(len(c) for c in clusters) == [10] * 6


def test_rarity_filter_keeps_small_sets_intact():
    """The cap has a floor of 5, so tiny suites are never gutted."""
    tiny = {f"t{i}": {"shared", f"own{i}"} for i in range(4)}
    filtered = rarity_filter(tiny, ubiquity_fraction=0.20)
    assert filtered == tiny
