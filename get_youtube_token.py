"""Optional local helper to generate a YouTube OAuth 2.0 refresh token with youtube.force-ssl scope."""

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.force-ssl"]


def main() -> None:
    flow = InstalledAppFlow.from_client_secrets_file("client_secret.json", SCOPES)
    creds = flow.run_local_server(port=0)
    print("Refresh Token:", creds.refresh_token)


if __name__ == "__main__":
    main()
