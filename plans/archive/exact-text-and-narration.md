# Exact text and narration timing

Completed 2026-12-05. Create Video supports **Use my words** alongside **Adapt my idea**. Recorded audio determines the exact-text timeline. Alignment retries reuse the saved recording, and uncertain passages receive phrase-level captions.

The 42.5-second *Dunes of Togetherness* export preserved all ten caption lines. The seventh line used phrase-level timing and the last “desert” began at 40.8 seconds. All 65 tests passed at completion, including omitted-word and cached-recording retry tests. [Regression tests](../../tests/test_exact_script.py) · [Local video detail page](http://127.0.0.1:8765/videos/8107e3d6b99c4d898e8a2e7480ac167f)
