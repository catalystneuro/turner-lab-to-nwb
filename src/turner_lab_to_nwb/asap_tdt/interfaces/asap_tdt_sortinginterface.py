from typing import Optional

from neuroconv.datainterfaces.ecephys.basesortingextractorinterface import BaseSortingExtractorInterface
from neuroconv.utils import FilePathType

from turner_lab_to_nwb.asap_tdt.extractors import ASAPTdtSortingExtractor


class ASAPTdtSortingInterface(BaseSortingExtractorInterface):
    Extractor = ASAPTdtSortingExtractor

    def __init__(
        self,
        file_path: FilePathType,
        gpi_only: bool = True,
        channel_metadata: Optional[dict] = None,
        units_metadata: Optional[dict] = None,
        verbose: bool = True,
    ):
        """
        Parameters
        ----------
        file_path: FilePathType
            Path to the MAT file containing the spiking data.
        gpi_only: bool, optional
            Determines whether to load only GPi units, by default True.
        channel_metadata: dict, optional
            The metadata of the channels of the session from the DataList spreadsheet.
            When specified, only the units on these channels are loaded.
        units_metadata: dict, optional
            The rows of the session in the DataList spreadsheet, one for each unit.
            Some files do not have the sorting quality of the units, for these it is taken from these rows.
        verbose: bool, default: True
            Allows verbosity.
        """
        super().__init__(
            file_path=file_path,
            gpi_only=gpi_only,
            channel_metadata=channel_metadata,
            units_metadata=units_metadata,
            verbose=verbose,
        )
