# IFFK Planner — first working prototype
Python 3.11 recommended. Run `pip install -r requirements.txt` then `streamlit run app.py`.

## Hosting
Create a GitHub repository with these files. At https://share.streamlit.io/ create an app from the repo and select `app.py`. The resulting URL works on mobile and desktop. No account access is included here, so deployment is not performed.

## Persistent cross-device data (GitHub)
The app reads and writes `data/personal_plan.json` in this repository using GitHub's Contents API. It is a single shared public plan; anyone can read the saved selections and commit history. Only someone who knows the app password can write through the deployed app.

Create a fine-grained GitHub personal access token restricted to scheduler-app, with Contents read/write. Add these values to Streamlit Secrets (never commit the token or password):
```toml
[github]
token = "YOUR_FINE_GRAINED_TOKEN"
repository = "connect-midhunr/scheduler-app"
branch = "main"
file_path = "data/personal_plan.json"
app_password = "YOUR_STRONG_UNIQUE_PASSWORD"
```
Open the app and unlock it on either device. Changes autosave with SHA-based concurrency protection. Use Reload saved plan in the sidebar to retrieve another device's changes. If a save is rejected, export unsaved changes before reloading; the remote plan is not blindly overwritten. Commits to the deployment branch may trigger a Streamlit update. Without a token, guest mode is session-only. Live credential and deployment testing are required.

## Source and caveats
453 timed film screenings and 18 talks (471 programmes total) extracted from the eight-page 30th IFFK screening schedule (2025). 207 provisional film groups. Janani runtime is 92 minutes, supplied by the user; 8:30 M is confirmed as PM. Midnight starts retain the printed festival date, and end times are calculated from that date. Talks include six Nila sessions and twelve recurring Tagore Premises sessions. TBA and closing award film remain in data/review.csv because their complete timing is unknown. Original source text and extraction notes are retained. Extractor is specific to this PDF layout; install PyMuPDF separately and run `python extract_schedule.py path/to/schedule.pdf` to regenerate.

Latest manual selection wins for any actual interval overlap, including multiple overlaps, using the printed dates for midnight screenings. Removed screenings remain in watchlist unless explicitly unbookmarked. Undo restores the previous schedule only. Travel warning uses a provisional 30-minute threshold, not measured routes. Automatic optimization, alternative-screening suggestions after replacement (available manually in Watchlist), category filtering, and full mobile/browser QA are future work. No live hosting or end-to-end cloud testing performed.

Run core tests: `python -m unittest test_planner.py`.
