import subprocess
import unittest
from unittest.mock import patch

from app.core.media.ffmpeg_builders import create_builder
from app.core.media.ffmpeg_builders.base import _supports_input_thread_queue


class FFmpegCommandBuilderTests(unittest.TestCase):
    def build_command(self, version):
        _supports_input_thread_queue.cache_clear()
        self.addCleanup(_supports_input_thread_queue.cache_clear)
        result = subprocess.CompletedProcess(
            ["ffmpeg", "-version"], 0, stdout=f"ffmpeg version {version}\n", stderr=""
        )
        with patch("subprocess.run", return_value=result):
            return create_builder(
                "flv", "https://example.test/stream.flv", full_path="output.flv"
            ).build_command()

    def test_ffmpeg_9_omits_input_thread_queue_size(self):
        command = self.build_command("n9.1")
        assert "-thread_queue_size" not in command
        assert command[command.index("-i") + 1] == "https://example.test/stream.flv"
        assert command[-1] == "output.flv"

    def test_ffmpeg_8_keeps_thread_queue_size_before_input(self):
        command = self.build_command("8.0.1-essentials_build-www.gyan.dev")
        queue_index = command.index("-thread_queue_size")
        assert command[queue_index + 1] == "1024"
        assert queue_index + 1 < command.index("-i")
