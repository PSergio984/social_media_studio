"""
MockXPublisher — records what it WOULD post, proves adapter seam (Probe 6)
No network call; writes preview to local store (in-memory + DB via caller).
"""
from .base import BaseMockPublisher

class MockXPublisher(BaseMockPublisher):
    platform = "mock_x"
    _PREVIEW: list[dict] = []

def get_preview() -> list[dict]:
    return MockXPublisher.get_preview()
