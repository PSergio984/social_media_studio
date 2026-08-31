"""
MockLinkedInPublisher — second mock, same contract as MockX
"""
from .base import BaseMockPublisher

class MockLinkedInPublisher(BaseMockPublisher):
    platform = "mock_linkedin"
    _PREVIEW: list[dict] = []

def get_preview() -> list[dict]:
    return MockLinkedInPublisher.get_preview()
