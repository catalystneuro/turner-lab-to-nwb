from pathlib import Path
from typing import Optional

import numpy as np
from neuroconv import BaseDataInterface
from neuroconv.utils import FilePathType, DeepDict
from pymatreader import read_mat
from pynwb import NWBFile

from turner_lab_to_nwb.asap_tdt.utils import EVENTS_FILE_VARIABLES, get_session_start_time


class ASAPTdtEventsInterface(BaseDataInterface):
    """Events interface for asap_tdt conversion"""

    keywords = ["behavior"]

    def __init__(self, file_path: FilePathType, verbose: bool = False):
        """
        Parameters
        ----------
        file_path : FilePathType
            The path that points to the .mat file containing the events, units data and optionally include the stimulation data.
        """
        file_path = Path(file_path)
        assert file_path.exists(), f"File {file_path} does not exist."
        self.file_path = file_path
        self.verbose = verbose
        self._events_data = read_mat(filename=str(self.file_path), variable_names=EVENTS_FILE_VARIABLES)

    def get_metadata(self) -> DeepDict:
        metadata = super().get_metadata()

        assert (
            "Tanksummary" in self._events_data
        ), "The 'Tanksummary' structure is not in the file. The start time of the session cannot be determined."
        assert (
            "CollectDate" in self._events_data["Tanksummary"]
        ), "The 'CollectDate' field is not in the 'Tanksummary' structure. The start time of the session cannot be determined."
        session_start_time = get_session_start_time(collect_date=self._events_data["Tanksummary"]["CollectDate"])
        metadata["NWBFile"].update(session_start_time=session_start_time)

        metadata["StimulationEvents"] = dict(
            name="StimulationEvents",
            description="The container for stimulation events.",
        )

        return metadata

    def add_trials(self, nwbfile: NWBFile, target_name_mapping: Optional[dict] = None):
        """
        Add trials to the nwbfile

        Parameters
        ----------
        nwbfile : NWBFile
            The nwbfile to add the trials to.
        target_name_mapping : Optional[dict], optional
            A dictionary mapping the target identifiers to more descriptive names, e.g. 1: "Left", 3: "Right".
        """

        event_structure_name = "events"

        if event_structure_name not in self._events_data:
            return

        events = self._events_data[event_structure_name]

        for trial_start_time, trial_stop_time in zip(events["starttime"], events["endtime"]):
            nwbfile.add_trial(
                start_time=trial_start_time,
                stop_time=trial_stop_time,
            )

        # Use more descriptive names for the event types
        event_names_mapping = dict(
            erroron="error_onset_time",
            rewardon="reward_start_time",
            rewardoff="reward_stop_time",
            mvt_onset="movement_start_time",
            mvt_end="movement_stop_time",
            return_onset="return_start_time",
            return_end="return_stop_time",
            cue_onset="cue_onset_time",
        )
        events_description_mapping = dict(
            erroron="The times of the error onset, NaN for the trials without an error. A session without this column had no trial with an error.",
            rewardon="The times of the reward onset.",
            rewardoff="The times of the reward offset.",
            mvt_onset="The times of the hand sensor at the home-position off (= onset of the movement).",
            mvt_end="The times of the hand sensor at the reach target on (= end of the movement).",
            return_onset="The times of the hand sensor at the reach target off (= onset of the return movement)",
            return_end="The times of the hand sensor at the home-position on (= end of the return movement)",
            cue_onset="The times of the target and go-cue instruction (reach target and go-cue were instructed simulatneously in this task).",
        )

        # Some sessions do not have the end of the movement, only the times of the two target sensors.
        # "SimplifyEvents_TDT.m" of the lab defines the end of the movement as the later of the two.
        if "mvt_end" not in events and "TargLon" in events and "TargRon" in events:
            events["mvt_end"] = np.fmax(events["TargLon"], events["TargRon"])

        for event_name, mapped_event_name in event_names_mapping.items():
            # if event is missing or event type contains only NaNs, skip it
            # (only NaNs for the error onset means that no trial of the session had an error)
            if event_name not in events or np.isnan(events[event_name]).all():
                continue
            nwbfile.add_trial_column(
                name=mapped_event_name,
                description=events_description_mapping[event_name],
                data=events[event_name],
            )

        target_data = events["target"].astype(int)
        if target_name_mapping is not None:
            target_data = [target_name_mapping[t] for t in target_data]
        nwbfile.add_trial_column(
            name="target",
            description="Defines whether the target was on the left or right side.",
            data=target_data,
        )

    def add_to_nwbfile(self, nwbfile: NWBFile, metadata: dict, target_name_mapping: Optional[dict] = None):
        self.add_trials(nwbfile=nwbfile, target_name_mapping=target_name_mapping)
