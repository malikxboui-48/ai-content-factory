"""Abstract base classes for all provider adapters."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path


class LLMProvider(ABC):
    @abstractmethod
    def complete(self, system_prompt: str, user_message: str) -> str:
        """Call the LLM and return raw text response."""
        ...


class ImageProvider(ABC):
    @abstractmethod
    def generate(self, prompt: str, negative_prompt: str, shot_id: str, output_dir: Path) -> str:
        """Generate an image and return the local file path."""
        ...


class VideoProvider(ABC):
    @abstractmethod
    def generate(self, image_path: str, video_prompt: str, shot_id: str, output_dir: Path) -> str:
        """Generate a video clip and return the local file path."""
        ...


class VoiceProvider(ABC):
    @abstractmethod
    def synthesize(self, text: str, voice_assignment: str, line_id: str, output_dir: Path) -> str:
        """Synthesize speech and return the local audio file path."""
        ...


class EditorProvider(ABC):
    @abstractmethod
    def assemble(self, project_path: Path, manifest) -> str:
        """Assemble final video and return path to output MP4."""
        ...
