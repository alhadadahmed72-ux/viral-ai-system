"""
أداة مساعدة سريعة لاستخراج YOUTUBE_REFRESH_TOKEN مرة واحدة فقط.
يمكنك تشغيلها على جهازك أو على Google Colab مجاناً من الموبايل.
"""
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

def main():
    client_id = input("أدخل YOUTUBE_CLIENT_ID: ").strip()
    client_secret = input("أدخل YOUTUBE_CLIENT_SECRET: ").strip()

    client_config = {
        "installed": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": ["http://localhost"]
        }
    }

    flow = InstalledAppFlow.from_client_config(client_config, SCOPES)
    creds = flow.run_local_server(port=0)
    print("\n" + "=" * 50)
    print("انسخ هذا التوكن وضعه في GitHub Secrets باسم YOUTUBE_REFRESH_TOKEN:")
    print(creds.refresh_token)
    print("=" * 50)

if __name__ == "__main__":
    main()
