"""One-time helper to obtain a google master token for gkeepapi.

1. Open https://accounts.google.com/EmbeddedSetup in a browser (use an incognito window)
2. Log in with your google account and accept the terms
3. The page may appear stuck on a spinner - that's fine
4. Open the browser dev tools -> Application/Storage -> Cookies and copy the value
   of the 'oauth_token' cookie (it starts with 'oauth2_4/')
5. Run this script and paste the value when prompted

The printed master token (starts with 'aas_et/') goes into config.yaml as
google_master_token. Treat it like a password: it grants full account access.
"""
import gpsoauth

ANDROID_ID = '3ee9002270d00157'

if __name__ == '__main__':
    email = input('Google account email: ').strip()
    oauth_token = input("Value of the 'oauth_token' cookie from https://accounts.google.com/EmbeddedSetup: ").strip()
    response = gpsoauth.exchange_token(email, oauth_token, ANDROID_ID)
    if 'Token' in response:
        print('\nYour master token (put this into config.yaml as google_master_token):\n')
        print(response['Token'])
    else:
        print(f'\nToken exchange failed: {response}')
