from requests_oauthlib import OAuth2Session

client_id = "Ae3a-VzHhZTZEB0HCi5KUnF_ZwMYBtoj_fARjR8B9N8"
client_secret = "-E4mf53qfKTOw_VBwZObvj4XdEc9iiuLRHTb6OK4ONw"

oauth = OAuth2Session(
    client_id,
    redirect_uri="urn:ietf:wg:oauth:2.0:oob",
    scope=["write_api", "read_prefs"]
)

auth_url, state = oauth.authorization_url(
    "https://www.openhistoricalmap.org/oauth2/authorize"
)
print(f"Open this link in your browser:\n{auth_url}")

code = input("Paste the authorization code here: ")

token = oauth.fetch_token(
    "https://www.openhistoricalmap.org/oauth2/token",
    code=code,
    client_secret=client_secret
)
print(f"\nYour access token:\n{token['access_token']}")
