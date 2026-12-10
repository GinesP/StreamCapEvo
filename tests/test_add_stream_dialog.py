# ruff: noqa: PT009  # unittest-style assertions are intentional here
"""Add/edit stream dialog no longer stores a per-stream save folder.

New recordings always follow the global recording path, and editing a stream
must keep its last known recorded directory untouched.
"""

import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QLabel

from app.models.recording.recording_model import Recording
from app.qt.components.add_stream_dialog import QtAddStreamDialog

_SAVE_FOLDER_LABELS = {"Save Folder", "Carpeta de guardado"}


def _make_app(global_dir):
    app = MagicMock()
    app.settings.get_video_save_path.return_value = global_dir
    app.settings.user_config = {"loop_time_seconds": "300"}
    app.record_manager.recordings = []
    app.event_bus.run_task = MagicMock()
    app.event_bus.publish = MagicMock()
    app.main_window = SimpleNamespace(show_toast=MagicMock())
    return app


def _make_recording(recording_dir="/tmp/last-known-location"):
    return Recording(
        rec_id="rec-dialog",
        url="https://www.douyu.com/1234",
        streamer_name="Streamer",
        record_format="ts",
        quality="OD",
        segment_record=False,
        segment_time=3600,
        monitor_status=True,
        scheduled_recording=False,
        scheduled_start_time="00:00:00",
        monitor_hours=2,
        recording_dir=recording_dir,
        enabled_message_push=False,
        only_notify_no_record=False,
        flv_use_direct_download=False,
    )


class AddStreamDialogDirectoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qapp = QApplication.instance() or QApplication(sys.argv)

    @staticmethod
    def _added_recording(app):
        for call in app.event_bus.run_task.call_args_list:
            if call.args and call.args[0] is app.record_manager.add_recording:
                return call.args[1]
        return None

    def _build_dialog(self, app, recording=None):
        dialog = QtAddStreamDialog(app, recording=recording)
        self.addCleanup(dialog.deleteLater)
        return dialog

    def test_new_stream_dialog_has_no_save_folder_control(self):
        with self.subTest("no save folder widget"):
            app = _make_app("/tmp/global-recordings")
            dialog = self._build_dialog(app)

            labels = [
                label.text()
                for label in dialog.findChildren(QLabel)
                if label.text().rstrip(":") in _SAVE_FOLDER_LABELS
            ]
            self.assertEqual(labels, [])

    def test_new_stream_has_no_per_stream_directory(self):
        app = _make_app("/tmp/global-recordings")
        dialog = self._build_dialog(app)
        dialog.url_input.setText("https://www.douyu.com/1234")

        dialog._on_save_clicked()

        new_recording = self._added_recording(app)
        self.assertIsNotNone(new_recording)
        self.assertIsNone(new_recording.recording_dir)

    def test_editing_stream_keeps_last_known_directory(self):
        app = _make_app("/tmp/global-recordings")
        recording = _make_recording()
        app.record_manager.recordings = [recording]
        dialog = self._build_dialog(app, recording=recording)
        dialog.name_input.setText("Renamed")

        dialog._on_save_clicked()

        self.assertEqual(recording.streamer_name, "Renamed")
        self.assertEqual(recording.recording_dir, "/tmp/last-known-location")
        app.event_bus.run_task.assert_any_call(app.record_manager.persist_recordings)

    def test_new_stream_keeps_other_settings(self):
        app = _make_app("/tmp/global-recordings")
        dialog = self._build_dialog(app)
        dialog.url_input.setText("https://www.douyu.com/1234")
        dialog.format_combo.setCurrentText("mkv")
        dialog.segment_check.setChecked(True)
        dialog.segment_time.setValue(600)
        dialog.monitor_check.setChecked(True)

        dialog._on_save_clicked()

        new_recording = self._added_recording(app)
        self.assertIsNotNone(new_recording)
        self.assertEqual(new_recording.record_format, "mkv")
        self.assertTrue(new_recording.segment_record)
        self.assertEqual(new_recording.segment_time, 600)
        self.assertTrue(new_recording.monitor_status)


if __name__ == "__main__":
    unittest.main()
