import pandas as pd
from neuroconv.utils import FilePathType


def load_units_metadata(file_path: FilePathType, session_id: str = None, sheet_name: str = None):
    """
    Load the rows of the Excel file, one for each unit of a channel.

    A channel with two units has two rows ("Sort" is 1 and 2), a channel without a unit has one row ("Sort" is 0).
    """
    units_metadata = pd.read_excel(file_path, sheet_name=sheet_name)
    if isinstance(units_metadata, dict):
        units_metadata = pd.concat(units_metadata.values())
    # remove single quotes from the columns
    units_metadata = units_metadata.map(lambda x: x.replace("'", "") if isinstance(x, str) else x)
    # filter for this session
    if session_id:
        units_metadata = units_metadata[units_metadata["Filename"] == session_id]

    units_metadata = units_metadata.dropna(subset=["Chan#", "plx Chan#"])
    # Some channels have a target ("VL" or "GP") and no area ("NaN"), the area of these is the target
    has_no_area = units_metadata["Area"] == "NaN"
    units_metadata.loc[has_no_area, "Area"] = units_metadata.loc[has_no_area, "Target"]
    return units_metadata


def load_session_metadata(file_path: FilePathType, session_id: str = None, sheet_name: str = None):
    """Load the session metadata from the Excel file, one row for each channel."""
    electrodes_metadata = load_units_metadata(file_path=file_path, session_id=session_id, sheet_name=sheet_name)
    electrode_metadata_without_duplicates = electrodes_metadata.drop_duplicates(subset=["Filename", "Chan#"])
    # map "GP" values to "GPi"
    electrode_metadata_without_duplicates.loc[:, "Target"] = electrode_metadata_without_duplicates["Target"].replace(
        "GP", "GPi"
    )
    # cast "Chan#" to int
    electrode_metadata_without_duplicates.loc[:, "Chan#"] = (
        electrode_metadata_without_duplicates["Chan#"].astype(int).astype(str)
    )
    return electrode_metadata_without_duplicates
