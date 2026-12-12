import re

VALID_LOCATION = re.compile(r"^[a-zA-Z\s\-\']+$")
VALID_FILTER   = re.compile(r"^[a-zA-Z,\s]+$")
VALID_STOP_ID  = re.compile(r'^[a-zA-Z0-9]{1,16}$')
VALID_STOP_QUERY = re.compile(r"^[a-zA-Z0-9\s\-\']{1,100}$")
VALID_CRS      = re.compile(r'^[A-Z]{3}$')
VALID_EMAIL    = re.compile(r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
VALID_PASSWORD = re.compile(r'^.{12,128}$')
VALID_TOKEN    = re.compile(r'^[A-Za-z0-9\-_\.]{16,256}$')
VALID_UUID     = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$')
VALID_JOURNEY_LABEL = re.compile(r"^[a-zA-Z0-9\s\-\',\.\(\)]{1,100}$")
