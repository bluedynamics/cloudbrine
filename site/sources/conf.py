import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "_ext"))

project = "Cloudbrine"
copyright = "2026, Klein & Partner KG"
author = "Klein & Partner KG"

extensions = ["myst_parser", "sphinx_design", "sphinx_copybutton", "cloudbrine"]
myst_enable_extensions = ["deflist", "colon_fence", "fieldlist"]

templates_path = ["_templates"]
html_static_path = ["_static"]
exclude_patterns = ["_data"]

html_theme = "shibuya"
html_baseurl = "https://cloudbrine.org/"
html_title = "Cloudbrine"
html_logo = "_static/logo.png"
html_favicon = "_static/favicon.ico"
html_copy_source = False
html_show_sourcelink = False

html_theme_options = {
    "logo_target": "/",
    "accent_color": "cyan",
    "color_mode": "dark",
    "dark_code": True,
    "show_ai_links": False,
    "og_image_url": "https://cloudbrine.org/_static/og-image.jpg",
    "nav_links": [
        {"title": "Database", "url": "database"},
        {"title": "Catalog", "url": "catalog"},
        {"title": "Imagescaling", "url": "imagescaling"},
        {"title": "Deployment", "url": "deployment"},
        {"title": "Get started", "url": "get-started"},
        {"title": "Status", "url": "status"},
        {"title": "GitHub", "url": "https://github.com/bluedynamics/cloudbrine"},
    ],
}

linkcheck_ignore = [r"http://localhost.*"]
# GitHub creates anchors such as #readme in the browser; the served HTML has no
# such ids, so a static check cannot see them. The page itself is still requested.
linkcheck_anchors_ignore_for_url = [r"https://github\.com/"]
