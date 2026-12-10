# ruff: noqa: PT009  # unittest-style assertions are intentional here
"""New recordings always follow the global save path.

A directory persisted on a recording is only the last known location of its
files for the UI; it must never override the global recording path for a new
recording, even after the global path or the folder grouping options change.
"""

import asyncio
import os
import tempfile
import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from streamget import StreamData

from app.core.recording.stream_manager import LiveStreamRecorder


def _make_app(user_config=None):
    app = MagicMock()
    app.settings = SimpleNamespace(
        user_config=dict(user_config or {}),
        accounts_config={},
        cookies_config={},
    )
    app.language_manager = SimpleNamespace(
        language={"recording_manager": {}, "stream_manager": {}},
        add_observer=MagicMock(),
    )
    app.subprocess_start_up_info = None
    app.record_manager = SimpleNamespace(
        active_recorders={},
        persist_recordings=MagicMock(),
    )
    app.event_bus = SimpleNamespace(run_task=MagicMock(), publish=MagicMock())
    return app


def _make_recording(recording_dir=None):
    return SimpleNamespace(
        rec_id="rec-output-dir",
        url="https://www.douyu.com/1234",
        streamer_name="Streamer",
        recording_dir=recording_dir,
        record_format="ts",
        segment_record=False,
        flv_use_direct_download=False,
        is_recording=False,
        title="",
        display_title="",
        quality="OD",
        cumulative_duration=None,
        last_duration=None,
        start_time=None,
    )


def _make_stream_info(anchor_name="Streamer"):
    return StreamData(
        platform="douyu",
        anchor_name=anchor_name,
        is_live=True,
        title="Title",
        record_url="https://example.com/stream.m3u8",
        m3u8_url="https://example.com/stream.m3u8",
    )


def _recording_info(output_dir):
    return {
        "platform": "Douyu Live",
        "platform_key": "douyu",
        "live_url": "https://www.douyu.com/1234",
        "output_dir": output_dir,
        "segment_record": False,
        "segment_time": None,
        "save_format": "ts",
        "quality": "OD",
    }


class RecordingOutputDirectoryTests(unittest.TestCase):
    def _record_once(self, app, recording, output_dir, anchor_name="Streamer"):
        recorder = LiveStreamRecorder(app, recording, _recording_info(output_dir))
        with patch("app.core.recording.stream_manager.ffmpeg_builders.create_builder") as create_builder:
            create_builder.return_value.build_command.return_value = ["ffmpeg"]
            asyncio.run(recorder.start_recording(_make_stream_info(anchor_name)))
        return recorder

    def test_stale_stored_directory_is_ignored_for_new_recording(self):
        with tempfile.TemporaryDirectory() as global_dir, tempfile.TemporaryDirectory() as stale_root:
            stale_dir = os.path.join(stale_root, "old-run")
            os.makedirs(stale_dir)
            app = _make_app()
            recording = _make_recording(recording_dir=stale_dir)

            self._record_once(app, recording, global_dir)

            self.assertEqual(recording.recording_dir, global_dir)
            self.assertTrue(os.path.isdir(recording.recording_dir))
            self.assertEqual(os.listdir(stale_dir), [])
            app.event_bus.run_task.assert_any_call(app.record_manager.persist_recordings)

    def test_changed_global_path_and_grouping_apply_to_next_recording(self):
        with tempfile.TemporaryDirectory() as first_root, tempfile.TemporaryDirectory() as second_root:
            app = _make_app(user_config={"folder_name_platform": True})
            recording = _make_recording()

            self._record_once(app, recording, first_root)
            self.assertEqual(recording.recording_dir, os.path.join(first_root, "douyu"))

            self._record_once(app, recording, second_root)
            self.assertEqual(recording.recording_dir, os.path.join(second_root, "douyu"))
            self.assertTrue(os.path.isdir(os.path.join(second_root, "douyu")))

    def test_folder_grouping_rules_are_preserved(self):
        with tempfile.TemporaryDirectory() as global_dir:
            app = _make_app(
                user_config={
                    "folder_name_platform": True,
                    "folder_name_author": True,
                    "folder_name_time": True,
                }
            )
            recording = _make_recording()

            self._record_once(app, recording, global_dir)

            expected = os.path.join(global_dir, "douyu", "Streamer", datetime.today().strftime("%Y-%m-%d"))
            self.assertEqual(recording.recording_dir, expected)
            self.assertTrue(os.path.isdir(expected))

    def test_last_known_location_is_persisted_for_ui(self):
        with tempfile.TemporaryDirectory() as global_dir:
            app = _make_app()
            recording = _make_recording()

            self._record_once(app, recording, global_dir)

            app.event_bus.run_task.assert_any_call(app.record_manager.persist_recordings)
            self.assertEqual(recording.recording_dir, global_dir)


if __name__ == "__main__":
    unittest.main()
