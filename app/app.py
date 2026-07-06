import logging
import schedule
import time
import gkeepapi
import sys
import os
from todoist_api_python.api import TodoistAPI
from configManager import ConfigManager
parse_key = ConfigManager.parse_key

GOOGLE_TASKS_SCOPES = ['https://www.googleapis.com/auth/tasks']

log = logging.getLogger('app')

def restart():
    log.info('restarting...')
    os.execv(sys.executable, ['python'] + sys.argv)

def ping_healthcheck(healthcheck_url: str):
    """Ping some kind of healthcheck url providing a possibility to monitor this service
    """
    import socket
    import urllib.request

    try:
        log.info(f'ping {healthcheck_url}')
        urllib.request.urlopen(healthcheck_url, timeout=10)
    except socket.error as ex:
        log.warning(f'failed to ping {healthcheck_url}: {ex}')

def flatten(paginated_results):
    """Flatten the todoist api's paginated results (iterator of lists) into a single list

    Args:
        paginated_results (Iterator[list]): paginated results from todoist api

    Returns:
        list: all items
    """
    return [item for page in paginated_results for item in page]

def get_todoist_project_id(api: TodoistAPI, name):
    """Get todoist project id by name

    Args:
        api (TodoistAPI): api
        name (str): project name

    Returns:
        str: project id
    """
    try:
        for project in flatten(api.get_projects()):
            if project.name == name:
                return project.id
    except Exception as ex:
        log.error(f'failed to get projects from todoist api: {ex}')
        return None

def get_labels_from_todoist(api: TodoistAPI):
    """Get existing labels from todoist

    Args:
        api (TodoistAPI): api

    Returns:
        list<Label>: list of todoist labels
    """
    try:
        return flatten(api.get_labels())
    except Exception as ex:
        log.error(f'failed to get labels from todoist api: {ex}')
        return []

def create_todoist_labels_if_necessary(labels: list, api: TodoistAPI):
    """Compare keep labels to labels from todoist api and create new labels if necessary

    Args:
        labels (list): list of labels
        api (TodoistAPI): api

    Returns:
        list<str>: list of corresponding todoist labels
    """
    labels_for_task = []
    todoist_labels = get_labels_from_todoist(api)
    for i, label in enumerate(labels):
        for todoist_label in todoist_labels:
            if label == todoist_label.name:
                log.debug(f'found todoist label {label} with id {todoist_label.id}')
                labels_for_task.append(todoist_label.name)
        if len(labels_for_task) <= i:
            new_label = api.add_label(name=label)
            log.debug(f'created todoist label {label} with id {new_label.id}')
            labels_for_task.append(new_label.name)
    return labels_for_task

def get_labels_on_gkeep_list(gkeep_list, gkeeplabels):
    """Get all labels on a gkeep list

    Args:
        gkeep_list (keepapi.node.List): Google keep list from gkeepapi
        gkeeplabels (list): List of gkeepapi.node.Label

    Returns:
        list: List of label names or None
    """
    labels_on_list = []
    for label in gkeeplabels:
        if gkeep_list.labels.get(label.id) != None:
            labels_on_list.append(label.name)
    if len(labels_on_list) == 0:
        return None
    log.info(f'list_labels on {gkeep_list.title}: {labels_on_list}')
    return labels_on_list

def get_assignee(api: TodoistAPI, project_id: str, email: str):
    if project_id and email:
        for collaborator in flatten(api.get_collaborators(project_id)):
            if collaborator.email == email:
                return collaborator.id
    return None

def transfer_list(keep_list_name: str, todoist_project: str, due: str, sync_labels: bool, assignee_email: str):
    keep.sync()
    all_labels = keep.labels() if sync_labels else None
    for keep_list in (keep.find(func=lambda x: x.title == keep_list_name)):
        labels = get_labels_on_gkeep_list(keep_list, all_labels) if sync_labels else None
        for item in keep_list.items:
            todoist_labels = []
            if labels:
                todoist_labels = create_todoist_labels_if_necessary(labels, todoist_api)
            if todoist_project:
                todoist_project_id = get_todoist_project_id(todoist_api, todoist_project)
                assignee = get_assignee(todoist_api, todoist_project_id, assignee_email)
                todoist_api.add_task(content=item.text, project_id=todoist_project_id, due_string=due, due_lang='en', labels=todoist_labels, assignee_id=assignee)
            else:
                todoist_api.add_task(content=item.text, due_string=due, due_lang='en', labels=todoist_labels)

            log.info(f'\t-> {item.text}')
            item.delete()
    keep.sync()

def transfer_untitled_notes(add_label: str, due: str):
    keep.sync()
    todoist_labels = []
    if add_label:
        labels = [add_label]
        todoist_labels = create_todoist_labels_if_necessary(labels, todoist_api)
    for untitled_note in keep.find(func=lambda x: x.title == ''):
        log.info(f'transfering untitled note from keep to todoist:')
        log.info(f'\t-> {untitled_note.text}')
        todoist_api.add_task(content=untitled_note.text, due_string=due, due_lang='en', labels=todoist_labels)
        untitled_note.trash()
    keep.sync()

