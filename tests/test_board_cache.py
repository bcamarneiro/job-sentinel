"""Tests for board detection caching."""

import time

from src.infrastructure.cache import BoardDetectionCache


class TestBoardDetectionCache:
    """Test board detection cache functionality."""

    def test_cache_basic_operations(self):
        """Test basic get/set operations."""
        cache = BoardDetectionCache(ttl_seconds=60)

        # Test cache miss
        result = cache.get("https://example.com/jobs")
        assert result is None

        # Test cache set and hit
        cache.set("https://example.com/jobs", "greenhouse", "example")
        result = cache.get("https://example.com/jobs")
        assert result == ("greenhouse", "example")

    def test_cache_expiration(self):
        """Test TTL-based expiration."""
        cache = BoardDetectionCache(ttl_seconds=1)  # 1 second TTL

        # Set a value
        cache.set("https://example.com/jobs", "greenhouse", "example")

        # Should be cached immediately
        result = cache.get("https://example.com/jobs")
        assert result == ("greenhouse", "example")

        # Wait for expiration
        time.sleep(1.1)

        # Should be expired
        result = cache.get("https://example.com/jobs")
        assert result is None

    def test_cache_none_values(self):
        """Test caching of None values (negative results)."""
        cache = BoardDetectionCache(ttl_seconds=60)

        # Cache a negative result
        cache.set("https://example.com/jobs", None, None)

        # Should retrieve the cached None values
        result = cache.get("https://example.com/jobs")
        assert result == (None, None)

    def test_cache_invalidate(self):
        """Test manual cache invalidation."""
        cache = BoardDetectionCache(ttl_seconds=60)

        # Set a value
        cache.set("https://example.com/jobs", "greenhouse", "example")
        assert cache.get("https://example.com/jobs") is not None

        # Invalidate
        cache.invalidate("https://example.com/jobs")
        assert cache.get("https://example.com/jobs") is None

    def test_cache_clear(self):
        """Test clearing entire cache."""
        cache = BoardDetectionCache(ttl_seconds=60)

        # Set multiple values
        cache.set("https://example.com/jobs", "greenhouse", "example")
        cache.set("https://another.com/careers", "lever", "another")

        assert cache.size() == 2

        # Clear cache
        cache.clear()
        assert cache.size() == 0
        assert cache.get("https://example.com/jobs") is None
        assert cache.get("https://another.com/careers") is None

    def test_cache_cleanup_expired(self):
        """Test cleanup of expired entries."""
        cache = BoardDetectionCache(ttl_seconds=1)

        # Add entries
        cache.set("https://example1.com/jobs", "greenhouse", "ex1")
        cache.set("https://example2.com/jobs", "lever", "ex2")

        assert cache.size() == 2

        # Wait for expiration
        time.sleep(1.1)

        # Add new entry (should not be expired)
        cache.set("https://example3.com/jobs", "workable", "ex3")

        # Cleanup expired entries
        removed_count = cache.cleanup_expired()
        assert removed_count == 2
        assert cache.size() == 1

        # New entry should still be cached
        assert cache.get("https://example3.com/jobs") == ("workable", "ex3")

    def test_cache_stats(self):
        """Test cache statistics."""
        cache = BoardDetectionCache(ttl_seconds=3600)

        # Add entries
        cache.set("https://example1.com/jobs", "greenhouse", "ex1")
        cache.set("https://example2.com/jobs", "lever", "ex2")

        stats = cache.stats()
        assert stats["size"] == 2
        assert stats["ttl_seconds"] == 3600

    def test_cache_thread_safety(self):
        """Test basic thread safety (simple check)."""
        import threading

        cache = BoardDetectionCache(ttl_seconds=60)
        urls = [f"https://example{i}.com/jobs" for i in range(100)]

        def set_values():
            for i, url in enumerate(urls):
                cache.set(url, "greenhouse", f"example{i}")

        def get_values():
            for url in urls:
                cache.get(url)

        # Run concurrent operations
        threads = []
        for _ in range(5):
            threads.append(threading.Thread(target=set_values))
            threads.append(threading.Thread(target=get_values))

        for thread in threads:
            thread.start()

        for thread in threads:
            thread.join()

        # Cache should have all entries
        assert cache.size() == 100
