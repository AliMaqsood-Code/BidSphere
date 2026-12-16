BASE_DIR = Path(__file__).resolve().parent.parent   # backend/
FRONTEND_DIR = BASE_DIR.parent / "frontend"

# inside TEMPLATES[0]
"DIRS": [FRONTEND_DIR / "templates"],

STATICFILES_DIRS = [FRONTEND_DIR / "static"]
MEDIA_ROOT = BASE_DIR / "media"
PRIVATE_MEDIA_ROOT = BASE_DIR / "private_media"