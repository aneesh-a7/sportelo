import pytest

from sportelo.core.normalize import TeamRegistry, UnknownTeamError


@pytest.fixture
def registry():
    return TeamRegistry({"United States": ["USA", "USA Men"], "South Korea": ["Korea Republic"]})


def test_canonical_name_resolves_to_itself(registry):
    assert registry.canonicalize("United States") == "United States"


def test_alias_resolves_to_canonical(registry):
    assert registry.canonicalize("USA") == "United States"
    assert registry.canonicalize("USA Men") == "United States"
    assert registry.canonicalize("Korea Republic") == "South Korea"


def test_unmapped_name_raises_loudly(registry):
    with pytest.raises(UnknownTeamError):
        registry.canonicalize("Team That Does Not Exist")


def test_unmapped_reports_all_missing_names(registry):
    names = {"United States", "USA", "Wakanda", "Genovia"}
    assert registry.unmapped(names) == {"Wakanda", "Genovia"}


def test_validate_all_raises_on_first_unmapped(registry):
    with pytest.raises(UnknownTeamError):
        registry.validate_all(["United States", "Nowhere"])


def test_validate_all_passes_when_every_name_known(registry):
    registry.validate_all(["United States", "USA", "South Korea"])  # should not raise


def test_empty_registry_maps_nothing():
    registry = TeamRegistry.empty()
    assert registry.unmapped(["Anything"]) == {"Anything"}
