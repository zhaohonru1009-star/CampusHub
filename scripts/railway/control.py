#!/usr/bin/env python3
"""Control existing production deployments without deleting service or volume resources."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
CONFIG = json.loads((ROOT / 'railway/production.json').read_text())
PROJECT = CONFIG['project']
ENVIRONMENT = CONFIG['environment']
START_ORDER = ('Postgres', 'campushub-api', 'campushub-web')
CHECKPOINT = ROOT / '.runtime/railway-stop.json'
GATEWAY = CONFIG['gateway']
ACTIVE = ('BUILDING', 'DEPLOYING', 'INITIALIZING', 'QUEUED', 'WAITING')
DETAILS = 'id status deploymentStopped canRedeploy projectId environmentId serviceId'


def cli(*arguments):
    command = subprocess.run(['railway', *arguments], cwd=ROOT, capture_output=True, text=True, timeout=45)
    if command.returncode:
        raise RuntimeError(f'Railway {arguments[0]} 返回退出码 {command.returncode}。')
    return json.loads(command.stdout)


def api(document, **variables):
    result = cli('api', document, '--variables', json.dumps(variables), '--compact')
    if result.get('errors'):
        raise RuntimeError('Railway 拒绝了该操作，请检查登录权限和部署状态。')
    return result.get('data', result)


def nodes(connection):
    return [edge['node'] for edge in connection['edges']]


def inventory():
    project = cli('status', '--json')
    if project['name'] != PROJECT:
        raise RuntimeError(f'请先将当前目录连接到 Railway 项目 {PROJECT}。')
    environment = next((item for item in nodes(project['environments']) if item['name'] == ENVIRONMENT), None)
    if not environment:
        raise RuntimeError('项目没有 production 环境。')
    services = {item['serviceName']: item for item in nodes(environment['serviceInstances'])}
    if missing := set(START_ORDER) - services.keys():
        raise RuntimeError(f'现有服务不全：{", ".join(sorted(missing))}。')
    volumes = [item for item in nodes(environment['volumeInstances']) if item['serviceId'] == services['Postgres']['serviceId']]
    if len(volumes) != 1 or volumes[0].get('isPendingDeletion'):
        raise RuntimeError('无法确认 Postgres 只有一个有效的持久化卷。')
    identity = {'project': project['id'], 'environment': environment['id'], 'volume': volumes[0]['volume']['id']}
    return identity, services


def deployment(deployment_id, identity, service):
    data = api(f'query ($id: String!) {{ deployment(id: $id) {{ {DETAILS} }} }}', id=deployment_id)['deployment']
    if (data['projectId'], data['environmentId'], data['serviceId']) != (
        identity['project'], identity['environment'], service['serviceId'],
    ):
        raise RuntimeError('部署与当前项目、环境或服务不一致。')
    return data


def wait_for(deployment_id, identity, service, stopped):
    deadline = time.monotonic() + 420
    while time.monotonic() < deadline:
        data = deployment(deployment_id, identity, service)
        if stopped and data['deploymentStopped']:
            return
        if not stopped:
            if data['status'] == 'SUCCESS' and not data['deploymentStopped']:
                return
            if data['status'] in ('FAILED', 'CRASHED', 'REMOVED', 'SKIPPED'):
                raise RuntimeError(f"{service['serviceName']} 恢复状态为 {data['status']}。")
        time.sleep(5)
    raise RuntimeError(f"{service['serviceName']} 等待部署状态超时。")


def latest(service, identity):
    if not service.get('latestDeployment'):
        raise RuntimeError(f"{service['serviceName']} 没有可查询的部署。")
    return deployment(service['latestDeployment']['id'], identity, service)


def display(identity, services):
    for name in START_ORDER:
        info = latest(services[name], identity)
        state = 'STOPPED' if info['deploymentStopped'] else info['status']
        print(f'{name}: {state} ({info["id"]})')
    print(f'Postgres 持久化卷: {identity["volume"]}')


def stop(identity, services, confirmed):
    details = {name: latest(services[name], identity) for name in START_ORDER}
    if any(item['status'] in ACTIVE or not item['canRedeploy'] for item in details.values()):
        raise RuntimeError('有服务正在发布，或 Railway 当前无法确认可重新部署。请先检查 status。')
    if all(item['deploymentStopped'] for item in details.values()):
        print('三个服务的部署均已停止。')
        return
    if not confirmed and input(f'停机顺序为 Web、API、Postgres。输入 {PROJECT} 确认：').strip() != PROJECT:
        return
    CHECKPOINT.parent.mkdir(exist_ok=True)
    CHECKPOINT.write_text(json.dumps({'identity': identity, 'deployments': {n: info['id'] for n, info in details.items()}}, indent=2))
    for name in reversed(START_ORDER):
        item = details[name]
        if not item['deploymentStopped']:
            response = api('mutation ($id: String!) { deploymentStop(id: $id) }', id=item['id'])
            if not response['deploymentStop']:
                raise RuntimeError(f'{name} 停止请求未成功。')
            wait_for(item['id'], identity, services[name], stopped=True)
        print(f'{name}: STOPPED')
    if inventory()[0] != identity:
        raise RuntimeError('停机后项目或数据库卷标识发生变化。')


def resume(identity, services):
    if CHECKPOINT.exists():
        checkpoint = json.loads(CHECKPOINT.read_text())
        if checkpoint['identity'] != identity:
            raise RuntimeError('当前项目、环境或数据库卷与上次停机记录不一致。')
    else:
        checkpoint = {'deployments': {}}
    for name in START_ORDER:
        service = services[name]
        item = latest(service, identity)
        if item['status'] == 'SUCCESS' and not item['deploymentStopped']:
            print(f'{name}: SUCCESS')
            continue
        if item['status'] in ACTIVE:
            wait_for(item['id'], identity, service, stopped=False)
        else:
            source_id = checkpoint['deployments'].get(name, item['id'])
            source = deployment(source_id, identity, service)
            if not source['canRedeploy']:
                raise RuntimeError(f'{name} 的部署制品已不可重新部署，请按维护手册恢复。')
            new = api('mutation ($id: String!) { deploymentRedeploy(id: $id) { id } }', id=source_id)
            wait_for(new['deploymentRedeploy']['id'], identity, service, stopped=False)
        print(f'{name}: SUCCESS')
    if inventory()[0] != identity:
        raise RuntimeError('恢复后项目或数据库卷标识发生变化。')
    for _ in range(12):
        try:
            with urlopen(f'{GATEWAY}/api/health', timeout=8) as response:
                health = json.load(response)
                if health.get('status') == 'ok':
                    print(f'站点健康检查通过，数据库迁移版本为 {health["migration"]}。')
                    return
        except (URLError, TimeoutError, ValueError):
            pass
        time.sleep(5)
    raise RuntimeError('部署已恢复，网站健康检查仍未通过。')


def main():
    parser = argparse.ArgumentParser(description='启停 CampusHub 的现有 Railway 部署。')
    commands = parser.add_subparsers(required=True, dest='action')
    commands.add_parser('status', help='只读核对三个服务和数据库卷')
    commands.add_parser('stop', help='依次停止 Web、API 和 Postgres 的部署').add_argument(
        '--yes', action='store_true', help='已明确确认要停机',
    )
    commands.add_parser('resume', help='依次恢复 Postgres、API 和 Web')
    args = parser.parse_args()
    identity, services = inventory()
    if args.action == 'status':
        display(identity, services)
    elif args.action == 'stop':
        stop(identity, services, args.yes)
    else:
        resume(identity, services)


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, subprocess.TimeoutExpired) as error:
        print(error, file=sys.stderr)
        raise SystemExit(1)
