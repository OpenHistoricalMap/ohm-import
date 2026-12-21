import osmapi
from requests_oauthlib import OAuth2Session

TOKEN="eo9Dv-ko5fNOsjcM3TqLf7KXb86NwCIp9maTXPTFLQs"

session = OAuth2Session(token={"access_token": TOKEN, "token_type": "Bearer"})
session.headers.update({"User-Agent": "ohm-import/1.0"})

api = osmapi.OsmApi(
    api="https://www.openhistoricalmap.org",
    session=session
)

cs_id = api.ChangesetCreate({
    "comment": "Test node upload via osmapi",
    "source": "osmapi test"
})

node = api.NodeCreate({
    "lat": -13.1425,
    "lon": -74.4116,
    "tag": {
        "real": "no",
        "note": "osmapi upload test"
    }
})

api.ChangesetClose()

print(f"Test osm api, id={node['id']}")
