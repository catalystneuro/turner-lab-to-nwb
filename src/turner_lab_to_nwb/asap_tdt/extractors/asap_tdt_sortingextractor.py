from pathlib import Path
from typing import Optional

import numpy as np
from pymatreader import read_mat
from spikeinterface import BaseSorting, BaseSortingSegment

from neuroconv.utils import FilePathType

from turner_lab_to_nwb.asap_tdt.utils import (
    EVENTS_FILE_VARIABLES,
    get_location,
    get_quality_from_units_metadata,
    get_quality_name,
    get_recording_site_unit_ids,
    get_sort_letter,
    get_unique_unit_names,
    load_units_dataframe,
)


class ASAPTdtSortingExtractor(BaseSorting):
    extractor_name = "ASAPTdtSorting"
    installed = True
    mode = "file"
    installation_mesg = ""
    name = "tdtsorting"

    def __init__(
        self,
        file_path: FilePathType,
        gpi_only: bool = True,
        channel_metadata: Optional[dict] = None,
        units_metadata: Optional[dict] = None,
    ):
        """
        Parameters
        ----------
        file_path : FilePathType
            The file path to the MAT file containing the clustered spike times.
        gpi_only: bool, optional
            Determines whether to load only GPi units, by default True.
        channel_metadata: dict, optional
            The metadata of the channels of the session from the DataList spreadsheet.
            When specified, only the units on these channels are loaded.
        units_metadata: dict, optional
            The rows of the session in the DataList spreadsheet, one for each unit.
            Some files do not have the sorting quality of the units, for these it is taken from these rows.
        """

        mat = read_mat(file_path, variable_names=EVENTS_FILE_VARIABLES)
        assert "units" in mat, f"The 'units' structure is missing from '{file_path}'."

        units_df = load_units_dataframe(mat=mat, channel_metadata=channel_metadata)
        assert "brain_area" in units_df, f"The 'brain_area' column is missing from '{file_path}'."

        units_df["chan"] = units_df["chan"].astype(int)
        units_df["sort"] = [get_sort_letter(sort) for sort in units_df["sort"]]
        # brain_area can sometimes be an empty list for some units
        units_df["brain_area"] = [get_location(brain_area) for brain_area in units_df["brain_area"]]

        # filter units based on channel metadata
        if channel_metadata:
            channels_to_keep = np.array(channel_metadata["Chan#"]).astype(int)
            units_df = units_df[units_df["chan"].isin(channels_to_keep)]
        # filter units based on brain area
        if gpi_only:
            units_df = units_df[units_df["brain_area"].eq("GPi")]
        if units_df.empty:
            raise ValueError(f"No units found in '{file_path}'.")

        num_units = len(units_df)
        unit_ids = np.arange(num_units)

        # Determine sampling frequency
        if "samplerate" in mat:
            sampling_frequency = float(mat["samplerate"])
        elif "ChanFS" in mat["Tanksummary"]:
            channel_names = mat["Tanksummary"]["ChanName"]
            channel_index = np.where(np.array(channel_names) == "Conx")[0]
            sampling_frequency = float(mat["Tanksummary"]["ChanFS"][channel_index])
        else:
            raise ValueError(f"Cannot determine sampling frequency from '{file_path}'.")
        BaseSorting.__init__(self, sampling_frequency=sampling_frequency, unit_ids=unit_ids)
        spike_times = units_df["ts"].values
        sorting_segment = ASAPTdtSortingSegment(
            sampling_frequency=sampling_frequency,
            spike_times=spike_times,
        )
        self.add_sorting_segment(sorting_segment)

        if "sort_qual" not in units_df and units_metadata is not None:
            units_df["sort_qual"] = get_quality_from_units_metadata(
                channels=units_df["chan"].values.tolist(),
                sort_labels=units_df["sort"].values.tolist(),
                units_metadata=units_metadata,
            )
        if "sort_qual" in units_df and any(units_df["sort_qual"]):
            units_quality = [get_quality_name(quality) for quality in units_df["sort_qual"]]
            self.set_property(key="unit_quality_post_sorting", values=units_quality)

        channels = units_df["chan"].values.tolist()
        sort_labels = units_df["sort"].values.tolist()

        if "uname" in units_df:
            # NeuroConv matches the properties to the units by "unit_name", so the names have to be unique
            unit_names = get_unique_unit_names(unit_names=units_df["uname"].values.tolist(), channels=channels)
            self.set_property(key="unit_name", values=unit_names)

        self.set_property(key="sort_label", values=sort_labels)
        self.set_property(key="location", values=units_df["brain_area"].values.tolist())
        self.set_property(key="channel_ids", values=channels)
        recording_site_unit_ids = get_recording_site_unit_ids(
            session_id=Path(file_path).stem,
            channels=channels,
            sort_labels=sort_labels,
            channel_metadata=channel_metadata,
        )
        self.set_property(key="recording_site_unit_id", values=recording_site_unit_ids)


class ASAPTdtSortingSegment(BaseSortingSegment):
    def __init__(self, sampling_frequency: float, spike_times: np.ndarray):
        BaseSortingSegment.__init__(self)
        self._spike_times = spike_times
        self._sampling_frequency = sampling_frequency

    def get_unit_spike_train(
        self,
        unit_id: int,
        start_frame: Optional[int] = None,
        end_frame: Optional[int] = None,
    ) -> np.ndarray:
        times = self._spike_times[unit_id]
        frames = (times * self._sampling_frequency).astype(int)
        if start_frame is not None:
            frames = frames[frames >= start_frame]
        if end_frame is not None:
            frames = frames[frames < end_frame]
        return frames
