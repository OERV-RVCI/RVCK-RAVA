#!/bin/python3

import json
import os

lava_hardware_testcase_map = ${{ vars.RVCKCI_DEFAULT_CASE }}

DEFAULT_lava_hardware = ${{ vars.RAVA_SUPPORT_DEVICE }}

default_key_value = {
    'lava_testcase_repo': 'RVCK-Project/lavaci',
    'lava_ltp_testsuite': 'math',
    'lava_testcase_path': 'lava-testcases/common-test/ltp/ltp.yaml',
}

def lava_key_value(res: dict):
    ## lava info

    if "lava_hardware" in res:
        res["lava_hardware"] = [i.strip() for i in res["lava_hardware"].split(",") if i.strip()]
    if 'lava_hardware' not in res or not res["lava_hardware"]:
        res["lava_hardware"] = DEFAULT_lava_hardware
    for hardware in res["lava_hardware"]:
        if hardware not in DEFAULT_lava_hardware:
            print(f"lava hardware {hardware} not in default support list, ignore")
            continue
        res[f"lava_template_{hardware}"] = lava_hardware_testcase_map.get(hardware, {}).get(res['testcase_path'], '')
    return res

def fetch_ref(github_json):
    if github_json['event_name'].startswith('pull_request'):
        return "pull/{github_json['event']['number']}/head"
    
    if github_json['event_name'] == 'issue_comment' and 'pull_request' in github_json['event']['issue']:
        return "pull/{github_json['event']['issue']['number']}/head"
    
    return f"{github_json['server_url']}/{github_json['repository']}/commit/{github_json['sha']}"
    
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

def upload_dir(github_json:dict):
    "内核上传文件夹"
    issue_id = github_json['event'].get('number') or github_json['event']['issue']['number']
    return f"{github_json['repository']}/{issue_id}_{github_json['run_id']}_{github_json['run_attempt']}"


def trait_cmd(content: str):
    """解析 /cmd 指令, 尽可能解析所有 key=value 结构"""
    res = {}
    for item in content.split():
        if '=' not in item:
            continue
        splited = item.strip().split(maxsplit=1)
        res[splited[0]] = splited[1]
    return res

def main():
    github_json = json.loads(os.getenv('github_json', '{}'))
    
    if github_json['event_name'] not in ['pull_request_target', 'issues', 'issue_comment']:
        return

    if github_json['event_name'] == 'issue_comment' and 'pull_request' in github_json['event']['issue'] and str(github_json['event']['comment']['body'] or '').strip().startswith('/run'):
        run_key_value = trait_cmd(github_json['event']['comment']['body'].strip())
    
    cmd_key_value = {}
    if github_json['event_name'] == 'issues':
        if str(github_json['event']['issue']['title'] or '').strip().startswith('/check'):
            cmd_key_value = trait_cmd(github_json['event']['issue']['title'].strip())
        elif str(github_json['event']['issue']['body'] or '').strip().startswith('/check'):
            cmd_key_value = trait_cmd(github_json['event']['issue']['body'].strip())
        else:
            return
    if github_json['event_name'] == 'issue_comment':
        if str(github_json['event']['comment']['body'] or '').strip().startswith('/check'):
            cmd_key_value = trait_cmd(github_json['event']['comment']['body'].strip())
    
    res = {
        func.__name__: cmd_key_value.get(func.__name__) or func(github_json)
        for func in [fetch_ref, commit_url, upload_dir]    
    }
    

    print(json.dumps(res, indent=2))

    with open(os.environ['GITHUB_OUTPUT'], 'a') as out:
        for k, v in res.items():
            out.write(f"{k}={v}\n")


if __name__ == "__main__":
    main()
