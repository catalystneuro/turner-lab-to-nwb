from typing import Optional

import numpy as np
import pandas as pd

# The variables of the events MAT file that the conversion uses. The files also have the continuous data,
# which is large and is read from the TDT files instead.
EVENTS_FILE_VARIABLES = ["events", "units", "Tanksummary", "samplerate"]

# The Plexon Offline Sorter names the units of a channel with letters ("sig001a", "sig001b").
# The DataList spreadsheet and some of the MAT files number them instead (1, 2).
SORT_LETTERS = "abcdefgh"

# The spelling of the brain areas in the DataList spreadsheet, which the electrodes table uses.
LOCATION_SPELLING = {"GPI": "GPi", "GPE": "GPe", "VLA": "VLa", "VLP": "VLp", "M1S": "M1-S", "M1G": "M1-G"}

# From "Flow_of_data_processing.txt" of the lab.
QUALITY_NAMES = {"A": "excellent", "B": "good", "C": "not single-unit"}


def load_units_dataframe(mat: dict, channel_metadata: Optional[dict] = None) -> pd.DataFrame:
    """
    Load the units structure from the MAT file into a pandas DataFrame.

    Parameters
    ----------
    mat : dict
        The dictionary containing the MAT file data.
    channel_metadata : dict, optional
        The metadata of the channels of the session from the DataList spreadsheet ("Chan#" and "Area").
        Some files do not have the brain area of the units, for these it is the area of the channel of the unit.
    """
    # Check if the units structure contains only a single unit
    units = mat["units"]
    if not isinstance(units["sort"], list):
        single_unit = dict()
        fields = ["uname", "sort", "chan", "brain_area", "ts", "sort_qual"]
        # single unit structure
        [single_unit.update({field: [units[field]]}) for field in fields if field in units]
        units_df = pd.DataFrame(single_unit)
    else:
        units_df = pd.DataFrame(units)

    if "brain_area" not in units_df and channel_metadata is not None:
        channel_to_area = dict(zip(np.array(channel_metadata["Chan#"]).astype(int), channel_metadata["Area"]))
        units_df["brain_area"] = [channel_to_area.get(int(channel)) for channel in units_df["chan"]]

    return units_df


def get_sort_letter(sort) -> str:
    """Return the sort label of a unit as the letter of the Plexon Offline Sorter (1 or "a" is "a")."""
    if isinstance(sort, str):
        return sort
    if not 1 <= sort <= len(SORT_LETTERS):
        raise ValueError(f"The sort label of a unit is expected to be a letter or a number from 1, got '{sort}'.")
    return SORT_LETTERS[int(sort) - 1]


def get_location(brain_area) -> str:
    """Return the brain area of a unit with the spelling of the DataList spreadsheet, "unknown" when it is empty."""
    if not isinstance(brain_area, str) or not brain_area:
        return "unknown"
    return LOCATION_SPELLING.get(brain_area, brain_area)


def get_quality_name(quality) -> str:
    """Return the descriptive name of the sorting quality code of a unit, e.g. "A" is "excellent"."""
    if not isinstance(quality, str) or not quality.strip():
        return "no quality"
    quality = quality.strip()
    if "->" in quality:
        before, after = [code.strip() for code in quality.split("->")]
        if before in QUALITY_NAMES and after in QUALITY_NAMES:
            if before == after:
                return QUALITY_NAMES[after]
            return f"changed to {QUALITY_NAMES[after]} from {QUALITY_NAMES[before]} based on post-sorting quality"
        return quality
    return QUALITY_NAMES.get(quality, quality)


def get_unique_unit_names(unit_names: list, channels: list) -> list:
    """
    Return the names of the units with the channel added to the names that are used more than once.

    The Plexon Offline Sorter numbers the units from the first channel of each probe,
    so a session with two probes can have two units with the same name (e.g. "sig001a").
    """
    unit_names = pd.Series(unit_names)
    is_duplicate = unit_names.duplicated(keep=False)
    return [
        f"{unit_name}-{channel}" if duplicated else unit_name
        for unit_name, channel, duplicated in zip(unit_names, channels, is_duplicate)
    ]


def get_recording_site_unit_ids(
    session_id: str, channels: list, sort_labels: list, channel_metadata: Optional[dict] = None
) -> list:
    """
    Return for each unit an identifier that is the same in all the sessions that recorded it.

    The analysis code of the lab ("select_units.m") combines the units that were recorded on the same day,
    from the same channel, at the same depth and with the same sort label.
    The identifier is built from these, e.g. "I-160623-ch4-43.55mm-b".
    A unit on a channel without a depth is not combined, its identifier is built from the session.

    Parameters
    ----------
    session_id : str
        The identifier of the session, e.g. "I_160623_2".
    channels : list
        The channel of each unit.
    sort_labels : list
        The sort label (letter) of each unit.
    channel_metadata : dict, optional
        The metadata of the channels of the session from the DataList spreadsheet ("Chan#" and "Z_chamber").
    """
    subject_letter, date, session_number = session_id.split("_")
    depths = dict()
    if channel_metadata is not None:
        depths = dict(zip(np.array(channel_metadata["Chan#"]).astype(int), channel_metadata["Z_chamber"]))

    unit_ids = []
    for channel, sort_label in zip(channels, sort_labels):
        depth = depths.get(channel, np.nan)
        if pd.isna(depth):
            unit_ids.append(f"{subject_letter}-{date}-{session_number}-ch{channel}-{sort_label}")
        else:
            unit_ids.append(f"{subject_letter}-{date}-ch{channel}-{float(depth):g}mm-{sort_label}")
    return unit_ids


def get_quality_from_units_metadata(channels: list, sort_labels: list, units_metadata: dict) -> list:
    """
    Return the sorting quality code of each unit from the DataList spreadsheet.

    Parameters
    ----------
    channels : list
        The channel of each unit.
    sort_labels : list
        The sort label (letter) of each unit.
    units_metadata : dict
        The rows of the session in the DataList spreadsheet, one for each unit
        ("Chan#", "Sort" and "Quality (post-sorting)").
    """
    quality = dict()
    for channel, sort, code in zip(
        units_metadata["Chan#"], units_metadata["Sort"], units_metadata["Quality (post-sorting)"]
    ):
        if sort > 0:  # 0 is a channel without a unit
            quality[(int(channel), get_sort_letter(sort))] = code
    return [quality.get((channel, sort_label), "") for channel, sort_label in zip(channels, sort_labels)]
