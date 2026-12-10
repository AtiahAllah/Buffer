# Adthkark Auto Posting

Automated rolling queue for the connected X channel **Adthkark**.

- Curated bank of Quran excerpts and adhkar with source references in the repository.
- Ten Saudi-time daily scheduling slots (UTC+3), using Buffer custom scheduling.
- Queue never exceeds ten scheduled posts.
- GitHub Actions refills the queue every three hours.
- Rotation avoids recently used texts and any text already queued.
- No immediate posts: all content is scheduled for future times.
- Refill and health-check jobs retry transient failures up to three times.
- A read-only health check runs every six hours and verifies Buffer authentication, the connected X channel, and the scheduled queue.

Required GitHub Actions secret: `BUFFER_API_KEY`.

Files:
- `data/verified_posts.json`: content and source references.
- `data/state.json`: rotation pointer and recent content IDs.
- `scripts/refill_buffer.py`: Buffer verification and queue refill.
- `scripts/check_buffer.py`: read-only connection and queue health check.
- `.github/workflows/refill-buffer.yml`: scheduled automation and retry logic.
- `.github/workflows/check-buffer.yml`: periodic health monitoring.

The workflow uses the connected Buffer X channel ID and checks the live queue before creating posts. Buffer Free's ten-post queue limit is respected.

Automatic retries can recover temporary API/network errors. They cannot resolve expired credentials, X security challenges, revoked permissions, or breaking API changes that require a human decision; those cases fail safely and appear in GitHub Actions logs.
