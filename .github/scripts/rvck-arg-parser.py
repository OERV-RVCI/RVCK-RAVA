#!/bin/python3

import json
import os
from textwrap import indent

# ${{ vars.RVCKCI_DEFAULT_CASE }}, example: {'<lava_hardware>': {'<lava_testcase_path>': '<lava_template>'}}
vars_RVCKCI_DEFAULT_CASE = json.loads(os.environ['vars_RVCKCI_DEFAULT_CASE'])

# ${{ vars.RAVA_SUPPORT_DEVICE }}, example: ['<lava_hardware1>', '<lava_hardware2>']
vars_RAVA_SUPPORT_DEVICE = json.loads(os.environ['vars_RAVA_SUPPORT_DEVICE'])

def trait_cmd(content: str):
    """解析 /cmd 指令, 尽可能解析所有 key=value 结构"""
    res = {}
    for item in content.split():
        if '=' not in item:
            res[item.strip()] = True
            continue
        splited = item.strip().split(maxsplit=1)
        res[splited[0]] = splited[1]
    print("cmd key value:", json.dumps(res, indent=2))
    return res


def github_output(res: dict):
    print(json.dumps(res, indent=2))

    with open(os.environ['GITHUB_OUTPUT'], 'a') as out:
        for k, v in res.items():
            out.write(f"{k}={v}\n")

def fetch(github_json):
    if github_json['event_name'].startswith('pull_request'):
        return f"pull/{github_json['event']['number']}/head"

    if github_json['event_name'] == 'issue_comment' and 'pull_request' in github_json['event']['issue']:
        return f"pull/{github_json['event']['issue']['number']}/head"

    return github_json['sha']

def src_ref(github_json):
    if github_json['event_name'].startswith('pull_request'):
        return github_json['base_ref']

    if github_json['event_name'] == 'issue_comment' and 'pull_request' in github_json['event']['issue']:
        return github_json['ref']

    return ''


def commit_url(github_json: dict):
    """内核源码仓库commit链接, 如: 
    - https://github.com/RVCK-Project/rvck/commit/32c7ba2136024ee1563416607e3265ccbee6a55e
    - https://github.com/RVCK-Project/rvck-olk/pull/103
    """

    if github_json['event_name'].startswith('pull_request'):
        return github_json['event']['pull_request']['html_url']

    if github_json['event_name'] == 'issue_comment' and 'pull_request' in github_json['event']['issue']:
        return github_json['event']['issue']['html_url']

    return f"{github_json['server_url']}/{github_json['repository']}/commit/{github_json['sha']}"


def upload_dir(github_json: dict):
    "内核上传文件夹"
    issue_id = github_json['event'].get(
        'number') or github_json['event']['issue']['number']
    return f"{github_json['repository']}/{issue_id}_{github_json['run_id']}_{github_json['run_attempt']}"

def issue_id(github_json:dict):
    """issue_id|pr_id"""

    if github_json['event_name'].startswith('pull_request'):
        return github_json['event']['number']
    
    if github_json['event_name'] == 'issue_comment' and 'pull_request' in github_json['event']['issue']:
        return github_json['event']['issue']['number']

    if github_json['event_name'] == 'issues':
        return github_json['event']['issue']['number']
    return ''

def comment_id(github_json: dict):
    """comment_id"""
    if github_json['event_name'] == 'issue_comment':
        return github_json['event']['comment']['id']
    return ''

def parse_check_args(github_json: dict, cmd_key_value: dict):
    """执行check"""
    cmd_key_value['cmd'] = '/check'

    if cmd_key_value.get('fetch'):
        cmd_key_value['commit_url'] = f"{github_json['server_url']}/{github_json['repository']}/commit/{cmd_key_value['fetch']}"
    else:
        cmd_key_value['commit_url'] = commit_url(github_json)

    for func in [fetch, upload_dir]:
        cmd_key_value[func.__name__] = cmd_key_value.get(func.__name__) or str(func(github_json))
    for func in [issue_id, src_ref, comment_id]:
        cmd_key_value[func.__name__] = str(func(github_json))
    
    github_output(cmd_key_value)

def parse_rerun_args(github_json: dict, cmd_key_value: dict):
    """执行rerun"""
    if cmd_key_value.get('/rerun') == True:
        cmd_key_value['cmd'] = '/rerun'
    elif cmd_key_value.get('/rerun-failed-jobs') == True:
        cmd_key_value['cmd'] = '/rerun-failed-jobs'

    for func in [issue_id, comment_id]:
        cmd_key_value[func.__name__] = func(github_json)
    cmd_key_value['job'] = 'rerun-pr-latest-action'
    
    github_output(cmd_key_value)

def main():
    github_json = json.loads(os.getenv('github_json', '{}'))

    cmd_key_value = {}
    if github_json['event_name'] == 'issues':
        if str(github_json['event']['issue']['title'] or '').strip().startswith('/check'):
            cmd_key_value = trait_cmd(
                github_json['event']['issue']['title'].strip())
            parse_check_args(github_json, cmd_key_value)
        elif str(github_json['event']['issue']['body'] or '').strip().startswith('/check'):
            cmd_key_value = trait_cmd(
                github_json['event']['issue']['body'].strip())
            parse_check_args(github_json, cmd_key_value)
    elif github_json['event_name'] == 'issue_comment':
        if str(github_json['event']['comment']['body'] or '').strip().startswith('/check'):
            cmd_key_value = trait_cmd(
                github_json['event']['comment']['body'].strip())
            parse_check_args(github_json, cmd_key_value)
        elif str(github_json['event']['comment']['body'] or '').strip().startswith(('/rerun', '/rerun-failed-jobs')) and 'pull_request' in github_json['event']['issue']:
            '执行 rerun'
            cmd_key_value = trait_cmd(github_json['event']['comment']['body'].strip())
            parse_rerun_args(github_json, cmd_key_value)
    elif github_json['event_name'].startswith('pull_request'):
        parse_check_args(github_json, cmd_key_value)
    elif github_json['event_name'] == 'push' and github_json['ref_type'] == 'tag':
        print("'执行update_latest', 等价于/check job=kernel-build, update_latest={github_json['repository']}/latest")
        parse_check_args(github_json, {
            'job': 'kernel-build',
            'update_latest': f"{github_json['repository']}/latest",
        })


if __name__ == "__main__":
    main()
