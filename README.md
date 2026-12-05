# IFFK Planner — first working prototype
Python 3.11 recommended. Run `pip install -r requirements.txt` then `streamlit run app.py`.

## Hosting
Create a GitHub repository with these files. At https://share.streamlit.io/ create an app from the repo and select `app.py`. The resulting URL works on mobile and desktop. No account access is included here, so deployment is not performed.

## Persistent cross-device data (optional setup)
Create a Supabase project, execute `supabase.sql` in its SQL editor, enable email/password authentication, and add the following to Streamlit app secrets (or local `.streamlit/secrets.toml`, never commit credentials):
```toml
[supabase]
url = "https://YOUR_PROJECT.supabase.co"
key = "YOUR_PUBLIC_ANON_KEY"
```
Use only the public anon key, not the service role key. Sign in with the same account on both devices. Without configuration, guest mode uses session state and JSON export/import. Cloud authentication and persistence require live testing with your project.

## Source and caveats
453 timed film screenings and 18 talks (471 programmes total) extracted from the eight-page 30th IFFK screening schedule (2025). 207 provisional film groups. Janani runtime is 92 minutes, supplied by the user; 8:30 M is confirmed as PM. Midnight starts retain the printed festival date, and end times are calculated from that date. Talks include six Nila sessions and twelve recurring Tagore Premises sessions. TBA and closing award film remain in data/review.csv because their complete timing is unknown. Original source text and extraction notes are retained. Extractor is specific to this PDF layout; install PyMuPDF separately and run `python extract_schedule.py path/to/schedule.pdf` to regenerate.

Latest manual selection wins for any actual interval overlap, including multiple overlaps, using the printed dates for midnight screenings. Removed screenings remain in watchlist unless explicitly unbookmarked. Undo restores the previous schedule only. Travel warning uses a provisional 30-minute threshold, not measured routes. Automatic optimization, alternative-screening suggestions after replacement (available manually in Watchlist), category filtering, and full mobile/browser QA are future work. No live hosting or end-to-end cloud testing performed.

Run core tests: `python -m unittest test_planner.py`.
