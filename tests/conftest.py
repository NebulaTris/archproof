import json
import os
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aputil  # noqa: E402
from aputil import EXAMPLES, commit, copy_example, fill, init_repo, scaffold, write_json  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def archproof_home(tmp_path_factory):
    """Maps and brands go to a throwaway folder, never to ~/.archproof."""
    home = tmp_path_factory.mktemp("ap-home")
    old = os.environ.get("ARCHPROOF_HOME")
    os.environ["ARCHPROOF_HOME"] = str(home)
    yield home
    if old is None:
        os.environ.pop("ARCHPROOF_HOME", None)
    else:
        os.environ["ARCHPROOF_HOME"] = old


@pytest.fixture(scope="session")
def example_repo(tmp_path_factory):
    """example_repo(name) -> a committed copy of examples/<name>. Shared: tests must not change it."""
    cache = {}

    def get(name):
        if name not in cache:
            cache[name] = copy_example(name, tmp_path_factory.mktemp("repo") / name)
        return cache[name]
    return get


@pytest.fixture(scope="session")
def scaffolded(example_repo, tmp_path_factory):
    """scaffolded(name) -> (repo, model_path, model) for the scaffold of a committed example copy."""
    cache = {}

    def get(name):
        if name not in cache:
            repo = example_repo(name)
            out = tmp_path_factory.mktemp("model") / f"{name}.json"
            cache[name] = (repo, out, scaffold(repo, out))
        return cache[name]
    return get


@pytest.fixture(scope="session")
def filled(scaffolded, tmp_path_factory):
    """filled(name) -> (repo, model_path, model) with every TODO replaced, ready to validate and build."""
    cache = {}

    def get(name):
        if name not in cache:
            repo, _, model = scaffolded(name)
            m = fill(model)
            out = write_json(tmp_path_factory.mktemp("filled") / f"{name}.filled.json", m)
            cache[name] = (repo, out, m)
        return cache[name]
    return get


JAVASHOP_STEPS = [
    ("Start the shop: build and customers", "2026-01-02T10:00:00+0000",
     ["pom.xml", "README.md", "LICENSE", "src/main/java/com/acme/shop/customer"]),
    ("Add orders", "2026-01-05T10:00:00+0000", ["src/main/java/com/acme/shop/order"]),
    ("Publish events, take payments, cancel stale orders", "2026-01-09T10:00:00+0000",
     ["src/main/java/com/acme/shop/events", "src/main/java/com/acme/shop/payment",
      "src/main/java/com/acme/shop/jobs", "src/main/java/com/acme/shop/ShopApplication.java"]),
    ("Notify customers (Kotlin)", "2026-01-14T10:00:00+0000", ["src/main/kotlin"]),
    ("Flyway migrations", "2026-01-20T10:00:00+0000", ["src/main/resources"]),
]


@pytest.fixture(scope="session")
def javashop_history(tmp_path_factory):
    """javashop committed in five dated steps, so the scaffold writes a timeline. -> (repo, [(sha, date, msg)])."""
    repo = init_repo(tmp_path_factory.mktemp("hist") / "javashop")
    src = EXAMPLES / "javashop"
    commits = []
    for msg, date, paths in JAVASHOP_STEPS:
        for p in paths:  # only the listed paths, so files added to the example later don't shift the history
            if (src / p).is_dir():
                shutil.copytree(src / p, repo / p, dirs_exist_ok=True)
            else:
                (repo / p).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src / p, repo / p)
        commits.append((commit(repo, msg, date, paths), date[:10], msg))
    assert aputil.git(repo, "status", "--porcelain") == ""
    return repo, commits


@pytest.fixture(scope="session")
def javashop_history_model(javashop_history, tmp_path_factory):
    repo, commits = javashop_history
    out = tmp_path_factory.mktemp("model") / "javashop-hist.json"
    return repo, out, scaffold(repo, out), commits


def pytest_collection_modifyitems(config, items):
    """Browser tests skip unless Chrome or Chromium is found."""
    try:
        browser = aputil.find_browser()
    except Exception:  # noqa: BLE001
        browser = None
    if browser:
        return
    if os.environ.get("ARCHPROOF_REQUIRE_BROWSER") and any("browser" in i.keywords for i in items):
        raise pytest.UsageError("ARCHPROOF_REQUIRE_BROWSER is set but no Chrome/Chromium was found")
    skip = pytest.mark.skip(reason="no Chrome/Chromium found (set ARCHPROOF_BROWSER to its path)")
    for item in items:
        if "browser" in item.keywords:
            item.add_marker(skip)


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))
