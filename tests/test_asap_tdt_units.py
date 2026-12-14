from datetime import datetime

import numpy as np
import pytest
from pynwb.testing.mock.file import mock_NWBFile
from scipy.io import savemat

from turner_lab_to_nwb.asap_tdt.interfaces import ASAPTdtSortingInterface
from turner_lab_to_nwb.asap_tdt.utils import (
    get_location,
    get_quality_from_units_metadata,
    get_quality_name,
    get_recording_site_unit_ids,
    get_session_start_time,
    get_sort_letter,
    get_unique_unit_names,
)


def test_session_start_time_is_the_day_of_the_recording():
    # "Tanksummary.CollectDate" of the session I_160616_4
    session_start_time = get_session_start_time(collect_date=42537.62598379629)
    assert session_start_time.replace(microsecond=0) == datetime(2016, 6, 16, 15, 1, 25)


def test_sort_letter():
    assert get_sort_letter("b") == "b"
    assert get_sort_letter(1.0) == "a"
    assert get_sort_letter(2.0) == "b"
    with pytest.raises(ValueError):
        get_sort_letter(0)


def test_location_spelling():
    assert get_location("GPI") == "GPi"
    assert get_location("VLA") == "VLa"
    assert get_location("M1S") == "M1-S"
    assert get_location("Thalamus") == "Thalamus"
    assert get_location([]) == "unknown"


def test_quality_name():
    assert get_quality_name("A") == "excellent"
    assert get_quality_name("C") == "not single-unit"
    assert get_quality_name("B -> C") == "changed to not single-unit from good based on post-sorting quality"
    assert get_quality_name("B->C") == "changed to not single-unit from good based on post-sorting quality"
    assert get_quality_name("B -> B") == "good"
    assert get_quality_name("B -> F") == "B -> F"
    assert get_quality_name("F") == "F"
    assert get_quality_name([]) == "no quality"


def test_quality_from_units_metadata():
    # A channel with two units has two rows in the DataList spreadsheet, a channel without a unit has "Sort" 0
    units_metadata = {"Chan#": [1.0, 1.0, 2.0], "Sort": [1, 2, 0], "Quality (post-sorting)": ["B", "A", "C"]}
    quality = get_quality_from_units_metadata(
        channels=[1, 1, 2], sort_labels=["b", "a", "a"], units_metadata=units_metadata
    )
    assert quality == ["A", "B", ""]


def test_unique_unit_names():
    unit_names = get_unique_unit_names(unit_names=["sig001a", "sig001b", "sig001a"], channels=[1, 1, 17])
    assert unit_names == ["sig001a-1", "sig001b", "sig001a-17"]


def test_recording_site_unit_ids():
    channel_metadata = {"Chan#": ["4", "17", "18"], "Z_chamber": [43.55, 46.6, np.nan]}
    kwargs = dict(channels=[4, 17, 18], sort_labels=["b", "a", "a"], channel_metadata=channel_metadata)
    first_session = get_recording_site_unit_ids(session_id="I_160623_1", **kwargs)
    second_session = get_recording_site_unit_ids(session_id="I_160623_2", **kwargs)
    assert first_session == ["I-160623-ch4-43.55mm-b", "I-160623-ch17-46.6mm-a", "I-160623-1-ch18-a"]
    # The units with a depth have the same identifier in the two sessions, the unit without a depth does not
    assert second_session[:2] == first_session[:2]
    assert second_session[2] == "I-160623-2-ch18-a"


def test_units_of_two_probes_with_the_same_name_keep_their_own_properties(tmp_path):
    """The Plexon Offline Sorter names the first unit of each probe "sig001a"."""
    file_path = tmp_path / "I_160620_3.mat"
    spike_times = [np.arange(1, 11) / 10.0, np.arange(1, 21) / 10.0, np.arange(1, 31) / 10.0]
    units = np.zeros(3, dtype=[(name, object) for name in ["uname", "sort", "chan", "brain_area", "sort_qual", "ts"]])
    units["uname"] = ["sig001a", "sig001b", "sig001a"]
    units["sort"] = ["a", "b", "a"]
    units["chan"] = [1.0, 1.0, 17.0]
    units["brain_area"] = ["VLa", "VLa", "GPI"]
    units["sort_qual"] = ["A", "B -> C", "A"]
    units["ts"] = spike_times
    savemat(file_path, dict(units=units, samplerate=24414.0625))

    channel_metadata = {"Chan#": ["1", "17"], "Z_chamber": [43.0, 46.6]}
    interface = ASAPTdtSortingInterface(file_path=str(file_path), gpi_only=False, channel_metadata=channel_metadata)
    nwbfile = mock_NWBFile()
    interface.add_to_nwbfile(nwbfile=nwbfile, metadata=interface.get_metadata())

    units_table = nwbfile.units.to_dataframe()
    num_spikes_to_unit = {len(unit.spike_times): unit for unit in units_table.itertuples()}
    assert len(units_table) == 3

    vla_unit = num_spikes_to_unit[10]
    assert (vla_unit.unit_name, vla_unit.channel_ids, vla_unit.location) == ("sig001a-1", 1, "VLa")
    assert vla_unit.recording_site_unit_id == "I-160620-ch1-43mm-a"

    second_vla_unit = num_spikes_to_unit[20]
    assert (second_vla_unit.unit_name, second_vla_unit.channel_ids, second_vla_unit.sort_label) == ("sig001b", 1, "b")
    assert (
        second_vla_unit.unit_quality_post_sorting
        == "changed to not single-unit from good based on post-sorting quality"
    )

    gpi_unit = num_spikes_to_unit[30]
    assert (gpi_unit.unit_name, gpi_unit.channel_ids, gpi_unit.location) == ("sig001a-17", 17, "GPi")
    assert gpi_unit.unit_quality_post_sorting == "excellent"


def test_units_without_brain_area_and_quality_take_them_from_the_data_list(tmp_path):
    file_path = tmp_path / "G_140512_3.mat"
    units = np.zeros(2, dtype=[(name, object) for name in ["uname", "sort", "chan", "ts"]])
    units["uname"] = ["sig001a", "sig003a"]
    units["sort"] = ["a", "a"]
    units["chan"] = [1.0, 3.0]
    units["ts"] = [np.arange(1, 11) / 10.0, np.arange(1, 21) / 10.0]
    savemat(file_path, dict(units=units, samplerate=24414.0625, Cont_Channel_Location=["Thalamus", "GPI"]))

    channel_metadata = {"Chan#": ["1", "3"], "Z_chamber": [36.52, 40.0], "Area": ["VLa", "GPi"]}
    units_metadata = {"Chan#": [1.0, 3.0], "Sort": [1, 1], "Quality (post-sorting)": ["B", "A"]}
    interface = ASAPTdtSortingInterface(
        file_path=str(file_path), gpi_only=False, channel_metadata=channel_metadata, units_metadata=units_metadata
    )
    nwbfile = mock_NWBFile()
    interface.add_to_nwbfile(nwbfile=nwbfile, metadata=interface.get_metadata())

    units_table = nwbfile.units.to_dataframe()
    assert units_table["location"].tolist() == ["VLa", "GPi"]
    assert units_table["unit_quality_post_sorting"].tolist() == ["good", "excellent"]
