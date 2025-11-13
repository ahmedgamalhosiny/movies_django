# Movies app - lab artifacts

This folder contains the `movies` app used for the Advanced Django labs.

What I cleaned:

- Removed two malformed template files that contained Markdown code fences and broken tags. The app now uses `movie_list_clean.html` as the canonical, working template.
- The `silk_profiles/` directory contained many `.prof` profiler files; these files are noisy in the repository. They are now ignored via `.gitignore` and should be archived outside the repo if you want to keep them.

Notes for instructors/students:

- The repository contains commented low-performance implementations in `movies/views.py` for demonstration. To run the naive code, uncomment the block in the desired view and comment out the optimized implementation below it.
- To switch templates during a demo, update `movies/views.py` to point to the demo template or use the `movie_list_clean.html` file provided.

If you want, I can rename `movie_list_clean.html` → `movie_list.html` so the canonical name is used; tell me and I'll do it.
