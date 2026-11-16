"""Publishing infrastructure package for VIRAL MACHINE 2.0 (ViralVerse)."""

from publishers.publisher_manager import PublisherManager, get_publisher_manager
from publishers.youtube_publisher import YouTubeShortsPublisher, get_youtube_publisher
from publishers.instagram_publisher import InstagramReelsPublisher, get_instagram_publisher

__all__ = [
    "PublisherManager",
    "get_publisher_manager",
    "YouTubeShortsPublisher",
    "get_youtube_publisher",
    "InstagramReelsPublisher",
    "get_instagram_publisher"
]
