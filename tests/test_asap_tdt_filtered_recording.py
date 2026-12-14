import struct

import numpy as np
from scipy.io import savemat

from turner_lab_to_nwb.asap_tdt.extractors import ASAPTdtFilteredRecordingExtractor


def corrupt_second_variable(file_path):
    """Change the checksum of the second (compressed) variable of a MAT file, as in the file of the session G_140512_4."""
    content = bytearray(file_path.read_bytes())
    header_size, tag_size = 128, 8
    _, first_variable_size = struct.unpack("<II", content[header_size : header_size + tag_size])
    second_variable_start = header_size + tag_size + first_variable_size
    _, second_variable_size = struct.unpack("<II", content[second_variable_start : second_variable_start + tag_size])
    second_variable_end = second_variable_start + tag_size + second_variable_size
    content[second_variable_end - 1] ^= 0xFF
    file_path.write_bytes(content)


def test_filtered_recording_is_read_from_a_file_with_an_unreadable_unused_variable(tmp_path):
    file_path = tmp_path / "G_140512_4.flt.mat"
    random_generator = np.random.default_rng(seed=0)
    hp_cont = random_generator.normal(size=(1000, 4))
    cmp_cont = random_generator.normal(size=(10000, 4))
    # The variables are written in this order
    savemat(file_path, dict(samplerate=24414.0625, cmp_cont=cmp_cont, hp_cont=hp_cont), do_compression=True)
    corrupt_second_variable(file_path)

    recording = ASAPTdtFilteredRecordingExtractor(file_path=file_path, channel_ids=[0, 1, 2, 3])

    assert recording.get_sampling_frequency() == 24414.0625
    np.testing.assert_array_equal(recording.get_traces(), hp_cont)
