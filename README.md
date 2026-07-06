# keep2todoist

Transfer items from google keep lists (and optionally google tasks) to todoist.

My use case is having an intuitive google assistant / gemini for home integration for todoist:

1. Speak to your google home device ("add mow the lawn to my todo list") - google routes list/task utterances to google keep (and sometimes google tasks).
2. Let this tool move items from google keep lists and google tasks lists to todoist projects.

It is not a real sync but just a **one way** keep->todoist.

- Moved items will be deleted from keep's list
- Labels on google keep lists will be attached to their corresponding todo tasks

This works also with archived google keep lists (in case you don't want your intermediate lists to distract you if you're actually using google keep).

Because google has shifted where voice-captured items land over the years (keep lists vs google tasks), the tool can sweep **both** sources, so tasks reach todoist no matter where google routed them.

## Configuration

Create a `config.yaml` from `config.example.yaml`:

```yaml
update_interval_s: 60
google_username: yourUsername
google_master_token: aas_et/yourMasterToken # see "Google authentication" below
todoist_api_token: todoistApiKey
healthcheck: # optional: configure some kind of healtcheck endpoint providing service monitoring, e.g. https://healthchecks.io/
  url: https://hc-ping.com/someuuid
  period_min: 30
untitled_notes: # optional: move all untitled notes to todoist inbox
  add_label: 'Sync' # required: add label to todoist note
  due_str_en: 'today' # optional: you can set a due date in english here
keep_lists:  # list your keep lists on this level
  - Todo:
      sync_labels: false # required: transfer labels from gkeep lists to todoist items
      due_str_en: 'today' # optional: you can set a due date in english here
      # if todoist_project is not set your task will go into the todoist inbox
  - Shared:
      sync_labels: true
      assignee_email: 'name@domain.tld' # optional: the email of the person to be assigned, requires todoist_project to be a shared project.
      todoist_project: 'Chores' # not optional in this case, should be a shared project
  - Shopping:
      sync_labels: false
      todoist_project: 'Shopping' # optional: you can choose a project for todoist here
google_tasks: # optional: also sweep google tasks lists (official api, see below)
  token_file: google_tasks_token.json # optional: defaults to google_tasks_token.json
  task_lists:
    - My Tasks:
        todoist_project: 'Life'
        due_str_en: 'today'
        add_label: 'Sync'
```

- Your todoist token can be found in todoist settings->integrations->developer.
- Changes in `config.yaml` will be detected automatically and the updated config will be reflected if the yaml is valid.
- optionally, for setting up a healthcheck to ensure that your service is running you can use a service like https://healthchecks.io/:

![image](https://user-images.githubusercontent.com/10167243/192765584-80b1866d-7483-4693-9912-5fa769cbe0c4.png)

If configured it will provide you with an url and the app will ping this url every `period_min` minutes. On the healtcheck's service side you configure a matching period & grace time. You can then get notified if a ping is missed, e.g. via mail.

## Google authentication

### Google keep (master token)

Google keep has no official api for personal accounts, so this tool uses [gkeepapi](https://github.com/kiwiz/gkeepapi), which needs a **master token** (app passwords no longer work). To obtain one (one-time setup):

1. Open https://accounts.google.com/EmbeddedSetup in an incognito browser window and log in with your google account. The page may hang on a spinner after you accept the terms - that's expected.
2. Open the browser dev tools -> Application -> Cookies and copy the value of the `oauth_token` cookie (starts with `oauth2_4/`).
3. Run the helper and paste the value when prompted:

```bash
cd app
pip install gpsoauth
python3 get_google_master_token.py
```

4. Put the printed token (starts with `aas_et/`) into `config.yaml` as `google_master_token`.

⚠️ The master token grants full access to your google account - treat it like a password. The token generally stays valid until you change your password or revoke it under https://myaccount.google.com/security.

### Google tasks (optional, official api)

If you configure the `google_tasks` section, the tool also moves open tasks from google tasks lists to todoist using the **official** google tasks api:

1. Create a (free) project at https://console.cloud.google.com/ and enable the **Google Tasks API**.
2. Configure the OAuth consent screen (external, add your own account as test user).
3. Create an OAuth client id of type **Desktop app** and download the json as `app/google_tasks_credentials.json`.
4. On a machine with a browser run:

```bash
cd app
pip install google-auth-oauthlib
python3 authorize_google_tasks.py
```

5. Copy the resulting `google_tasks_token.json` next to your `config.yaml` (for docker, see the commented volume in `docker-compose.yml`). The app refreshes it automatically from then on.

## Start

### docker

You can use docker/docker-compose to start the service:

```bash
docker-compose up -d
```

This has the advantage that the service will be restarted automatically on reboot or error.

### Pre-built docker image

Latest  docker image is also available at `ghcr.io/flecmart/keep2todoist:latest
`

```bash
docker run -v config.yaml:/app/config.yaml --restart always ghcr.io/flecmart/keep2todoist:latest
```

### Local python installation

Tested this only with `python >= 3.10`

```bash
cd app
pip install -r requirements.txt
python3 app.py
```

## Related projects

- Tool to improve the alexa integration for todoist: https://github.com/ChristianKuehnel/todoistautomation

## Thanks

This tool relies heavily on and would not be possible without:

- https://github.com/kiwiz/gkeepapi
- https://developer.todoist.com/api/v1/
