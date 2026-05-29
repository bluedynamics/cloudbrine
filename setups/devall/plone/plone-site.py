"""Create or purge the Plone site for the devall setup.

Replaces mxmake 2.2.0's generated plone-site.py to work around a template bug
where multiple `extension_ids` produce duplicate dict keys.

Run via mxmake's plone-site-create / plone-site-purge / plone-site-recreate
targets.
"""

from AccessControl.SecurityManagement import newSecurityManager
from plone.distribution.api.site import create
from Testing.makerequest import makerequest

import os
import transaction


TRUTHY = frozenset(("t", "true", "y", "yes", "on", "1"))


def asbool(value):
    if value is None:
        return False
    if isinstance(value, bool):
        return value
    return value.strip().lower() in TRUTHY


PLONE_SITE_PURGE = asbool(os.getenv("PLONE_SITE_PURGE", "false"))
PLONE_SITE_PURGE_FAIL_IF_NOT_EXISTS = asbool(
    os.getenv("PLONE_SITE_PURGE_FAIL_IF_NOT_EXISTS", "true")
)
PLONE_SITE_CREATE = asbool(os.getenv("PLONE_SITE_CREATE", "true"))
PLONE_SITE_CREATE_FAIL_IF_EXISTS = asbool(
    os.getenv("PLONE_SITE_CREATE_FAIL_IF_EXISTS", "false")
)

DISTRIBUTION = os.getenv("PLONE_DISTRIBUTION", "classic")
SITE_ID = os.getenv("PLONE_SITE_ID", "Plone")
TITLE = os.getenv("PLONE_TITLE", "Cloudbrine devall")

config = {
    "site_id": SITE_ID,
    "title": TITLE,
    "setup_content": False,
    "default_language": "en",
    "portal_timezone": "UTC",
    "extension_ids": [
        "plone.pgcatalog:default",
        "plone.pgthumbor:default",
    ],
}

app = makerequest(globals()["app"])  # noqa: F821
admin = app.acl_users.getUserById("admin")
newSecurityManager(None, admin.__of__(app.acl_users))

if PLONE_SITE_PURGE:
    if SITE_ID in app.objectIds():
        app.manage_delObjects([SITE_ID])
        print(f"Existing site with id={SITE_ID} purged!")
        transaction.commit()
    elif PLONE_SITE_PURGE_FAIL_IF_NOT_EXISTS:
        raise SystemExit(f"Site with id={SITE_ID} does not exist!")
    else:
        print(f"Site with id={SITE_ID} does not exist, skip purge.")

if PLONE_SITE_CREATE:
    if SITE_ID in app.objectIds() and PLONE_SITE_CREATE_FAIL_IF_EXISTS:
        raise SystemExit(f"Site with id={SITE_ID} already exists!")
    if SITE_ID in app.objectIds():
        print(f"Site with id={SITE_ID} already exists, skip create.")
    else:
        create(app, DISTRIBUTION, config)
        transaction.commit()
        print(f"Created Plone site '{SITE_ID}' with distribution={DISTRIBUTION}.")
