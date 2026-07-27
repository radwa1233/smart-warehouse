"""Vercel entry point for the Smart Warehouse Flask application.

Vercel's Python runtime imports the exported ``app`` object.  The main
application stays unchanged, so local Windows, Docker, Cloud Run, and Vercel
all run the same WMS routes and Firebase-backed business logic.
"""

from main_server import app

