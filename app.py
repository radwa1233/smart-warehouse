"""Vercel entrypoint for the Smart Warehouse Flask application.

Keeping the entrypoint at the project root lets Vercel pass the original URL
to Flask.  No `vercel.json` rewrite is needed, so `/`, `/api/...`, and the
dashboard assets retain their actual paths.
"""

from main_server import app