def build_google_tasks_service(token_file: str):
    """Build an authorized google tasks api client from a stored user token

    Args:
        token_file (str): path to the token json created by authorize_google_tasks.py

    Returns:
        googleapiclient service or None
    """
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    if not os.path.exists(token_file):
        log.error(f'google tasks token file {token_file} not found - run authorize_google_tasks.py first')
        return None
    try:
        creds = Credentials.from_authorized_user_file(token_file, GOOGLE_TASKS_SCOPES)
        return build('tasks', 'v1', credentials=creds, cache_discovery=False)
    except Exception as ex:
        log.error(f'failed to build google tasks service: {ex}')
        return None

def get_google_tasklist_id(service, name: str):
    """Get google tasks tasklist id by title

    Args:
        service: google tasks api service
        name (str): tasklist title, e.g. 'My Tasks'

    Returns:
        str: tasklist id or None
    """
    try:
        response = service.tasklists().list(maxResults=100).execute()
        for tasklist in response.get('items', []):
            if tasklist['title'] == name:
                return tasklist['id']
        log.warning(f'google tasks list "{name}" not found')
    except Exception as ex:
        log.error(f'failed to list google tasklists: {ex}')
    return None

def transfer_google_tasks(service, task_list_name: str, todoist_project: str, due: str, add_label: str):
    """Move all open tasks from a google tasks list to todoist

    Args:
        service: google tasks api service
        task_list_name (str): title of the google tasks list
        todoist_project (str): target todoist project name (None -> inbox)
        due (str): due string in english (None -> no due date)
        add_label (str): label to attach to created todoist tasks (None -> no label)
    """
    tasklist_id = get_google_tasklist_id(service, task_list_name)
    if not tasklist_id:
        return
    response = service.tasks().list(tasklist=tasklist_id, showCompleted=False, maxResults=100).execute()
    tasks = response.get('items', [])
    if not tasks:
        return
    todoist_labels = create_todoist_labels_if_necessary([add_label], todoist_api) if add_label else []
    todoist_project_id = get_todoist_project_id(todoist_api, todoist_project) if todoist_project else None
    for task in tasks:
        content = task.get('title', '').strip()
        if not content:
            continue
        todoist_api.add_task(content=content,
                             description=task.get('notes'),
                             project_id=todoist_project_id,
                             due_string=due,
                             due_lang='en',
                             labels=todoist_labels)
        log.info(f'\t-> {content}')
        service.tasks().delete(tasklist=tasklist_id, task=task['id']).execute()

def update():
    if configManager.needs_update():
        configManager.update_configuration()
        restart()
    for keep_list in configManager.config['keep_lists']:
        keep_list_name = list(keep_list.keys())[0]
        keep_list_options = list(keep_list.values())[0]
        log.info(f'transfering {keep_list_name} list from keep to todoist')
        try:
            transfer_list(keep_list_name,
                          parse_key(keep_list_options, 'todoist_project'),
                          parse_key(keep_list_options, 'due_str_en'),
                          parse_key(keep_list_options, 'sync_labels'),
                          parse_key(keep_list_options, 'assignee_email'))
        except Exception:
            log.exception(f'failed to transfer keep list {keep_list_name}')
    if 'untitled_notes' in configManager.config.keys():
        untitled_notes_options = configManager.config['untitled_notes']
        try:
            transfer_untitled_notes(parse_key(untitled_notes_options, 'add_label'), parse_key(untitled_notes_options, 'due_str_en'))
        except Exception:
            log.exception('failed to transfer untitled notes')
    if google_tasks_service:
        for task_list in configManager.config['google_tasks']['task_lists']:
            task_list_name = list(task_list.keys())[0]
            task_list_options = list(task_list.values())[0]
            log.info(f'transfering {task_list_name} list from google tasks to todoist')
            try:
                transfer_google_tasks(google_tasks_service,
                                      task_list_name,
                                      parse_key(task_list_options, 'todoist_project'),
                                      parse_key(task_list_options, 'due_str_en'),
                                      parse_key(task_list_options, 'add_label'))
            except Exception:
                log.exception(f'failed to transfer google tasks list {task_list_name}')

if __name__ == '__main__':
    logging.basicConfig(stream=sys.stdout,
                        level=logging.INFO,
                        format='%(asctime)s %(name)s-%(levelname)s: %(message)s',
                        datefmt='%Y-%m-%d %H:%M:%S')
    configManager = ConfigManager('config.schema.yaml', 'config.yaml')

    keep = gkeepapi.Keep()
    keep.authenticate(configManager.config['google_username'], configManager.config['google_master_token'], device_id='3ee9002270d00157')

    todoist_api = TodoistAPI(configManager.config['todoist_api_token'])

    google_tasks_service = None
    if 'google_tasks' in configManager.config.keys():
        token_file = parse_key(configManager.config['google_tasks'], 'token_file') or 'google_tasks_token.json'
        google_tasks_service = build_google_tasks_service(token_file)

    update_interval_s = configManager.config['update_interval_s']
    schedule.every(update_interval_s).seconds.do(update)

    if 'healthcheck' in configManager.config.keys():
        healthcheck_url = configManager.config['healthcheck']['url']
        healtheck_period_min = configManager.config['healthcheck']['period_min']
        ping_healthcheck(healthcheck_url)
        schedule.every(healtheck_period_min).minutes.do(ping_healthcheck, healthcheck_url=healthcheck_url)

    log.info('start scheduler')
    update()

    while True:
        schedule.run_pending()
        time.sleep(1)
