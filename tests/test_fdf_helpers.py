"""Exercise FDF readers and iteration log path helpers."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture(scope="module")
def helpers():
    # Load only helpers.py to avoid the runner's Unix-only sh dependency.
    path = Path(__file__).resolve().parents[1] / "SIESTAstepper" / "helpers.py"
    spec = spec_from_file_location("helpers", path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def fdf(tmp_path):
    path = tmp_path / "sample.fdf"
    path.write_text(
        "%block LatticeVectors\n"
        " 3.0 -4.0 0.0\n"
        " 0.0  0.0 7.0\n"
        " 4.0  3.0 12.0\n"
        "%endblock LatticeVectors\n"
        "%block ChemicalSpeciesLabel\n"
        "1  14  Si\n"
        "2\t8\tO  \n"
        "%endblock ChemicalSpeciesLabel\n"
        "%block AtomicCoordinatesAndAtomicSpecies\n"
        " 0.00  1.25 -2.50  2\n"
        "-3.75\t4.00\t5.25  1\n"
        " 6.50 -7.75  8.00  2\n"
        "%endblock AtomicCoordinatesAndAtomicSpecies\n",
        encoding="utf-8",
    )
    return str(path)


def test_lattice_vector_lengths_are_measured_by_row(helpers, fdf):
    assert helpers.lattice_vectors_mag(fdf) == pytest.approx((5, 7, 13))


def test_coords_keep_atom_order_on_each_axis(helpers, fdf):
    xs, ys, zs = helpers.coords(fdf)
    assert xs == [0.0, -3.75, 6.5]
    assert ys == [1.25, 4.0, -7.75]
    assert zs == [-2.5, 5.25, 8.0]


def test_species_keep_ids_numbers_and_labels_aligned(helpers, fdf):
    ids, numbers, labels = helpers.species(fdf)
    assert ids == ["1", "2"]
    assert numbers == ["14", "8"]
    assert labels == ["Si", "O"]


def test_element_diameter_in_nanometres(helpers):
    assert helpers.element_diameter("Si") == pytest.approx(0.222)


def test_element_diameter_rejects_unknown_labels(helpers):
    with pytest.raises(ValueError):
        helpers.element_diameter("Unknown")


@pytest.fixture
def posix_helpers(helpers, monkeypatch):
    # Parse synthetic POSIX paths on any platform without changing os.sep globally.
    monkeypatch.setattr(helpers, "os", SimpleNamespace(sep="/"))
    return helpers


def test_get_it_preserves_order_and_repeated_iterations(posix_helpers):
    files = ["/run/i12/log", "/run/i2/log", "/run/i12/continue_3/log", "/run/i7/log"]

    assert posix_helpers.get_it(files) == [12, 2, 12, 7]


def test_get_it_rejects_a_path_without_an_iteration(posix_helpers):
    with pytest.raises(AttributeError, match="path/to/i1"):
        posix_helpers.get_it(["/run/i2/log", "/run/continue_3/log"])


def test_remove_nones_keeps_highest_continuation_per_iteration(posix_helpers):
    files = [
        "/run/i12/continue_10/log",
        "/run/i2/log",
        "/run/i12/continue_9/log",
        "/run/i2/continue/log",
        "/run/i12/log",
    ]

    posix_helpers.remove_nones(files, path="i*", cwd="/run", cont="continue", log="log")

    assert files == ["/run/i12/continue_10/log", "/run/i2/continue/log"]


def test_remove_nones_only_filters_logs_matching_the_run_settings(posix_helpers):
    files = [
        "/run/i3/output",
        "/other/i3/restart_2/output",
        "/run/i3/restart/output",
        "/run/i3/continue_2/output",
        "/run/i3/restart_3/log",
    ]

    posix_helpers.remove_nones(files, path="i*", cwd="/run", cont="restart", log="output")

    assert files == [
        "/other/i3/restart_2/output",
        "/run/i3/restart/output",
        "/run/i3/continue_2/output",
        "/run/i3/restart_3/log",
    ]
