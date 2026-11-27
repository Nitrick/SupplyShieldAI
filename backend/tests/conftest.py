import os


# Existing route tests isolate business behavior. Production defaults to
# enabled API authorization; these tests opt out explicitly and dedicated
# authorization tests turn it back on for 401/403 coverage.
os.environ.setdefault("AUTH_ENFORCEMENT_ENABLED", "false")
