import pytest

from tracequery.fixtures import VARIANTS, create_snapshot


@pytest.fixture(scope="session")
def snapshots(tmp_path_factory):
    root = tmp_path_factory.mktemp("snapshots")
    paths = {}
    for variant in VARIANTS:
        paths[variant] = root / f"{variant}.sqlite"
        create_snapshot(paths[variant], variant)
    return paths
