Recorded runs for Ponte's Replay mode.

Each file is one question or copilot draft as it ran live, with every pipeline event and its timing.
The file name is the first 16 characters of a SHA-1 hash of the mode, the question and the star tier
(src/ponte/api.py, _replay_path), so the API finds a recording without a lookup table.
In Live mode, asking a question again overwrites its recording.
