"""One-time helper to authorize access to the google tasks api.

1. Create a google cloud project at https://console.cloud.google.com/ (free)
2. Enable the 'Google Tasks API' for the project
3. Configure the OAuth consent screen (external, add yourself as test user)
4. Create an OAuth client id of type 'Desktop app' and download the json
   as google_tasks_credentials.json next to this script
5. Run this script on a machine with a browser and complete the login

It writes google_tasks_token.json which the app uses (and refreshes) from
then on - copy it next to config.yaml on the machine running the service.
"""
import sys
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ['https://www.googleapis.com/auth/tasks']

if __name__ == '__main__':
    credentials_file = sys.argv[1] if len(sys.argv) > 1 else 'google_tasks_credentials.json'
    flow = InstalledAppFlow.from_client_secrets_file(credentials_file, SCOPES)
    creds = flow.run_local_server(port=0)
    with open('google_tasks_token.json', 'w') as token_file:
        token_file.write(creds.to_json())
    print('wrote google_tasks_token.json - place it next to config.yaml')
