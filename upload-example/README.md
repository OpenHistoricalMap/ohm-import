# ohm-import

Example script for importing data into [OpenHistoricalMap](https://www.openhistoricalmap.org) using the OHM API.

## Prerequisites

- Python 3
- An [OpenHistoricalMap](https://www.openhistoricalmap.org) account

## Setup

```bash
pip install -r requirements.txt
```

## Usage

### 1. Register an OAuth2 application

Go to **My Settings → OAuth 2 Applications** on OpenHistoricalMap and register a new application. Take note of the **Client ID** and **Client Secret**.

![OAuth 2 Applications](OAuth-2-Applications.jpg)

### 2. Generate an OAuth2 token

Run the token generator script:

```bash
python ohm_generate_token.py
```

The script will print an authorization URL. Open it in your browser, authorize the application, and copy the authorization code.

![Authorization code](Authorization-code.jpg)

Paste the code back into the terminal to obtain your access token:

```
Open this link in your browser:
https://www.openhistoricalmap.org/oauth2/authorize?response_type=code&client_id=...
Paste the authorization code here: kF7_Xg-DAhA45n3jsI2dt8afz9bGSE1zNJq2bVyHgWc

Your access token:
eo9Dv-ko5fNOsjcM3TqLf7KXb86NwCIp9maTXPTFLQs
```

### 3. Upload data to OHM

Edit `ohm_api.py` and assign your access token to the `TOKEN` variable, then run:

```bash
python ohm_api.py
```

This script creates a changeset and uploads nodes to OpenHistoricalMap using the [osmapi](https://github.com/metaodi/osmapi) library. Here is an example changeset created with this script: [changeset/231744](https://www.openhistoricalmap.org/changeset/231744).

## Dependencies

- [requests-oauthlib](https://github.com/requests/requests-oauthlib) - OAuth2 authentication
- [osmapi](https://github.com/metaodi/osmapi) - OpenStreetMap/OpenHistoricalMap API client

> **Note:** The tokens and credentials shown in this README are only examples and were revoked after running these tests.
